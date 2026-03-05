"""
Database Schema
مخطط قاعدة البيانات باستخدام SQLAlchemy
"""

from sqlalchemy import create_engine, event, Index, Column, String, Text, DateTime, Float, Integer, Boolean, JSON, ForeignKey, Table, UniqueConstraint
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from sqlalchemy.dialects.sqlite import dialect as sqlite_dialect
from datetime import datetime
import uuid
import os

# دعم SQLite و PostgreSQL
try:
    from sqlalchemy.dialects.postgresql import UUID
    POSTGRES_AVAILABLE = True
except ImportError:
    POSTGRES_AVAILABLE = False

Base = declarative_base()


# جدول العلاقات (Many-to-Many)
document_entity_association = Table(
    'document_entities',
    Base.metadata,
    Column('document_id', String, ForeignKey('documents.id')),
    Column('entity_id', String, ForeignKey('entities.id'))
)

document_category_association = Table(
    'document_categories',
    Base.metadata,
    Column('document_id', String, ForeignKey('documents.id')),
    Column('category_id', String, ForeignKey('categories.id'))
)


class Source(Base):
    """جدول المصادر مع Trust Score و Tagging"""
    __tablename__ = 'sources'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)  # اسم المصدر
    url = Column(String, nullable=False)  # رابط المصدر
    canonical_url = Column(String, nullable=True)  # URL موحد (بدون UTM parameters)
    source_type = Column(String, nullable=False)  # RSS, WEB, TWITTER, etc.
    trust_score = Column(Float, default=0.5, nullable=False)  # 0.0 - 1.0
    source_tag = Column(String, nullable=False)  # OFFICIAL, SEMI_OFFICIAL, MEDIA, INDIVIDUAL
    language = Column(String, default='ar', nullable=False)  # لغة المصدر

    # =========================
    # P0-2 Source Profile Fields (additive)
    # =========================
    profile_type = Column(String, nullable=True)  # media|social|ngo|gov|other
    reliability_grade = Column(String, nullable=True)  # A-F
    bias_vector = Column(JSON, nullable=True)  # {"political": "...", "geographic": "...", "notes": "..."}
    historical_accuracy = Column(Integer, nullable=True)  # 0-100
    notes = Column(Text, nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)  # تفعيل/تعطيل المصدر
    last_checked = Column(DateTime, default=datetime.now)
    check_count = Column(Integer, default=0)  # عدد مرات الفحص
    success_count = Column(Integer, default=0)  # عدد مرات النجاح
    error_count = Column(Integer, default=0)  # عدد مرات الفشل
    meta_data = Column(JSON, default={})  # معلومات إضافية
    created_at = Column(DateTime, default=datetime.now)
    
    # العلاقات
    documents = relationship('Document', back_populates='source_ref')

    __table_args__ = (
        Index("idx_sources_reliability_grade", "reliability_grade"),
        Index("idx_sources_profile_type", "profile_type"),
    )


class Document(Base):
    """جدول المستندات"""
    __tablename__ = 'documents'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(Text, nullable=False)
    content = Column(Text, nullable=False)
    source = Column(String, nullable=False)  # اسم المصدر (للتوافق مع الكود القديم)
    source_id = Column(String, ForeignKey('sources.id'), nullable=True)  # رابط للمصدر
    source_url = Column(Text, nullable=False)
    content_hash = Column(String, nullable=True)  # Hash للمحتوى (للكشف عن التكرار)
    published_at = Column(DateTime, nullable=False)
    collected_at = Column(DateTime, default=datetime.now, nullable=False)
    language = Column(String, default='ar', nullable=False)
    is_duplicate = Column(Boolean, default=False, nullable=False)  # هل هو مكرر؟
    duplicate_of = Column(String, ForeignKey('documents.id'), nullable=True)  # رابط للمستند الأصلي
    meta_data = Column(JSON, default={})  # metadata محجوز في SQLAlchemy
    
    # حقول جودة الاستخراج (تحسينات جديدة)
    quality_score = Column(Float, nullable=True)  # درجة الجودة (0.0 - 1.0) - محسوبة من Quality Gate
    extraction_confidence = Column(Float, nullable=True)  # ثقة الاستخراج (0.0 - 1.0)
    source_reliability_score = Column(Float, nullable=True)  # موثوقية المصدر (0.0 - 1.0)
    last_quality_check = Column(DateTime, nullable=True)  # آخر فحص جودة
    quality_flags = Column(JSON, nullable=True)  # أعلام الجودة (قائمة)
    
    # Document Visibility (P2)
    visibility = Column(String, default='public', nullable=False)  # public, internal, restricted
    
    # العلاقات
    entities = relationship('Entity', secondary=document_entity_association, back_populates='documents')
    classifications = relationship('Classification', back_populates='document')
    categories = relationship('Category', secondary=document_category_association, back_populates='documents')
    events = relationship('EventDocument', back_populates='document')
    source_ref = relationship('Source', back_populates='documents')
    duplicates = relationship('Document', remote_side=[id], foreign_keys=[duplicate_of])
    
    # فهرسة للأداء (P0)
    __table_args__ = (
        Index('idx_doc_published_at', published_at),
        Index('idx_doc_collected_at', collected_at),
        Index('idx_doc_source', source),
        Index('idx_doc_source_url', source_url),
        Index('idx_doc_content_hash', content_hash),
        Index('idx_doc_published_source', published_at, source),  # Composite index
    )


