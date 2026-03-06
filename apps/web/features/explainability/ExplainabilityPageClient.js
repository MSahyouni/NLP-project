'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { BasirPanel, BasirToolbar } from '../../components/ui/BasirPrimitives';

function getApiBase() {
  if (typeof window !== 'undefined') {
    const fromWindow = window.__BASIR_API_BASE_URL;
    if (fromWindow) {
      return fromWindow;
    }
  }
  return process.env.NEXT_PUBLIC_API_BASE_URL || '';
}

function formatExplanation(explanation) {
  if (!explanation) {
    return 'No explanation payload';
  }
  if (typeof explanation === 'string') {
    return explanation;
  }
  try {
    return JSON.stringify(explanation, null, 2);
  } catch {
    return String(explanation);
  }
}

export default function ExplainabilityPageClient() {
  const [hours, setHours] = useState(24);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [data, setData] = useState(null);

  const endpoint = useMemo(() => {
    const base = getApiBase();
    return `${base}/api/intel/explainability?hours=${hours}`;
  }, [hours]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    fetch(endpoint)
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return res.json();
      })
      .then((payload) => {
        if (active) {
          setData(payload);
        }
      })
      .catch((err) => {
        if (!active) {
          return;
        }
        setError(err instanceof Error ? err.message : 'Unknown error');
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [endpoint]);

  return (
    <main className="explain-root basir-modern-page">
      <section className="explain-shell basir-modern-shell">
        <header className="hero basir-modern-hero">
          <div>
            <div className="eyebrow basir-modern-eyebrow">Basir Explainability</div>
            <h1>لوحة الشرح</h1>
            <p>تجميع الإشارات، حالة حداثة البيانات، ومخرجات التفسير ضمن نفس تجربة الصفحات الحديثة.</p>
          </div>
        </header>

        <BasirToolbar className="toolbar">
          <label htmlFor="window-hours">نافذة التحليل (ساعات)</label>
          <input
            id="window-hours"
            type="number"
            min={1}
            max={168}
            value={hours}
            onChange={(e) => setHours(Math.max(1, Math.min(168, Number(e.target.value) || 24)))}
          />
          {loading ? <span className="status loading">جاري التحميل...</span> : <span className="status">مباشر</span>}
          {error ? <span className="error-inline">خطأ: {error}</span> : null}
        </BasirToolbar>

        {data ? (
          <section className="cards-grid">
            <BasirPanel as="section" className="panel">
              <h2>ملخص الإشارات</h2>
              <p className="subline">إجمالي الإشارات: {data.signal_overview?.total_signals ?? 0}</p>
              <pre>{JSON.stringify(data.signal_overview?.by_severity || {}, null, 2)}</pre>
            </BasirPanel>

            <BasirPanel as="section" className="panel">
              <h2>حداثة البيانات</h2>
              <pre>{JSON.stringify(data.data_freshness?.summary || {}, null, 2)}</pre>
              <div className="source-grid">
                {(data.data_freshness?.sources || []).slice(0, 8).map((src) => (
                  <article className="source-card card" key={`${src.source_name}-${src.source_type}`}>
                    <strong>{src.source_name}</strong>
                    <div>الحالة: {src.status}</div>
                    <div>العمر: {src.age_hours ?? 'غير متاح'} ساعة</div>
                  </article>
                ))}
              </div>
            </BasirPanel>

            <BasirPanel as="section" className="panel panel-wide">
              <h2>تفسير التنبيهات</h2>
              {(data.alert_explanations || []).length === 0 ? <p className="subline">لا توجد تفسيرات تنبيهات ضمن هذه النافذة.</p> : null}
              {(data.alert_explanations || []).slice(0, 5).map((item) => (
                <article className="entry card" key={item.alert_id}>
                  <strong>{item.message}</strong>
                  <div className="subline">الشدّة: {item.severity}</div>
                  <pre>{formatExplanation(item.explanation)}</pre>
                </article>
              ))}
            </BasirPanel>

            <BasirPanel as="section" className="panel panel-wide">
              <h2>تفسير الأحداث</h2>
              {(data.event_explanations || []).length === 0 ? <p className="subline">لا توجد تفسيرات أحداث ضمن هذه النافذة.</p> : null}
              {(data.event_explanations || []).slice(0, 6).map((item) => (
                <article className="entry card" key={item.event_id}>
                  <strong>{item.title}</strong>
                  <div className="subline">الحالة: {item.status}</div>
                  <div className="subline">ملخص AI: {item.ai_summary || 'غير متاح'}</div>
                  <div className="subline">التقييم: {item.assessment_text || 'غير متاح'}</div>
                  <div className="subline">حكم المحلل: {item.analyst_judgment_text || 'غير متاح'}</div>
                </article>
              ))}
            </BasirPanel>
          </section>
        ) : null}
      </section>

      <style jsx>{`
        .explain-root {
          --bg-0: var(--basir-syr-cream);
          --bg-1: var(--basir-syr-sand);
          --panel: rgba(255, 251, 245, 0.9);
          --line: rgba(var(--basir-syr-charcoal-rgb), 0.2);
          --text: var(--basir-syr-charcoal);
          --muted: var(--basir-syr-umber);
          min-height: 100vh;
          padding: 20px;
          position: relative;
          overflow: hidden;
          background:
            radial-gradient(1200px 500px at 10% -20%, rgba(var(--basir-syr-forest-rgb), 0.18), transparent 65%),
            radial-gradient(900px 420px at 100% 0%, rgba(var(--basir-syr-wheat-rgb), 0.18), transparent 60%),
            linear-gradient(145deg, var(--bg-0), var(--bg-1));
          color: var(--text);
          font-family: "Qamra", "Cairo", "Noto Kufi Arabic", sans-serif;
        }

        .explain-shell {
          max-width: 1240px;
          margin: 0 auto;
          background: var(--panel);
          border: 1px solid var(--line);
          border-radius: 20px;
          padding: 20px;
          box-shadow: 0 22px 45px rgba(var(--basir-syr-charcoal-rgb), 0.18);
          backdrop-filter: blur(10px);
        }

        .hero {
          margin-bottom: 12px;
        }

        .eyebrow {
          display: inline-block;
          background: rgba(var(--basir-syr-forest-rgb), 0.12);
          border: 1px solid rgba(31, 90, 69, 0.35);
          border-radius: 999px;
          padding: 4px 10px;
          font-size: 10.5px;
          letter-spacing: 0.08em;
          text-transform: uppercase;
          color: #184a3a;
          margin-bottom: 8px;
        }

        .hero h1 {
          margin: 0;
          font-size: clamp(1.85rem, 1.2vw + 1.1rem, 2.35rem);
          font-family: "Qamra", "Cairo", sans-serif;
          letter-spacing: 0.01em;
        }

        .hero p {
          margin: 6px 0 0;
          color: var(--muted);
          font-size: 0.98rem;
          line-height: 1.6;
        }

        .toolbar {
          margin-bottom: 12px;
          gap: 10px;
        }

        .toolbar input {
          width: 95px;
          padding: 0.55rem 0.85rem;
          border-radius: 10px;
          border: 1px solid rgba(61, 52, 43, 0.26);
          background: rgba(255, 255, 255, 0.8);
          font-size: 0.92rem;
        }

        .status {
          margin-left: auto;
          background: var(--basir-status-ok-bg);
          color: var(--basir-status-ok-fg);
          border: 1px solid var(--basir-status-ok-border);
          border-radius: 999px;
          padding: 4px 10px;
          font-size: 11px;
          font-weight: 800;
        }

        .status.loading {
          background: var(--basir-status-loading-bg);
          border-color: var(--basir-status-loading-border);
          color: var(--basir-status-loading-fg);
        }

        .error-inline {
          color: var(--basir-status-error-fg);
          font-size: 12px;
          font-weight: 700;
        }

        .cards-grid {
          display: grid;
          grid-template-columns: repeat(12, minmax(0, 1fr));
          gap: 12px;
        }

        .panel {
          grid-column: span 6;
          min-height: 220px;
        }

        .panel-wide {
          grid-column: span 12;
        }

        .panel h2 {
          margin: 0 0 10px;
          font-size: 1.02rem;
        }

        .subline {
          font-size: 12px;
          color: var(--basir-syr-umber);
          margin: 0 0 6px;
        }

        .source-grid {
          margin-top: 10px;
          display: grid;
          grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
          gap: 8px;
        }

        .source-card {
          border: 1px solid rgba(61, 52, 43, 0.22);
          border-radius: 10px;
          background: rgba(255, 255, 255, 0.78);
          padding: 8px;
          font-size: 12px;
          color: var(--basir-syr-umber);
        }

        .entry {
          border: 1px solid rgba(61, 52, 43, 0.22);
          border-radius: 10px;
          background: rgba(255, 255, 255, 0.8);
          padding: 10px;
          margin-bottom: 8px;
        }

        pre {
          margin: 8px 0 0;
          background: #181a1f;
          color: #eef1f5;
          border-radius: 8px;
          padding: 10px;
          overflow: auto;
          font-size: 12px;
          line-height: 1.4;
          font-family: 'Cascadia Code', Consolas, monospace;
        }

        @media (max-width: 1024px) {
          .panel {
            grid-column: span 12;
          }
        }

        @media (max-width: 700px) {
          .explain-root {
            padding: 10px;
          }

          .explain-shell {
            padding: 12px;
          }

          .status {
            margin-left: 0;
          }
        }
      `}</style>
    </main>
  );
}






