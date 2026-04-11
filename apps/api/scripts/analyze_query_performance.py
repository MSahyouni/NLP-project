"""
Query Performance Analysis
تحليل أداء الاستعلامات الرئيسية
"""

import sys
import os
API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()

from core.storage.database import get_database_engine, Document
from configs.settings import settings
from sqlalchemy import text
import json
from datetime import datetime

def analyze_queries():
    """تحليل أداء الاستعلامات الرئيسية"""
    engine = get_database_engine(settings.DATABASE_URL)
    
    # الاستعلامات الرئيسية
    queries = {
        "documents_list_newest": """
            SELECT id, title, source, published_at, collected_at 
            FROM documents 
            ORDER BY published_at DESC 
            LIMIT 10
        """,
        "documents_list_with_source_filter": """
            SELECT id, title, source, published_at 
            FROM documents 
            WHERE source = :source 
            ORDER BY published_at DESC 
            LIMIT 10
        """,
        "documents_search": """
            SELECT id, title, source 
            FROM documents 
            WHERE title ILIKE :search OR content ILIKE :search 
            LIMIT 10
        """,
        "documents_date_range": """
            SELECT id, title, published_at 
            FROM documents 
            WHERE published_at >= :date_from AND published_at <= :date_to 
            ORDER BY published_at DESC 
            LIMIT 10
        """
    }
    
    results = {}
    
    with engine.connect() as conn:
        for query_name, query_sql in queries.items():
            try:
                # PostgreSQL: EXPLAIN ANALYZE
                if 'postgresql' in settings.DATABASE_URL.lower():
                    explain_sql = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query_sql}"
                    result = conn.execute(text(explain_sql.replace(':source', "'test'").replace(':search', "'test'").replace(':date_from', "'2026-01-01'").replace(':date_to', "'2026-01-31'")))
                    explain_result = result.fetchone()[0]
                    
                    results[query_name] = {
                        "database": "postgresql",
                        "explain": explain_result,
                        "query_plan": explain_result[0].get('Plan', {}) if explain_result else {}
                    }
                else:
                    # SQLite: EXPLAIN QUERY PLAN
                    explain_sql = f"EXPLAIN QUERY PLAN {query_sql}"
                    result = conn.execute(text(explain_sql.replace(':source', "'test'").replace(':search', "'test'").replace(':date_from', "'2026-01-01'").replace(':date_to', "'2026-01-31'")))
                    plan = result.fetchall()
                    
                    results[query_name] = {
                        "database": "sqlite",
                        "query_plan": [dict(row) for row in plan] if plan else []
                    }
            except Exception as e:
                results[query_name] = {
                    "error": str(e)
                }
    
    # حفظ النتائج
    output_file = os.path.join(os.path.dirname(__file__), '..', 'docs', 'perf', 'query_analysis.json')
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "database_url": settings.DATABASE_URL.split('@')[-1] if '@' in settings.DATABASE_URL else "local",
            "queries": results
        }, f, indent=2, ensure_ascii=False)
    
    print(f"✅ تم حفظ تحليل الأداء في: {output_file}")
    return results

if __name__ == "__main__":
    analyze_queries()