class DocumentEmbedding(Base):
    """تخزين متجه التضمين للمستند (للبحث الدلالي عند تفعيل AI_SEARCH_SEMANTIC)."""
    __tablename__ = "document_embeddings"
    document_id = Column(String, ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True)
    embedding_json = Column(Text, nullable=False)  # JSON array of floats
    model_version = Column(String, nullable=False)
    updated_at = Column(DateTime, default=datetime.now, nullable=False)


class Entity(Base):
    """جدول الكيانات المسماة (Legacy - mention-level)."""
    __tablename__ = 'entities'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    text = Column(Text, nullable=False)
    label = Column(String, nullable=False)  # PERSON, ORGANIZATION, LOCATION, EVENT, DATE, etc.
    confidence = Column(Float, nullable=False)
    document_id = Column(String, ForeignKey('documents.id'), nullable=False)
    start_pos = Column(Integer, nullable=False)
    end_pos = Column(Integer, nullable=False)
    meta_data = Column(JSON, default={})  # metadata محجوز في SQLAlchemy
    created_at = Column(DateTime, default=datetime.now)
    
    # العلاقات
    documents = relationship('Document', secondary=document_entity_association, back_populates='entities')
    document = relationship('Document', foreign_keys=[document_id])


# =====================================================
# P0-1 Entity Intelligence Layer (Canonical entities)
# =====================================================


class CanonicalEntity(Base):
    """Canonical entity profile (P0-1)."""

    __tablename__ = "canonical_entities"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    entity_type = Column("type", String, nullable=False)  # person|org|location
    canonical_name = Column(Text, nullable=False)
    aliases = Column(JSON, default=list)  # list[str]
    confidence = Column(Float, default=0.5, nullable=False)
    meta_data = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("idx_canonical_entities_type_name", "type", "canonical_name"),
    )


