import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timedelta

from core.storage.database import Base, Document, Event, EventDocument, Entity
from core.events.linking import (
    create_event_from_document,
    link_document_to_event,
    unlink_document_from_event,
    suggest_events_for_document,
    recompute_evidence_for_event,
)


@pytest.fixture()
def session():
    engine = create_engine('sqlite:///:memory:', connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    s = Session()
    yield s
    s.close()


def create_doc(session, title, content, published_at=None, source='test'):
    d = Document(
        title=title,
        content=content,
        source=source,
        source_url='http://example.test',
        published_at=published_at or datetime.utcnow()
    )
    session.add(d)
    session.flush()
    return d


def test_create_event_from_document(session):
    doc = create_doc(session, 'Test Doc', 'Some content about event X')
    event = create_event_from_document(session, doc, title=None, event_type=None, link_type='primary', created_by='tester', auto_extract=False)
    session.commit()

    assert event is not None
    assert event.primary_document_id == doc.id

    links = session.query(EventDocument).filter(EventDocument.event_id == event.id).all()
    assert len(links) == 1
    link = links[0]
    assert link.is_primary_evidence
    assert link.document_id == doc.id


def test_link_unlink_and_single_primary(session):
    doc1 = create_doc(session, 'Doc 1', 'Alpha content')
    doc2 = create_doc(session, 'Doc 2', 'Beta content')
    event = Event(title='E1', description='e', first_seen=datetime.utcnow(), last_updated=datetime.utcnow())
    session.add(event)
    session.flush()

    link1 = link_document_to_event(session, event, doc1, 'primary', None, 'u')
    session.flush()
    assert event.primary_document_id == doc1.id
    assert link1.is_primary_evidence

    # link second as primary -> should become sole primary
    link2 = link_document_to_event(session, event, doc2, 'primary', None, 'u')
    session.flush()
    session.refresh(link1)
    session.refresh(link2)
    assert event.primary_document_id == doc2.id
    # link1 should no longer be primary
    assert not link1.is_primary_evidence
    assert link2.is_primary_evidence

    # unlink primary
    removed = unlink_document_from_event(session, event, doc2.id)
    session.flush()
    assert removed
    assert event.primary_document_id is None


def test_suggest_events_for_document(session):
    # create existing event with document around same time and overlapping tokens
    now = datetime.utcnow()
    doc_main = create_doc(session, 'Main Doc', 'Lead story about city attack', published_at=now)
    evt = create_event_from_document(session, doc_main, title='City Attack', event_type=None, link_type='primary', created_by='t', auto_extract=False)
    session.commit()

    # new doc to suggest
    candidate = create_doc(session, 'Candidate Doc', 'city attack reported in the capital', published_at=now + timedelta(hours=2))
    suggestions = suggest_events_for_document(session, candidate, limit=5)
    assert isinstance(suggestions, list)
    assert any(s['id'] == evt.id for s in suggestions)


def test_recompute_evidence(session):
    # create two docs and event
    now = datetime.utcnow()
    doc1 = create_doc(session, 'Doc A', 'Alice met Bob', published_at=now)
    doc2 = create_doc(session, 'Doc B', 'Reported meeting: Alice and Bob', published_at=now)

    # add entities to doc1 (primary)
    e1 = Entity(text='Alice', label='PERSON', confidence=0.9, document_id=doc1.id, start_pos=0, end_pos=5)
    e2 = Entity(text='Bob', label='PERSON', confidence=0.9, document_id=doc1.id, start_pos=10, end_pos=13)
    session.add_all([e1, e2])
    session.flush()

    event = create_event_from_document(session, doc1, title=None, event_type=None, link_type='primary', created_by='test', auto_extract=False)
    session.flush()

    # link second doc as supporting
    link = link_document_to_event(session, event, doc2, 'supporting', None, 'test')
    session.commit()

    # recompute
    updated = recompute_evidence_for_event(session, event.id)
    session.commit()

    assert updated >= 1
    refreshed = session.query(EventDocument).filter(EventDocument.id == link.id).first()
    assert refreshed.relevance_score <= 1.0
    assert refreshed.entity_match_score is not None
 