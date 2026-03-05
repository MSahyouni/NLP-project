"""
AI Briefing (Q&A over stored documents) - API v1
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text, func

from api.auth.deps import get_current_user
from configs.settings import settings
from core.ai.brief_cache import get_cached_json, make_cache_key, set_cached_json
from core.ai.ollama_client import get_ollama_client
from core.storage.database import (
    Category,
    Classification,
    Document,
    AIOutput,
    get_database_engine,
    get_session_factory,
)
from core.ingestion.url_utils import canonicalize_url


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/ai", tags=["AI Briefing"])

# Retrieval tuning
MIN_HITS = 10
LIMIT_FALLBACK = 120
MIN_TOP_RANK = 0.05  # if top FTS rank is too weak, use fallback


DetailLevel = Literal["short", "medium", "long"]
ContentType = Literal["news", "documents"]


class BriefRequest(BaseModel):
    query: str = Field(..., min_length=2)
    time_range_days: int = Field(7, ge=1, le=365)
    types: List[ContentType] = Field(default_factory=lambda: ["news", "documents"])
    source_ids: Optional[List[Any]] = None  # Source.id is UUID string in DB; accept any and coerce to str
    limit: int = Field(80, ge=1, le=200)
    detail_level: DetailLevel = "short"


class BriefEvidence(BaseModel):
    id: str
    type: ContentType
    title: str
    url: Optional[str] = None
    published_at: Optional[str] = None
    score: float


class BriefTopSource(BaseModel):
    id: str
    type: ContentType
    title: str
    score: float


class BriefCluster(BaseModel):
    title: str
    summary: str
    doc_ids: List[str]
    top_sources: List[BriefTopSource]


class BriefMeta(BaseModel):
    used: int
    time_range_days: int
    model: str
    cached: bool = False


class BriefResponse(BaseModel):
    answer_md: str
    clusters: List[BriefCluster]
    evidence: List[BriefEvidence]
    meta: BriefMeta


@dataclass
class _Hit:
    id: str
    title: str
    source_url: Optional[str]
    published_at: Optional[datetime]
    source_id: Optional[str]
    source: Optional[str]
    content: str
    meta_data: Optional[dict]
    score: float
    type: ContentType


def _is_postgres() -> bool:
    return str(getattr(settings, "DATABASE_URL", "")).lower().startswith("postgresql")

def _normalize_scores(hits: List[_Hit]) -> List[_Hit]:
    if not hits:
        return hits
    # Min-max normalization for better distribution
    scores = [float(h.score or 0.0) for h in hits]
    mx = max(scores) if scores else 0.0
    mn = min(scores) if scores else 0.0
    if mx == mn:
        for h in hits:
            h.score = 1.0
        return hits
    denom = (mx - mn)
    for h in hits:
        h.score = (float(h.score or 0.0) - mn) / denom
    return hits


_PUNCT_RE = re.compile(r"[؟?!.,؛:()\[\]{}\"'«»“”‘’ـ…\-_/\\|]+")
_SPACE_RE = re.compile(r"\s+")
_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_ID_TOKEN_RE = re.compile(r"\b(?:id|doc_id|event_id|alert_id)\s*[:=]\s*[^\s\)\],;]+", re.IGNORECASE)


def _normalize_query_text(q: str) -> str:
    """Remove punctuation and normalize whitespace (Arabic/English)."""
    s = (q or "").strip()
    if not s:
        return ""
    s = _PUNCT_RE.sub(" ", s)
    s = _SPACE_RE.sub(" ", s).strip()
    return s


_AR_STOPWORDS = {
    "ما",
    "ماذا",
    "أخبار",
    "اخبار",
    "عن",
    "في",
    "من",
    "كيف",
    "هل",
    "آخر",
    "اخر",
    "الوضع",
    "وضع",
    "ماهي",
    "ماهو",
    "رجاء",
    "لو",
    "ممكن",
    "أريد",
    "اريد",
}


def normalize_and_expand_query(q: str) -> List[str]:
    """
    Normalize Arabic query and expand into useful search terms.

    - Remove punctuation (Arabic/English)
    - Normalize spaces
    - Tokenize
    - Remove simple Arabic stopwords
    - Keep tokens length >= 3
    - Return terms that include last 1-2 tokens + any other useful tokens
    - If nothing remains: return [punct-stripped query]
    """
    q_norm = _normalize_query_text(q)
    if not q_norm:
        raw = (q or "").strip()
        return [raw] if raw else []

    tokens_raw = [t for t in q_norm.split(" ") if t]
    tokens = [t for t in tokens_raw if t not in _AR_STOPWORDS and len(t) >= 3]

    if not tokens:
        return [q_norm]

    out: List[str] = []
    seen: set[str] = set()

    # Prefer the last 1-2 meaningful tokens
    tail = tokens[-2:] if len(tokens) >= 2 else tokens[-1:]
    for t in tail:
        if t not in seen:
            seen.add(t)
            out.append(t)

    # Then include any other useful tokens (preserve order)
    for t in tokens:
        if t not in seen:
            seen.add(t)
            out.append(t)

    return out or [q_norm]


def _coerce_source_ids(raw: Optional[List[Any]]) -> Optional[List[str]]:
    if not raw:
        return None
    out: List[str] = []
    for x in raw:
        if x is None:
            continue
        out.append(str(x))
    return out or None


def _doc_type_from_meta(meta_data: Optional[dict]) -> ContentType:
    # Heuristic: RSS/feed-backed items treated as "news"
    if isinstance(meta_data, dict) and meta_data.get("feed_url"):
        return "news"
    return "documents"


_DATE_COL_PREF = ["published_at", "collected_at", "created_at", "updated_at"]


def _get_date_columns(model) -> List[str]:
    """
    Detect best available date columns for filtering.
    Preference order: published_at, collected_at, created_at, updated_at.
    """
    tbl = getattr(model, "__table__", None)
    if tbl is None:
        return []
    cols = set(tbl.columns.keys())
    return [c for c in _DATE_COL_PREF if c in cols]


def _safe_table_name(model) -> str:
    tbl = getattr(model, "__table__", None)
    name = getattr(tbl, "name", None) or getattr(model, "__tablename__", None) or "documents"
    # Quote to avoid case-sensitivity surprises. Name is internal, not user input.
    return f"\"{name}\""


def _pick_column_name(cols: set[str], preferred: str, alternatives: List[str]) -> str:
    if preferred in cols:
        return preferred
    for a in alternatives:
        if a in cols:
            return a
    return preferred  # last resort (will fail loudly, which is better than silent wrong data)


def _get_doc_columns() -> Dict[str, str]:
    cols = set(Document.__table__.columns.keys()) if hasattr(Document, "__table__") else set()
    return {
        "id": _pick_column_name(cols, "id", []),
        "title": _pick_column_name(cols, "title", ["headline", "name"]),
        "content": _pick_column_name(cols, "content", ["body", "text", "article_text", "description"]),
        "published_at": _pick_column_name(cols, "published_at", ["collected_at", "created_at", "updated_at"]),
        "source_id": _pick_column_name(cols, "source_id", ["source_uuid", "source"]),
        "source": _pick_column_name(cols, "source", ["source_name"]),
        "source_url": _pick_column_name(cols, "source_url", ["url", "link"]),
        "meta_data": _pick_column_name(cols, "meta_data", ["metadata"]),
    }


def _pg_trgm_available(session) -> bool:
    try:
        r = session.execute(text("SELECT 1 FROM pg_extension WHERE extname='pg_trgm' LIMIT 1")).scalar()
        return bool(r)
    except Exception:
        return False


def _to_hit(row: dict, score_key: str = "score") -> _Hit:
    meta = row.get("meta_data")
    t = _doc_type_from_meta(meta)
    return _Hit(
        id=str(row.get("id") or ""),
        title=str(row.get("title") or ""),
        source_url=str(row.get("source_url")) if row.get("source_url") else None,
        published_at=row.get("published_at"),
        source_id=str(row.get("source_id")) if row.get("source_id") else None,
        source=str(row.get("source") or ""),
        content=str(row.get("content") or ""),
        meta_data=meta if isinstance(meta, dict) else None,
        score=float(row.get(score_key) or 0.0),
        type=t,
    )


def _retrieve(
    query: str,
    cutoff: datetime,
    limit: int,
    source_ids: Optional[List[str]],
    allowed_types: List[ContentType],
) -> List[_Hit]:
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        q_norm = _normalize_query_text(query) or (query or "").strip()
        q_like = f"%{q_norm}%" if q_norm else f"%{(query or '').strip()}%"

        cols = _get_doc_columns()
        table = _safe_table_name(Document)
        date_cols = _get_date_columns(Document)

        # Warning required by spec (single warning statement in codebase)
        if date_cols and date_cols[0] != "published_at":
            logger.warning("AI Briefing: using fallback date column %s", date_cols[0])

        # Postgres FTS path (FTS -> fallback ILIKE/trgm if weak)
        if _is_postgres():
            # Date filter: COALESCE(date1, date2, ...) >= cutoff.
            # If no date columns exist at all, disable date filtering to avoid empty results.
            date_expr_sql = ""
            date_where_sql = "1=1"
            use_cutoff = False
            if date_cols:
                date_expr_sql = "COALESCE(" + ", ".join([f"d.{c}" for c in date_cols]) + ")"
                date_where_sql = f"{date_expr_sql} >= :cutoff"
                use_cutoff = True

            # FTS config: use 'simple' first (safe across deployments).
            def run_fts_simple() -> List[dict]:
                concat = f"coalesce(d.{cols['title']},'') || ' ' || coalesce(d.{cols['content']},'')"
                published_at_select = (date_expr_sql + " AS published_at") if date_cols else "NULL::timestamp AS published_at"
                sql = f"""
                SELECT
                  d.{cols['id']}          AS id,
                  d.{cols['title']}       AS title,
                  d.{cols['source_url']}  AS source_url,
                  {published_at_select},
                  d.{cols['source_id']}   AS source_id,
                  d.{cols['source']}      AS source,
                  d.{cols['content']}     AS content,
                  d.{cols['meta_data']}   AS meta_data,
                  ts_rank_cd(
                    to_tsvector('simple', {concat}),
                    websearch_to_tsquery('simple', :q_norm)
                  ) AS score
                FROM {table} d
                WHERE {date_where_sql}
                  AND to_tsvector('simple', {concat}) @@ websearch_to_tsquery('simple', :q_norm)
                """
                params: Dict[str, Any] = {"q_norm": q_norm, "limit": limit}
                if use_cutoff:
                    params["cutoff"] = cutoff
                if source_ids:
                    sql += f" AND d.{cols['source_id']} = ANY(:source_ids) "
                    params["source_ids"] = source_ids
                sql += " ORDER BY score DESC LIMIT :limit "
                return session.execute(text(sql), params).mappings().all()

            rows: List[dict] = run_fts_simple()

            hits_fts: List[_Hit] = []
            for r in rows:
                h = _to_hit(r, score_key="score")
                if h.type not in allowed_types:
                    continue
                hits_fts.append(h)

            top_rank = hits_fts[0].score if hits_fts else 0.0
            need_fallback = (len(hits_fts) < MIN_HITS) or (top_rank < MIN_TOP_RANK)

            if not need_fallback:
                return hits_fts

            # Fallback: ILIKE (+ optional trigram similarity if pg_trgm available)
            fallback_limit = min(200, max(limit, LIMIT_FALLBACK))
            concat = f"coalesce(d.{cols['title']},'') || ' ' || coalesce(d.{cols['content']},'')"

            use_trgm = _pg_trgm_available(session)
            rows_fb: List[dict] = []

            if use_trgm:
                try:
                    published_at_select = (date_expr_sql + " AS published_at") if date_cols else "NULL::timestamp AS published_at"
                    sql_fb = f"""
                    SELECT
                      d.{cols['id']}          AS id,
                      d.{cols['title']}       AS title,
                      d.{cols['source_url']}  AS source_url,
                      {published_at_select},
                      d.{cols['source_id']}   AS source_id,
                      d.{cols['source']}      AS source,
                      d.{cols['content']}     AS content,
                      d.{cols['meta_data']}   AS meta_data,
                      similarity({concat}, :q_norm) AS score
                    FROM {table} d
                    WHERE {date_where_sql}
                      AND (
                        {concat} ILIKE :q_like
                        OR similarity({concat}, :q_norm) > 0.1
                      )
                    """
                    params_fb: Dict[str, Any] = {"q_norm": q_norm, "q_like": q_like, "limit": fallback_limit}
                    if use_cutoff:
                        params_fb["cutoff"] = cutoff
                    if source_ids:
                        sql_fb += f" AND d.{cols['source_id']} = ANY(:source_ids) "
                        params_fb["source_ids"] = source_ids
                    sql_fb += " ORDER BY score DESC LIMIT :limit "
                    rows_fb = session.execute(text(sql_fb), params_fb).mappings().all()
                except Exception:
                    rows_fb = []

            if not rows_fb:
                published_at_select = (date_expr_sql + " AS published_at") if date_cols else "NULL::timestamp AS published_at"
                sql_fb = f"""
                SELECT
                  d.{cols['id']}          AS id,
                  d.{cols['title']}       AS title,
                  d.{cols['source_url']}  AS source_url,
                  {published_at_select},
                  d.{cols['source_id']}   AS source_id,
                  d.{cols['source']}      AS source,
                  d.{cols['content']}     AS content,
                  d.{cols['meta_data']}   AS meta_data,
                  0.01 AS score
                FROM {table} d
                WHERE {date_where_sql}
                  AND (
                    coalesce(d.{cols['title']},'') ILIKE :q_like
                    OR coalesce(d.{cols['content']},'') ILIKE :q_like
                  )
                """
                params_fb = {"q_like": q_like, "limit": fallback_limit}
                if use_cutoff:
                    params_fb["cutoff"] = cutoff
                if source_ids:
                    sql_fb += f" AND d.{cols['source_id']} = ANY(:source_ids) "
                    params_fb["source_ids"] = source_ids
                # Ordering: prefer available date column if present, else keep existing published_at column
                if date_cols:
                    sql_fb += " ORDER BY " + date_expr_sql + " DESC LIMIT :limit "
                else:
                    sql_fb += f" ORDER BY score DESC, d.{cols['id']} DESC LIMIT :limit "
                rows_fb = session.execute(text(sql_fb), params_fb).mappings().all()

            hits_fb: List[_Hit] = []
            for r in rows_fb:
                h = _to_hit(r, score_key="score")
                if h.type not in allowed_types:
                    continue
                hits_fb.append(h)

            # Merge results without duplicates (keep higher score)
            by_id: Dict[str, _Hit] = {}
            order: List[str] = []
            for h in hits_fts + hits_fb:
                if not h.id:
                    continue
                if h.id not in by_id:
                    by_id[h.id] = h
                    order.append(h.id)
                else:
                    cur = by_id[h.id]
                    if (h.score or 0.0) > (cur.score or 0.0):
                        # keep better score; keep any missing fields filled
                        cur.score = h.score
                        if not cur.content and h.content:
                            cur.content = h.content
                        if not cur.title and h.title:
                            cur.title = h.title
                        if not cur.source_url and h.source_url:
                            cur.source_url = h.source_url

            merged = [by_id[i] for i in order if i in by_id]
            merged.sort(key=lambda x: (x.score or 0.0, x.published_at or datetime.min), reverse=True)

            return merged[:limit]

        # Fallback: simple ILIKE-ish on SQLite/others (not full FTS, but keeps endpoint working)
        # Date filter: COALESCE(date1, date2, ...) >= cutoff (or disable if no date columns exist)
        date_attrs = [getattr(Document, c) for c in date_cols] if date_cols else []
        q = session.query(Document)
        if date_attrs:
            q = q.filter(func.coalesce(*date_attrs) >= cutoff)
        else:
            # NOTE: No usable date column detected; skipping cutoff filter to avoid returning empty results.
            pass
        if source_ids:
            q = q.filter(getattr(Document, cols["source_id"]).in_(source_ids))

        # basic search on title/content
        title_attr = getattr(Document, cols["title"])
        content_attr = getattr(Document, cols["content"])
        q = q.filter((title_attr.ilike(q_like)) | (content_attr.ilike(q_like)))
        if date_attrs:
            q = q.order_by(func.coalesce(*date_attrs).desc())
        q = q.limit(limit)
        docs = q.all()

        hits = []
        for d in docs:
            meta_val = getattr(d, cols["meta_data"], None)
            meta = meta_val if isinstance(meta_val, dict) else None
            t = _doc_type_from_meta(meta)
            if t not in allowed_types:
                continue
            # crude score: longer match in title + recency bias
            score = 0.2
            d_title = getattr(d, cols["title"], "") or ""
            d_content = getattr(d, cols["content"], "") or ""
            if d_title and q_norm.lower() in d_title.lower():
                score += 0.3
            if d_content and q_norm.lower() in d_content.lower():
                score += 0.2
            hits.append(
                _Hit(
                    id=str(getattr(d, cols["id"], "")),
                    title=d_title,
                    source_url=getattr(d, cols["source_url"], None) or None,
                    published_at=getattr(d, cols["published_at"], None),
                    source_id=getattr(d, cols["source_id"], None) or None,
                    source=getattr(d, cols["source"], "") or "",
                    content=d_content,
                    meta_data=meta,
                    score=score,
                    type=t,
                )
            )
        return hits
    finally:
        session.close()


def _get_category_codes(doc_ids: List[str]) -> Dict[str, str]:
    if not doc_ids:
        return {}
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        rows = (
            session.query(Classification.document_id, Category.code)
            .join(Category, Classification.primary_category_id == Category.id)
            .filter(Classification.document_id.in_(doc_ids))
            .all()
        )
        out: Dict[str, str] = {}
        for doc_id, code in rows:
            if doc_id and code and doc_id not in out:
                out[str(doc_id)] = str(code)
        return out
    finally:
        session.close()


def _cluster_hits(hits: List[_Hit]) -> List[Tuple[str, List[_Hit]]]:
    # 3-7 clusters: prefer classification category code, else domain
    doc_ids = [h.id for h in hits]
    cat_map = _get_category_codes(doc_ids)

    buckets: Dict[str, List[_Hit]] = {}
    for h in hits:
        key = cat_map.get(h.id)
        if not key:
            # domain fallback
            try:
                from urllib.parse import urlparse

                key = (urlparse(h.source_url or "").netloc or "").replace("www.", "") if h.source_url else ""
            except Exception:
                key = ""
        key = key or (h.source or "غير مصنف")
        buckets.setdefault(key, []).append(h)

    # sort each bucket by score desc
    for k in list(buckets.keys()):
        buckets[k].sort(key=lambda x: x.score, reverse=True)

    # sort buckets by total score
    ranked = sorted(buckets.items(), key=lambda kv: sum(h.score for h in kv[1]), reverse=True)
    # keep 3-7
    return ranked[:7]


def _build_doc_snippet(h: _Hit, max_chars: int = 1200) -> str:
    snippet = ""
    if isinstance(h.meta_data, dict) and h.meta_data.get("content_preview"):
        snippet = str(h.meta_data.get("content_preview") or "")
    if not snippet:
        snippet = h.content[:max_chars]
    snippet = snippet.replace("\n", " ").strip()
    if len(snippet) > max_chars:
        snippet = snippet[:max_chars] + "..."
    return snippet


def _detail_to_tokens(level: DetailLevel) -> int:
    return {"short": 220, "medium": 420, "long": 700}[level]


def _ai_map_cluster(query: str, title: str, hits: List[_Hit], detail: DetailLevel) -> str:
    client = get_ollama_client()
    docs_block = "\n".join(
        [
            f"- ({i+1}) score={h.score:.4f} title={h.title}\n  snippet={_build_doc_snippet(h)}"
            for i, h in enumerate(hits[:8])
        ]
    )
    prompt = f"""You are an intelligence analyst.