class CanonicalEntityMention(Base):
    """Entity mention mapped to a canonical entity (P0-1)."""

    __tablename__ = "entity_mentions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    canonical_entity_id = Column(String, ForeignKey("canonical_entities.id"), nullable=False)
    document_id = Column(String, ForeignKey("documents.id"), nullable=False)
    span_text = Column(Text, nullable=False)
    start_offset = Column(Integer, nullable=False)
    end_offset = Column(Integer, nullable=False)
    confidence = Column(Float, default=0.5, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    canonical_entity = relationship("CanonicalEntity", foreign_keys=[canonical_entity_id])
    document = relationship("Document", foreign_keys=[document_id])

    __table_args__ = (
        Index("idx_entity_mentions_canonical_entity", canonical_entity_id),
        Index("idx_entity_mentions_document", document_id),
        Index("idx_entity_mentions_created", created_at),
    )


class CanonicalEntityRelation(Base):
    """Relation between two canonical entities (P0-1)."""

    __tablename__ = "entity_relations"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_canonical_entity_id = Column(String, ForeignKey("canonical_entities.id"), nullable=False)
    target_canonical_entity_id = Column(String, ForeignKey("canonical_entities.id"), nullable=False)
    relation_type = Column(String, nullable=False)
    confidence = Column(Float, default=0.5, nullable=False)
    evidence_document_id = Column(String, ForeignKey("documents.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    source_canonical_entity = relationship(
        "CanonicalEntity", foreign_keys=[source_canonical_entity_id]
    )
    target_canonical_entity = relationship(
        "CanonicalEntity", foreign_keys=[target_canonical_entity_id]
    )
    evidence_document = relationship("Document", foreign_keys=[evidence_document_id])

    __table_args__ = (
        Index("idx_entity_relations_src", source_canonical_entity_id),
        Index("idx_entity_relations_tgt", target_canonical_entity_id),
        Index("idx_entity_relations_type", relation_type),
        Index("idx_entity_relations_created", created_at),
    )


class Category(Base):
    """جدول الفئات"""
    __tablename__ = 'categories'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, unique=True, nullable=False)
    code = Column(String, unique=True, nullable=False)  # SECURITY, MILITARY, etc.
    description = Column(Text)
    is_primary = Column(Boolean, default=True)  # فئة رئيسية أم ثانوية
    created_at = Column(DateTime, default=datetime.now)
    
    # العلاقات
    documents = relationship('Document', secondary=document_category_association, back_populates='categories')
    classifications = relationship('Classification', back_populates='category')


class Classification(Base):
    """جدول التصنيفات"""
    __tablename__ = 'classifications'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id = Column(String, ForeignKey('documents.id'), nullable=False)
    primary_category_id = Column(String, ForeignKey('categories.id'), nullable=False)
    confidence = Column(Float, nullable=False)
    meta_data = Column(JSON, default={})  # metadata محجوز في SQLAlchemy
    created_at = Column(DateTime, default=datetime.now)
    
    # العلاقات
    document = relationship('Document', back_populates='classifications')
    category = relationship('Category', back_populates='classifications')
    secondary_categories = relationship(
        'Category',
        secondary='classification_secondary_categories',
        backref='secondary_classifications'
    )


# جدول العلاقات للفئات الثانوية
classification_secondary_categories = Table(
    'classification_secondary_categories',
    Base.metadata,
    Column('classification_id', String, ForeignKey('classifications.id')),
    Column('category_id', String, ForeignKey('categories.id'))
)


class Event(Base):
    """جدول الأحداث"""
    __tablename__ = 'events'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(Text, nullable=False)
    description = Column(Text)
    category_id = Column(String, ForeignKey('categories.id'))
    trend_score = Column(Float, default=0.0)
    first_seen = Column(DateTime, nullable=False)
    last_updated = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # حقول Event Engine
    status = Column(String, default='emerging')  # emerging, active, escalating, resolved, archived
    confidence_score = Column(Float, default=0.0)  # Event Confidence Score
    source_count = Column(Integer, default=0)  # عدد المصادر
    geographic_locations = Column(JSON, default=[])  # المواقع الجغرافية

    # =========================
    # P0-3 Event Intelligence Schema (additive)
    # =========================
    what_happened = Column(Text, nullable=True)  # facts: what happened
    where_text = Column(Text, nullable=True)  # facts: where
    when_ts = Column(DateTime, nullable=True)  # facts: when (timestamp)
    actor_canonical_entity_ids = Column(JSON, default=[])  # list[str] of canonical_entities.id
    assessment_text = Column(Text, nullable=True)  # assessment/judgment text
    intel_confidence = Column(Integer, nullable=True)  # 0-100 (separate from confidence_score 0-1)
    sources_document_ids = Column(JSON, default=[])  # list[str] of documents.id (summary cache)
    competing_hypotheses = Column(JSON, default=[])  # list[dict] (structured hypotheses)

    # =========================
    # P1: Separate AI output vs Analyst judgment (additive)
    # =========================
    ai_assessment_text = Column(Text, nullable=True)
    ai_confidence = Column(Integer, nullable=True)  # 0-100
    ai_generated_at = Column(DateTime, nullable=True)
    analyst_judgment_text = Column(Text, nullable=True)
    analyst_confidence_override = Column(Integer, nullable=True)  # 0-100
    analyst_overridden_at = Column(DateTime, nullable=True)
    analyst_overridden_by = Column(String, nullable=True)
    
    # حقول Strategic Analysis
    strategic_analysis = Column(JSON, default={})  # التحليل الاستراتيجي
    scenario_projection = Column(JSON, default={})  # إسقاط السيناريوهات
    context_links = Column(JSON, default=[])  # روابط السياق
    
    # حقول AI Summary
    ai_summary = Column(Text, nullable=True)  # ملخص AI منظم (JSON)
    ai_analyzed_at = Column(DateTime, nullable=True)  # وقت آخر تحليل AI
    primary_document_id = Column(String, ForeignKey('documents.id'), nullable=True)
    
    meta_data = Column(JSON, default={})  # metadata محجوز في SQLAlchemy
    
    # العلاقات
    category = relationship('Category')
    documents = relationship('EventDocument', back_populates='event')
    entities = relationship('EventEntity', back_populates='event')
    alerts = relationship('Alert', back_populates='event')


class EventDocument(Base):
    """جدول ربط الأحداث بالمستندات (Evidence Linking)"""
    __tablename__ = 'event_documents'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id = Column(String, ForeignKey('events.id'), nullable=False)
    document_id = Column(String, ForeignKey('documents.id'), nullable=False)
    relevance_score = Column(Float, default=1.0, nullable=False)  # درجة الصلة (0.0 - 1.0)
    link_type = Column(String, default='supporting', nullable=False)  # primary, supporting, duplicate, context
    temporal_score = Column(Float, nullable=True)  # درجة الصلة الزمنية
    source_trust_score = Column(Float, nullable=True)  # Trust Score للمصدر
    entity_match_score = Column(Float, nullable=True)  # درجة تطابق الكيانات
    overall_score = Column(Float, nullable=True)  # النقاط الإجمالية
    is_primary_evidence = Column(Boolean, default=False, nullable=False)  # دليل رئيسي؟
    evidence_type = Column(String, default='AUTO', nullable=False)  # AUTO, MANUAL, CONFIRMED
    created_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)
    meta_data = Column(JSON, default={})  # معلومات إضافية
    
    # العلاقات
    event = relationship('Event', back_populates='documents')
    document = relationship('Document', back_populates='events')
    
    # فهرسة للبحث السريع
    __table_args__ = (
        Index('idx_event_document', event_id, document_id),
        Index('idx_relevance_score', relevance_score),
        Index('idx_event_relevance', event_id, relevance_score),
        UniqueConstraint('event_id', 'document_id', name='uq_event_document'),
    )


