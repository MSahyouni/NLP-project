"""
Entity resolution / merge service (P0-1).

Goal:
- Suggest duplicates using normalized name + alias overlap + similarity
- Merge entities deterministically (no AI required)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from core.entities.normalization import jaccard_similarity, normalize_name
from core.storage.database import CanonicalEntity, CanonicalEntityMention, CanonicalEntityRelation


def _safe_aliases(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(x) for x in value if x]
    return []


def suggest_duplicates(
    session: Session,
    *,
    limit: int = 20,
    min_similarity: float = 0.85,
) -> List[Dict[str, Any]]:
    """
    Suggest possible duplicate canonical entities.

    Heuristic:
    - compare normalized canonical_name within same entity_type
    - if exact match or Jaccard >= threshold -> candidate
    """
    entities: List[CanonicalEntity] = session.query(CanonicalEntity).all()

    by_type: Dict[str, List[CanonicalEntity]] = {}
    for e in entities:
        et = getattr(e, "entity_type", None) or None
        by_type.setdefault(et or "unknown", []).append(e)

    suggestions: List[Dict[str, Any]] = []
    for et, bucket in by_type.items():
        bucket_sorted = sorted(bucket, key=lambda x: normalize_name(x.canonical_name))
        for i in range(len(bucket_sorted)):
            for j in range(i + 1, min(i + 10, len(bucket_sorted))):
                a = bucket_sorted[i]
                b = bucket_sorted[j]
                name_a = a.canonical_name
                name_b = b.canonical_name
                na = normalize_name(name_a)
                nb = normalize_name(name_b)
                if not na or not nb:
                    continue
                if na == nb:
                    score = 1.0
                else:
                    score = jaccard_similarity(name_a, name_b)
                if score >= min_similarity:
                    suggestions.append(
                        {
                            "entity_type": et,
                            # UI expects canonical_name/type/aliases/confidence for merge workflow.
                            # Keep "name" for backward compatibility (older clients).
                            "a": {
                                "id": a.id,
                                "canonical_name": name_a,
                                "name": name_a,
                                "type": getattr(a, "entity_type", None),
                                "aliases": _safe_aliases(getattr(a, "aliases", None)),
                                "confidence": float(getattr(a, "confidence", 0.0) or 0.0),
                            },
                            "b": {
                                "id": b.id,
                                "canonical_name": name_b,
                                "name": name_b,
                                "type": getattr(b, "entity_type", None),
                                "aliases": _safe_aliases(getattr(b, "aliases", None)),
                                "confidence": float(getattr(b, "confidence", 0.0) or 0.0),
                            },
                            "similarity": round(score, 3),
                        }
                    )
                    if len(suggestions) >= limit:
                        return suggestions
    return suggestions


def merge_entities(
    session: Session,
    *,
    primary_id: str,
    secondary_id: str,
    reason: Optional[str] = None,
) -> Tuple[CanonicalEntity, CanonicalEntity]:
    """
    Merge secondary entity into primary entity:
    - union aliases
    - move mentions to primary
    - rewire relations to primary
    - delete secondary
    """
    if primary_id == secondary_id:
        raise ValueError("primary_id and secondary_id must be different")

    primary = session.query(CanonicalEntity).filter(CanonicalEntity.id == primary_id).first()
    secondary = session.query(CanonicalEntity).filter(CanonicalEntity.id == secondary_id).first()
    if not primary or not secondary:
        raise ValueError("Entity not found")

    # merge aliases
    aliases = set(_safe_aliases(getattr(primary, "aliases", None)))
    aliases |= set(_safe_aliases(getattr(secondary, "aliases", None)))

    # include their names/texts as aliases (if different)
    for candidate in [primary.canonical_name, secondary.canonical_name]:
        if candidate:
            aliases.add(str(candidate))

    primary.aliases = sorted(aliases)

    # store merge info in meta_data for traceability (audit logging will be added in P0-5)
    try:
        meta = primary.meta_data if isinstance(primary.meta_data, dict) else {}
        meta.setdefault("merge_history", []).append(
            {
                "merged_entity_id": secondary.id,
                "merged_name": secondary.canonical_name,
                "reason": reason,
            }
        )
        primary.meta_data = meta
    except Exception:
        # do not fail merge due to metadata
        pass

    # move mentions
    session.query(CanonicalEntityMention).filter(
        CanonicalEntityMention.canonical_entity_id == secondary.id
    ).update(
        {"canonical_entity_id": primary.id}
    )

    # rewire relations
    session.query(CanonicalEntityRelation).filter(
        CanonicalEntityRelation.source_canonical_entity_id == secondary.id
    ).update(
        {"source_canonical_entity_id": primary.id}
    )
    session.query(CanonicalEntityRelation).filter(
        CanonicalEntityRelation.target_canonical_entity_id == secondary.id
    ).update(
        {"target_canonical_entity_id": primary.id}
    )

    # delete secondary
    session.delete(secondary)
    session.flush()

    return primary, secondary