Write in Arabic. Output must be Markdown.

User question:
{query}

Cluster:
{title}

Evidence (top items):
{docs_block}

Task:
- Summarize this cluster in 5-8 lines (more detail if requested).
- Mention the most important facts and the uncertainty if any.
"""
    try:
        return client.generate(prompt=prompt, system="Return Markdown only.", temperature=0.2, max_tokens=_detail_to_tokens(detail))
    except Exception:
        # fallback: simple bullet list
        lines = [f"**{title}**"]
        for h in hits[:5]:
            lines.append(f"- {h.title}")
        return "\n".join(lines)


def _ai_reduce(query: str, cluster_summaries: List[Tuple[str, str]], evidence: List[_Hit], detail: DetailLevel) -> str:
    client = get_ollama_client()
    clusters_md = "\n\n".join([f"### {t}\n{s}" for t, s in cluster_summaries])
    ev_md = "\n".join([f"- score={h.score:.4f} title={h.title}" for h in evidence[:20]])
    prompt = f"""You are an intelligence analyst.
Write in Arabic. Output must be Markdown.

User question:
{query}

Cluster summaries:
{clusters_md}

Evidence IDs:
{ev_md}

Return:
## Executive Summary
## Key Developments
## Trends
## Gaps / What we don't know
## Answer