class EventEntity(Base):
    """جدول ربط الأحداث بالكيانات"""
    __tablename__ = 'event_entities'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id = Column(String, ForeignKey('events.id'), nullable=False)
    entity_id = Column(String, ForeignKey('entities.id'), nullable=False)
    role = Column(String)  # MAIN, RELATED, LOCATION, etc.
    created_at = Column(DateTime, default=datetime.now)
    
    # العلاقات
    event = relationship('Event', back_populates='entities')
    entity = relationship('Entity')


class Alert(Base):
    """جدول التنبيهات"""
    __tablename__ = 'alerts'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id = Column(String, ForeignKey('events.id'), nullable=False)
    alert_type = Column(String, nullable=False)  # PATTERN, THRESHOLD, ANOMALY
    level = Column(String, nullable=False)  # TACTICAL, OPERATIONAL, STRATEGIC
    severity = Column(String, nullable=False)  # LOW, MEDIUM, HIGH, CRITICAL
    message = Column(Text, nullable=False)
    explanation = Column(Text)  # تفسير آلي للتنبيه (JSON)
    ai_explanation = Column(Text, nullable=True)  # تفسير AI منظم (JSON)
    ai_explained_at = Column(DateTime, nullable=True)  # وقت آخر تفسير AI
    created_at = Column(DateTime, default=datetime.now)
    acknowledged = Column(Boolean, default=False)
    acknowledged_at = Column(DateTime)
    acknowledged_by = Column(String)
    meta_data = Column(JSON, default={})  # metadata محجوز في SQLAlchemy
    
    # العلاقات
    event = relationship('Event', back_populates='alerts')


# =====================================================
# P0-4: Indicators & Warnings (I&W) Engine
# =====================================================

class Indicator(Base):
    """Indicators definition (P0-4)."""

    __tablename__ = "indicators"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    severity = Column(Integer, default=3, nullable=False)  # 1-5
    rule_json = Column(JSON, default={})  # deterministic rules
    time_window_hours = Column(Integer, default=24, nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("idx_indicators_enabled", "is_enabled"),
        Index("idx_indicators_severity", "severity"),
        Index("idx_indicators_created", "created_at"),
    )


class IndicatorHit(Base):
    """Indicator hit record (P0-4)."""

    __tablename__ = "indicator_hits"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    indicator_id = Column(String, ForeignKey("indicators.id"), nullable=False)
    event_id = Column(String, ForeignKey("events.id"), nullable=True)
    document_id = Column(String, ForeignKey("documents.id"), nullable=True)
    hit_time = Column(DateTime, nullable=False)  # time of the hit (e.g., doc published_at)
    evidence_json = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    indicator = relationship("Indicator")
    event = relationship("Event")
    document = relationship("Document")

    __table_args__ = (
        Index("idx_indicator_hits_indicator", "indicator_id"),
        Index("idx_indicator_hits_hit_time", "hit_time"),
        Index("idx_indicator_hits_created", "created_at"),
        Index("idx_indicator_hits_event", "event_id"),
        Index("idx_indicator_hits_document", "document_id"),
    )


# =====================================================
# P1: Hypothesis Tracking (structured, audit-friendly)
# =====================================================

class Hypothesis(Base):
    """Hypothesis linked to an event (P1)."""

    __tablename__ = "hypotheses"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    event_id = Column(String, ForeignKey("events.id"), nullable=False)
    title = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String, default="open", nullable=False)  # open|accepted|rejected
    confidence = Column(Integer, nullable=True)  # 0-100
    created_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    meta_data = Column(JSON, default={})

    event = relationship("Event")

    __table_args__ = (
        Index("idx_hypotheses_event", "event_id"),
        Index("idx_hypotheses_status", "status"),
        Index("idx_hypotheses_created", "created_at"),
    )


class HypothesisEvidence(Base):
    """Evidence supporting/contradicting a hypothesis (P1)."""

    __tablename__ = "hypothesis_evidence"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    hypothesis_id = Column(String, ForeignKey("hypotheses.id"), nullable=False)
    document_id = Column(String, ForeignKey("documents.id"), nullable=True)
    stance = Column(String, default="support", nullable=False)  # support|contradict|neutral
    note = Column(Text, nullable=True)
    created_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    meta_data = Column(JSON, default={})

    hypothesis = relationship("Hypothesis")
    document = relationship("Document")

    __table_args__ = (
        Index("idx_hypothesis_evidence_hyp", "hypothesis_id"),
        Index("idx_hypothesis_evidence_doc", "document_id"),
        Index("idx_hypothesis_evidence_created", "created_at"),
    )


# =====================================================
# P2: Early-warning thresholds + narrative detection + content flags
# =====================================================

class EarlyWarningThreshold(Base):
    """Configurable thresholds for Early Warning System (P2)."""

    __tablename__ = "early_warning_thresholds"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    scope = Column(String, default="global", nullable=False)  # global|category|region
    scope_value = Column(String, nullable=True)
    metric = Column(String, nullable=False)  # e.g. anomaly_deviation_threshold
    value = Column(Float, nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("idx_ew_thresholds_metric", "metric"),
        Index("idx_ew_thresholds_scope", "scope", "scope_value"),
        Index("idx_ew_thresholds_enabled", "is_enabled"),
    )


class ContentFlag(Base):
    """Deception/propaganda flags attached to objects (P2)."""

    __tablename__ = "content_flags"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    object_type = Column(String, nullable=False)  # document|event|source
    object_id = Column(String, nullable=False)
    flag_type = Column(String, nullable=False)  # propaganda|deception|misinfo|narrative|other
    severity = Column(Integer, default=3, nullable=False)  # 1-5
    status = Column(String, default="open", nullable=False)  # open|confirmed|dismissed
    rationale_text = Column(Text, nullable=True)
    evidence_json = Column(JSON, default={})
    created_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("idx_content_flags_object", "object_type", "object_id"),
        Index("idx_content_flags_type", "flag_type"),
        Index("idx_content_flags_status", "status"),
        Index("idx_content_flags_created", "created_at"),
    )


class NarrativeRule(Base):
    """Rule describing an adversarial narrative (P2)."""

    __tablename__ = "narrative_rules"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    rule_json = Column(JSON, default={})  # keywords, logic, etc.
    time_window_hours = Column(Integer, default=24, nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("idx_narrative_rules_enabled", "is_enabled"),
        Index("idx_narrative_rules_created", "created_at"),
    )


class NarrativeHit(Base):
    """A narrative match against a document (P2)."""

    __tablename__ = "narrative_hits"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    rule_id = Column(String, ForeignKey("narrative_rules.id"), nullable=False)
    document_id = Column(String, ForeignKey("documents.id"), nullable=False)
    hit_time = Column(DateTime, nullable=False)
    score = Column(Float, default=0.0, nullable=False)
    evidence_json = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    rule = relationship("NarrativeRule")
    document = relationship("Document")

    __table_args__ = (
        Index("idx_narrative_hits_rule", "rule_id"),
        Index("idx_narrative_hits_doc", "document_id"),
        Index("idx_narrative_hits_hit_time", "hit_time"),
        Index("idx_narrative_hits_created", "created_at"),
    )