Do NOT include any internal IDs or UUIDs in the output text.
Executive Summary must be 2-3 short coherent paragraphs.
"""
    try:
        out = client.generate(prompt=prompt, system="Return Markdown only.", temperature=0.2, max_tokens=max(_detail_to_tokens(detail), 420))
    except Exception:
        # fallback: stitch summaries
        out = f"## Answer\n\n{clusters_md}\n"

    # Post-processing: If Key Developments table is empty, replace with bullets from top evidence
    try:
        if out and ("## Key Developments" in out) and ("| التاريخ" in out or "| التاريخ |" in out):
            lines = out.splitlines()
            idx = next((i for i, ln in enumerate(lines) if ln.strip().lower().startswith("## key developments")), None)
            if idx is not None:
                # find next section header
                j = idx + 1
                while j < len(lines) and not lines[j].strip().startswith("## "):
                    j += 1
                section = "\n".join(lines[idx + 1 : j]).strip()
                pipe_rows = [ln for ln in section.splitlines() if "|" in ln]
                # header-only tables usually have 2 lines with pipes: header + --- separator
                if len(pipe_rows) <= 2:
                    bullets = ["## Key Developments", ""]
                    for h in (evidence or [])[:5]:
                        bullets.append(f"- {h.title}")
                    lines[idx:j] = bullets
                    out = "\n".join(lines)
    except Exception:
        pass

    return _sanitize_ai_brief_markdown(out)


def _sanitize_ai_brief_markdown(md: str) -> str:
    text = str(md or "")
    if not text:
        return text

    text = _UUID_RE.sub("", text)
    text = _ID_TOKEN_RE.sub("", text)
    text = re.sub(r"\b(?:id|doc_id|event_id|alert_id)\s*[:=]\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\(\s*\)", "", text)

    m = re.search(r"(?is)(##\s*Executive Summary\s*)(.*?)(?=\n##\s|\Z)", text)
    if m:
        section = (m.group(2) or "").strip()
        section = re.sub(r"\*{1,2}", "", section)
        section = re.sub(r"\s+", " ", section).strip(" -:؛،")

        parts: List[str] = []
        sents = [x.strip() for x in re.split(r"(?<=[\.؟!])\s+", section) if x.strip()]
        if len(sents) >= 3:
            parts = [" ".join(sents[:2]).strip(), " ".join(sents[2:4]).strip(), " ".join(sents[4:6]).strip()]
            parts = [p for p in parts if p]
        elif len(section) >= 200:
            clauses = [c.strip() for c in re.split(r"[،؛;]+", section) if c and c.strip()]
            if len(clauses) >= 6:
                chunk = max(2, len(clauses) // 3)
                p1 = "، ".join(clauses[:chunk]).strip()
                p2 = "، ".join(clauses[chunk:chunk * 2]).strip()
                p3 = "، ".join(clauses[chunk * 2:]).strip()
                parts = [p for p in [p1, p2, p3] if p]

        if parts:
            normalized = []
            for p in parts:
                p = p.strip()
                if p and not p.endswith((".", "؟", "!")):
                    p += "."
                normalized.append(p)
            text = text[: m.start(2)] + "\n\n" + "\n\n".join(normalized) + text[m.end(2) :]

    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def _extract_brief_preview(answer_md: str) -> str:
    """
    Build a short output preview (200-400 chars) from the Executive Summary if present,
    else from the start of the answer.
    """
    s = (answer_md or "").strip()
    if not s:
        return ""
    try:
        # Prefer Executive Summary section content
        m = re.search(r"(?is)##\s*Executive Summary\s*(.*?)(?:\n##\s|\Z)", s)
        if m:
            chunk = (m.group(1) or "").strip()
            if chunk:
                s = chunk
    except Exception:
        pass
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > 380:
        return s[:380] + "…"
    return s[:380]


def _safe_log_ai_brief_output(
    *,
    current_user: dict,
    input_hash: str,
    input_payload: dict,
    output_payload: dict,
    output_preview: str,
    status_value: str,
    confidence_int: Optional[int],
    duration_ms: Optional[int],
    error_type: Optional[str] = None,
    error_message: Optional[str] = None,
) -> None:
    """
    Best-effort logging of AI Briefing result into ai_outputs.
    Must never fail the endpoint.
    """
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            user_id = current_user.get("sub") if isinstance(current_user, dict) else None
            role_val = None
            if isinstance(current_user, dict):
                role_val = current_user.get("role") or current_user.get("roles")
            if isinstance(role_val, list):
                role_val = ",".join([str(x) for x in role_val if x is not None])

            model_name = getattr(settings, "OLLAMA_MODEL", None) or "unknown"
            provider_name = "ollama"

            ai_output = AIOutput(
                object_type="brief",
                object_id=input_hash or "briefing",
                task="ai_briefing",
                model=model_name,
                provider=provider_name,
                prompt_name="ai_briefing",
                prompt_version="1.0.0",
                input_hash=input_hash,
                input_preview=str((input_payload or {}).get("q") or "")[:4000],
                input_json=input_payload,
                output_json=output_payload,
                output_preview=output_preview or None,
                confidence=confidence_int,
                quality_score=(confidence_int / 100.0) if isinstance(confidence_int, int) else None,
                duration_ms=duration_ms,
                tokens_used=None,
                cost_usd=None,
                error_type=error_type,
                error_message=error_message,
                created_by=user_id or "system",
                created_by_role=str(role_val) if role_val else None,
                requested_by=user_id or None,
                status=status_value or "active",
            )
            session.add(ai_output)
            session.commit()
        finally:
            session.close()
    except Exception as e:
        logger.error("AI Briefing: failed to log AIOutput: %s", e, exc_info=True)


@router.post("/brief", response_model=BriefResponse)
async def ai_brief(req: BriefRequest, current_user: dict = Depends(get_current_user)):
    t0 = time.time()
    query = (req.query or "").strip()
    if not query:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="query is required")

    source_ids = _coerce_source_ids(req.source_ids)
    allowed_types = req.types or ["news", "documents"]
    cutoff = datetime.utcnow() - timedelta(days=req.time_range_days)

    cache_payload = {
        "format_version": 2,
        "q": query,
        "time_range_days": req.time_range_days,
        "types": allowed_types,
        "source_ids": source_ids or [],
        "limit": req.limit,
        "detail_level": req.detail_level,
    }
    cache_key = make_cache_key("ai_brief", cache_payload)

    cached = get_cached_json(cache_key)
    if cached:
        try:
            cached["meta"]["cached"] = True
            resp_cached = BriefResponse.model_validate(cached)
            # Best-effort DB logging (must not affect response)
            try:
                _safe_log_ai_brief_output(
                    current_user=current_user,
                    input_hash=cache_key,
                    input_payload=cache_payload,
                    output_payload=cached,
                    output_preview=_extract_brief_preview(getattr(resp_cached, "answer_md", "")),
                    status_value="active",
                    confidence_int=int(min(100, max(0, (resp_cached.meta.used if resp_cached.meta else 0)))) if getattr(resp_cached, "meta", None) else None,
                    duration_ms=int((time.time() - t0) * 1000),
                )
            except Exception:
                pass
            return resp_cached
        except Exception:
            pass

    # Retrieval (query normalization + expansion)
    terms = normalize_and_expand_query(query)
    try:
        merged_by_id: Dict[str, _Hit] = {}
        for term in terms:
            term = (term or "").strip()
            if not term:
                continue
            term_hits = _retrieve(query=term, cutoff=cutoff, limit=req.limit, source_ids=source_ids, allowed_types=allowed_types)
            for h in term_hits:
                if not h.id:
                    continue
                cur = merged_by_id.get(h.id)
                if cur is None or (h.score or 0.0) > (cur.score or 0.0):
                    merged_by_id[h.id] = h
        hits = list(merged_by_id.values())
        hits.sort(key=lambda x: x.score or 0.0, reverse=True)
        hits = _normalize_scores(hits)
        hits = hits[: req.limit]
    except Exception as e:
        logger.error(f"Brief retrieval failed: {e}", exc_info=True)
        # Best-effort failed logging (must not affect error response)
        try:
            _safe_log_ai_brief_output(
                current_user=current_user,
                input_hash=cache_key,
                input_payload=cache_payload,
                output_payload={"error": "retrieval_failed", "message": str(e), "request": cache_payload},
                output_preview="Retrieval failed",
                status_value="failed",
                confidence_int=None,
                duration_ms=int((time.time() - t0) * 1000),
                error_type="retrieval_failed",
                error_message=str(e),
            )
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Retrieval failed: {str(e)}")

    if not hits:
        resp = BriefResponse(
            answer_md="## Answer\n\nلا توجد نتائج كافية ضمن النطاق الزمني المحدد.",
            clusters=[],
            evidence=[],
            meta=BriefMeta(used=0, time_range_days=req.time_range_days, model=getattr(settings, "OLLAMA_MODEL", "unknown"), cached=False),
        )
        # Best-effort logging for empty result
        try:
            _safe_log_ai_brief_output(
                current_user=current_user,
                input_hash=cache_key,
                input_payload=cache_payload,
                output_payload=resp.model_dump(),
                output_preview=_extract_brief_preview(resp.answer_md),
                status_value="degraded",
                confidence_int=0,
                duration_ms=int((time.time() - t0) * 1000),
            )
        except Exception:
            pass
        set_cached_json(cache_key, resp.model_dump(), ttl_seconds=1800)
        return resp

    # Clustering
    clusters_raw = _cluster_hits(hits)

    # Map summaries per cluster
    cluster_summaries: List[Tuple[str, str]] = []
    clusters_out: List[BriefCluster] = []
    for title, chits in clusters_raw:
        summary = _ai_map_cluster(query=query, title=title, hits=chits, detail=req.detail_level)
        cluster_summaries.append((title, summary))

        top_sources = [
            BriefTopSource(id=h.id, type=h.type, title=h.title, score=round(h.score, 4))
            for h in chits[:5]
        ]
        clusters_out.append(
            BriefCluster(
                title=title,
                summary=summary,
                doc_ids=[h.id for h in chits],
                top_sources=top_sources,
            )
        )

    # Reduce to final answer
    answer_md = _ai_reduce(query=query, cluster_summaries=cluster_summaries, evidence=hits, detail=req.detail_level)

    # Evidence list (top N by score)
    evidence_sorted = sorted(hits, key=lambda x: x.score, reverse=True)[: min(50, len(hits))]
    # Dedup evidence by canonical url (preferred) else normalized title, keeping highest score
    best_by_key: Dict[str, _Hit] = {}
    for h in evidence_sorted:
        key = ""
        if h.source_url:
            try:
                key = canonicalize_url(h.source_url) or ""
            except Exception:
                key = ""
        if not key:
            key = _normalize_query_text(h.title).lower()
        if not key:
            key = h.id
        cur = best_by_key.get(key)
        if cur is None or (h.score or 0.0) > (cur.score or 0.0):
            best_by_key[key] = h

    evidence_out: List[BriefEvidence] = []
    for h in sorted(best_by_key.values(), key=lambda x: x.score or 0.0, reverse=True)[: min(50, len(best_by_key))]:
        url = canonicalize_url(h.source_url) if h.source_url else None
        evidence_out.append(
            BriefEvidence(
                id=h.id,
                type=h.type,
                title=h.title,
                url=url,
                published_at=h.published_at.isoformat() if h.published_at else None,
                score=round(h.score, 4),
            )
        )

    resp = BriefResponse(
        answer_md=answer_md,
        clusters=clusters_out,
        evidence=evidence_out,
        meta=BriefMeta(
            used=len(hits),
            time_range_days=req.time_range_days,
            model=getattr(settings, "OLLAMA_MODEL", "unknown"),
            cached=False,
        ),
    )

    # Best-effort AIOutput logging (must not affect response)
    try:
        used = len(hits)
        degraded = used < MIN_HITS or len(evidence_out) < 5
        status_value = "degraded" if degraded else "active"
        # Confidence heuristic (0-100): based on used vs MIN_HITS
        conf = int(round(min(1.0, float(used) / float(max(MIN_HITS, 1))) * 100))
        _safe_log_ai_brief_output(
            current_user=current_user,
            input_hash=cache_key,
            input_payload=cache_payload,
            output_payload=resp.model_dump(),
            output_preview=_extract_brief_preview(answer_md),
            status_value=status_value,
            confidence_int=conf,
            duration_ms=int((time.time() - t0) * 1000),
        )
    except Exception:
        pass

    set_cached_json(cache_key, resp.model_dump(), ttl_seconds=1800)
    return resp