# Database Session
def get_database_engine(database_url: str):
    """إنشاء محرك قاعدة البيانات"""
    # SQLite يحتاج connect_args وإنشاء المجلد إذا لم يكن موجودًا
    if database_url.startswith("sqlite"):
        # استخراج مسار الملف من SQLite URL
        db_path = database_url.replace("sqlite:///", "").replace("sqlite://", "")
        db_dir = os.path.dirname(db_path)
        
        # إنشاء المجلد إذا لم يكن موجودًا
        if db_dir and db_dir != ".":
            os.makedirs(db_dir, exist_ok=True)
        # timeout: انتظار حتى 15 ثانية عند القفل لتقليل "database is locked"
        connect_args = {"check_same_thread": False, "timeout": 15}
        engine = create_engine(database_url, echo=False, connect_args=connect_args)

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=15000")  # 15 seconds in ms
            cursor.close()

        return engine
    else:
        return create_engine(database_url, echo=False)


def get_session_factory(engine):
    """إنشاء Session Factory"""
    return sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Annotation(Base):
    """جدول الملاحظات البشرية (غير AI)"""
    __tablename__ = "annotations"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    object_type = Column(String, nullable=False)  # event, alert, ai_output
    object_id = Column(String, nullable=False)  # ID الكائن المرتبط
    note = Column(Text, nullable=False)  # نص الملاحظة
    tags = Column(JSON, nullable=True)  # قائمة tags
    created_by = Column(String, nullable=False)  # user_id
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # فهرسة
    __table_args__ = (
        Index('idx_annotation_object', object_type, object_id),
        Index('idx_annotation_created', created_at),
        Index('idx_annotation_user', created_by),
    )


def init_database(engine):
    """تهيئة قاعدة البيانات (إنشاء الجداول)"""
    Base.metadata.create_all(engine)


def ensure_sqlite_schema(engine) -> None:
    """
    Ensure SQLite schema matches SQLAlchemy models (best-effort).

    - Creates missing tables (create_all)
    - Adds missing columns to existing tables (ALTER TABLE ADD COLUMN)

    SQLite does not support ALTER COLUMN or many constraint changes; this function
    is intended for local/dev "keep working" behavior when migrations weren't applied.
    """
    init_database(engine)
    try:
        if engine.dialect.name != "sqlite":
            return
    except Exception:
        return

    ddl_dialect = sqlite_dialect()
    with engine.connect() as conn:
        for table in Base.metadata.sorted_tables:
            try:
                rows = conn.exec_driver_sql(f'PRAGMA table_info("{table.name}")').fetchall()
            except Exception:
                continue
            existing_cols = set()
            try:
                # PRAGMA table_info columns: cid, name, type, notnull, dflt_value, pk
                existing_cols = {r[1] for r in rows}
            except Exception:
                continue

            for col in table.columns:
                if col.name in existing_cols:
                    continue
                try:
                    col_type = col.type.compile(dialect=ddl_dialect)
                except Exception:
                    col_type = "TEXT"
                if str(col_type).upper() == "JSON":
                    col_type = "TEXT"
                try:
                    conn.exec_driver_sql(
                        f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col_type}'
                    )
                except Exception:
                    # best-effort: ignore if column cannot be added
                    pass

# =========================
# AI Results Storage Tables
# =========================

class AISummary(Base):
    """حفظ نتائج تلخيص AI"""
    __tablename__ = "ai_summaries"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_type = Column(String, nullable=False)  # "event", "document", "direct"
    source_id = Column(String, nullable=False)    # معرف الحدث أو المستند أو الطلب
    
    # النص الأصلي
    original_text = Column(Text, nullable=False)
    original_length = Column(Integer, nullable=False)
    
    # نتيجة AI
    summary = Column(Text, nullable=False)
    summary_length = Column(Integer, nullable=False)
    summary_type = Column(String, nullable=False)  # "short", "medium", "long"
    language = Column(String, nullable=False, default="ar")
    
    # Explainable AI
    explanation = Column(Text, nullable=True)
    key_words = Column(JSON, nullable=True)  # مصفوفة الكلمات المفتاحية
    
    # Confidence Score
    confidence = Column(Integer, nullable=False, default=0)  # 0-100
    
    # Performance Metrics
    execution_time = Column(Float, nullable=False)  # seconds
    compression_ratio = Column(Float, nullable=False)
    
    # Metadata
    fallback = Column(Boolean, default=False)
    meta_data = Column(JSON, nullable=True)  # Traceability: model, prompt_name, prompt_version, content_hash, etc.
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AIAnalysis(Base):
    """حفظ نتائج تحليل AI العام"""
    __tablename__ = "ai_analyses"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_type = Column(String, nullable=False)
    source_id = Column(String, nullable=False)
    
    # النص الأصلي
    original_text = Column(Text, nullable=False)
    
    # نتائج التحليل
    analysis_result = Column(JSON, nullable=False)  # JSON object
    analysis_type = Column(String, nullable=False)  # "sentiment", "entities", "full"
    
    # Metadata
    confidence = Column(Integer, nullable=False, default=0)
    execution_time = Column(Float, nullable=False)
    language = Column(String, nullable=False, default="ar")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AIUsage(Base):
    """تتبع استخدام AI للإحصائيات والفواتير"""
    __tablename__ = "ai_usage"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=True)  # إذا كان مرتبط بمستخدم
    endpoint = Column(String, nullable=False)  # اسم الـ endpoint
    operation = Column(String, nullable=False)  # نوع العملية (event_summary, alert_explain, etc.)
    task = Column(String, nullable=True)  # نوع المهمة (مطابق لـ AIOutput.task)
    
    # معلومات AI
    model = Column(String, nullable=True)  # اسم النموذج المستخدم
    provider = Column(String, nullable=True)  # ollama, openai
    
    # التكلفة والإحصائيات
    tokens_used = Column(Integer, nullable=True)  # عدد الرموز المستخدمة
    cost = Column(Float, nullable=True)  # التكلفة المقدرة (USD)
    execution_time = Column(Float, nullable=False)  # بالثواني
    duration_ms = Column(Integer, nullable=True)  # بالميلي ثانية (أدق)
    
    # حالة الطلب
    success = Column(Boolean, default=True)
    error_type = Column(String, nullable=True)  # network_error, timeout, etc.
    error_message = Column(Text, nullable=True)
    
    # ربط بـ AIOutput (إن وجد)
    ai_output_id = Column(String, nullable=True)  # ForeignKey('ai_outputs.id')
    
    # التوقيت
    requested_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # فهرسة للبحث السريع
    __table_args__ = (
        Index('idx_ai_usage_user_date', user_id, requested_at),
        Index('idx_ai_usage_endpoint', endpoint),
        Index('idx_ai_usage_task', task),
        Index('idx_ai_usage_operation', operation),
        Index('idx_ai_usage_success', success),
        Index('idx_ai_usage_requested', requested_at),
    )


class AIUsageCounter(Base):
    """عدادات ذرية لاستخدام AI (Atomic Counters)"""
    __tablename__ = "ai_usage_counters"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    counter_key = Column(String, unique=True, nullable=False)  # مثل "global_daily:2026-01-27"
    counter_value = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # فهرسة
    __table_args__ = (
        Index('idx_ai_counter_key', counter_key),
        Index('idx_ai_counter_updated', updated_at),
    )


class AIOutput(Base):
    """تخزين مخرجات AI بشكل منظم وقابل للتتبع"""
    __tablename__ = "ai_outputs"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # ربط بالكائن الأصلي
    object_type = Column(String, nullable=False)  # event, alert, brief, document
    object_id = Column(String, nullable=False)  # معرف الكائن
    task = Column(String, nullable=False)  # event_summary, alert_explain, daily_brief
    
    # معلومات AI
    model = Column(String, nullable=False)  # اسم النموذج المستخدم
    provider = Column(String, nullable=False)  # ollama, openai
    
    # Prompt Versioning (للحوكمة والتتبع)
    prompt_name = Column(String, nullable=True)  # اسم الـ prompt (مثل "event_summary_v2")
    prompt_version = Column(String, nullable=True)  # إصدار الـ prompt (مثل "2.1.0")
    
    # Input/Output
    input_hash = Column(String, nullable=True)  # Hash للـ input (للكشف عن التكرار)
    input_preview = Column(Text, nullable=True)  # معاينة النص (1-4KB) للتحليل السريع
    input_json = Column(JSON, nullable=True)  # Input كامل (JSON) - اختياري
    output_json = Column(JSON, nullable=False)  # الناتج الكامل (JSONB في PostgreSQL)
    output_preview = Column(Text, nullable=True)  # معاينة سريعة (200-400 حرف)
    
    # الجودة (موحد: 0-100 int)
    confidence = Column(Integer, nullable=True)  # 0-100 (موحد في كل النظام)
    quality_score = Column(Float, nullable=True)  # 0.0-1.0 (للمقارنات الداخلية)
    
    # الأخطاء (عند failed)
    error_type = Column(String, nullable=True)  # network_error, timeout, invalid_response, etc.
    error_message = Column(Text, nullable=True)  # رسالة الخطأ التفصيلية
    
    # الأداء والتكلفة
    duration_ms = Column(Integer, nullable=True)  # مدة التنفيذ بالميلي ثانية
    tokens_used = Column(Integer, nullable=True)  # عدد الرموز المستخدمة (تقديري)
    cost_usd = Column(Float, nullable=True)  # التكلفة بالدولار (اختياري)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_by = Column(String, nullable=True)  # user_id أو "system"
    created_by_role = Column(String, nullable=True)  # role المستخدم (admin, analyst, etc.)
    requested_by = Column(String, nullable=True)  # user_id الذي طلب (قد يختلف عن created_by)
    
    # الحالة
    status = Column(String, default='active', nullable=False)  # active, superseded, failed, degraded
    
    # Review Locking (لتجنب مراجعة متزامنة)
    locked_by = Column(String, nullable=True)  # user_id الذي قفل المراجعة
    locked_until = Column(DateTime, nullable=True)  # وقت انتهاء القفل
    
    # فهرسة للبحث السريع
    __table_args__ = (
        Index('idx_ai_output_object', object_type, object_id),
        Index('idx_ai_output_task', task),
        Index('idx_ai_output_status', status),
        Index('idx_ai_output_created', created_at),
        Index('idx_ai_output_input_hash', input_hash),
        Index('idx_ai_output_prompt', prompt_name, prompt_version),
        Index('idx_ai_output_error', error_type),
        Index('idx_ai_output_locked', locked_by, locked_until),
    )


class AIReview(Base):
    """سجل مراجعة AI Outputs (تاريخي)"""
    __tablename__ = "ai_reviews"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    output_id = Column(String, ForeignKey('ai_outputs.id'), nullable=False)  # ربط بـ AIOutput
    
    # المراجع
    reviewer_id = Column(String, nullable=False)  # user_id المراجع
    reviewer_role = Column(String, nullable=True)  # role المراجع
    
    # القرار
    decision = Column(String, nullable=False)  # approve, reject, needs_work
    quality_score = Column(Integer, nullable=True)  # 1-5
    
    # Feedback
    is_accurate = Column(Boolean, nullable=True)
    is_complete = Column(Boolean, nullable=True)
    is_relevant = Column(Boolean, nullable=True)
    feedback_text = Column(Text, nullable=True)
    suggested_improvements = Column(JSON, nullable=True)  # قائمة تحسينات
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # العلاقات
    output = relationship('AIOutput', foreign_keys=[output_id])
    
    # فهرسة
    __table_args__ = (
        Index('idx_ai_review_output', output_id),
        Index('idx_ai_review_reviewer', reviewer_id),
        Index('idx_ai_review_decision', decision),
        Index('idx_ai_review_created', created_at),
    )


# =========================
# Document Quality Metrics Table
# =========================

class DocumentQualityMetrics(Base):
    """تتبع جودة الاستخراج والتحسينات المقترحة"""
    __tablename__ = "document_quality_metrics"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id = Column(String, ForeignKey('documents.id'), nullable=False)
    
    # نتائج فحص الجودة
    quality_score = Column(Float, nullable=False)  # 0.0 - 1.0
    quality_flags = Column(JSON, nullable=True)  # قائمة أعلام الجودة
    quality_reasons = Column(JSON, nullable=True)  # أسباب النتيجة
    
    # مقاييس الاستخراج
    extraction_method = Column(String, nullable=True)  # rss, web_scraper, twitter, etc.
    extraction_success = Column(Boolean, default=True, nullable=False)  # نجح الاستخراج؟
    extraction_errors = Column(JSON, nullable=True)  # أخطاء الاستخراج إن وجدت
    
    # تحليل المحتوى
    content_length = Column(Integer, nullable=True)  # طول المحتوى
    title_length = Column(Integer, nullable=True)  # طول العنوان
    detected_language = Column(String, nullable=True)  # اللغة المكتشفة
    language_confidence = Column(Float, nullable=True)  # ثقة كشف اللغة
    
    # تحليل المصدر
    source_trust_score = Column(Float, nullable=True)  # موثوقية المصدر
    source_category = Column(String, nullable=True)  # فئة المصدر
    
    # تحسينات مقترحة
    improvement_suggestions = Column(JSON, nullable=True)  # اقتراحات تحسين
    rejected_reason = Column(String, nullable=True)  # سبب الرفض إن كان مرفوضاً
    
    # Metadata
    checked_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    checked_by = Column(String, nullable=True)  # system, user_id
    
    # العلاقات
    document = relationship('Document', foreign_keys=[document_id])
    
    # فهرسة للبحث السريع
    __table_args__ = (
        Index('idx_doc_quality_doc', document_id),
        Index('idx_doc_quality_score', quality_score),
        Index('idx_doc_quality_checked', checked_at),
        Index('idx_doc_quality_extraction', extraction_method),
    )
