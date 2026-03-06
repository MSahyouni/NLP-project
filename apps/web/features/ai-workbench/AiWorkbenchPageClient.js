"use client";
import React, { useEffect, useMemo, useState } from "react";
import { BasirButton, BasirPanel, BasirToolbar } from "../../components/ui/BasirPrimitives";
const HISTORY_KEY = "basir-ai-workbench-history";
const ACTIONS = [
  { id: "summarize", label: "\u062A\u0644\u062E\u064A\u0635", hint: "\u0645\u0644\u062E\u0635 \u062A\u0646\u0641\u064A\u0630\u064A \u0633\u0631\u064A\u0639" },
  { id: "analyze", label: "\u062A\u062D\u0644\u064A\u0644", hint: "\u062A\u062D\u0644\u064A\u0644 \u0627\u0633\u062A\u062E\u0628\u0627\u0631\u0627\u062A\u064A \u0645\u0646\u0638\u0645" },
  { id: "extract-entities", label: "\u0627\u0633\u062A\u062E\u0631\u0627\u062C \u0627\u0644\u0643\u064A\u0627\u0646\u0627\u062A", hint: "\u0623\u0634\u062E\u0627\u0635\u060C \u0623\u0645\u0627\u0643\u0646\u060C \u0645\u0646\u0638\u0645\u0627\u062A" },
  { id: "sentiment", label: "\u062A\u062D\u0644\u064A\u0644 \u0627\u0644\u0645\u0634\u0627\u0639\u0631", hint: "\u0646\u0628\u0631\u0629 \u0648\u0627\u062A\u062C\u0627\u0647 \u0627\u0644\u0646\u0635" },
  { id: "full-analysis", label: "\u062A\u062D\u0644\u064A\u0644 \u0634\u0627\u0645\u0644", hint: "\u062D\u0632\u0645\u0629 \u0646\u062A\u0627\u0626\u062C \u0643\u0627\u0645\u0644\u0629" }
];
const PROMPT_SNIPPETS = [
  "\u0645\u0627 \u0627\u0644\u0630\u064A \u062A\u063A\u064A\u0631 \u062E\u0644\u0627\u0644 \u0622\u062E\u0631 24 \u0633\u0627\u0639\u0629 \u0648\u0644\u0645\u0627\u0630\u0627 \u064A\u0647\u0645\u061F",
  "\u0627\u0630\u0643\u0631 \u0623\u0628\u0631\u0632 \u0646\u0642\u0627\u0637 \u0639\u062F\u0645 \u0627\u0644\u064A\u0642\u064A\u0646 \u0648\u0645\u0627 \u0627\u0644\u0623\u062F\u0644\u0629 \u0627\u0644\u0646\u0627\u0642\u0635\u0629.",
  "\u0627\u0642\u062A\u0631\u062D 3 \u062E\u0637\u0648\u0627\u062A \u062A\u062D\u0644\u064A\u0644\u064A\u0629 \u062A\u0627\u0644\u064A\u0629 \u0645\u0639 \u0633\u0628\u0628 \u0643\u0644 \u062E\u0637\u0648\u0629.",
  "\u062D\u062F\u062F \u0645\u0624\u0634\u0631\u0627\u062A \u0627\u0644\u062A\u0635\u0639\u064A\u062F \u0627\u0644\u062C\u064A\u0648\u0633\u064A\u0627\u0633\u064A \u0623\u0648 \u0627\u0644\u062A\u0634\u063A\u064A\u0644\u064A."
];
function getApiBase() {
  if (typeof window !== "undefined") {
    const fromWindow = window.__BASIR_API_BASE_URL;
    if (fromWindow) {
      return fromWindow;
    }
  }
  return process.env.NEXT_PUBLIC_API_BASE_URL || "";
}
function AiWorkbenchPage() {
  const [action, setAction] = useState("summarize");
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [summaryType, setSummaryType] = useState("medium");
  const [language, setLanguage] = useState("ar");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const apiBase = useMemo(() => getApiBase(), []);
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(HISTORY_KEY);
      if (!raw) {
        return;
      }
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        setHistory(parsed.slice(0, 12));
      }
    } catch {
    }
  }, []);
  useEffect(() => {
    try {
      window.localStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(0, 12)));
    } catch {
    }
  }, [history]);
  function actionLabel(id) {
    const found = ACTIONS.find((a) => a.id === id);
    return found?.label || id;
  }
  function addToHistory(payload) {
    const item = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      ts: (/* @__PURE__ */ new Date()).toISOString(),
      action,
      title: title.trim(),
      text: text.trim(),
      language,
      summaryType,
      result: payload
    };
    setHistory((prev) => [item, ...prev].slice(0, 12));
  }
  function loadHistoryItem(item) {
    setAction(item.action);
    setTitle(item.title);
    setText(item.text);
    setLanguage(item.language);
    setSummaryType(item.summaryType);
    setResult(item.result);
    setError(null);
  }
  async function runAction() {
    const trimmed = text.trim();
    if (!trimmed) {
      setError("\u0627\u0644\u0631\u062C\u0627\u0621 \u0625\u062F\u062E\u0627\u0644 \u0646\u0635 \u0644\u0644\u062A\u062D\u0644\u064A\u0644.");
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const endpoint = `${apiBase}/ai/${action}`;
      const body = { text: trimmed, language };
      if (title.trim()) {
        body.title = title.trim();
      }
      if (action === "summarize") {
        body.summary_type = summaryType;
        body.max_length = 180;
      }
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      const payload = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
      if (!res.ok) {
        throw new Error(payload?.detail || `HTTP ${res.status}`);
      }
      setResult(payload);
      addToHistory(payload);
    } catch (e) {
      setError(e instanceof Error ? e.message : "\u0641\u0634\u0644 \u062A\u0646\u0641\u064A\u0630 \u0627\u0644\u0623\u0645\u0631 \u0627\u0644\u0630\u0643\u064A");
    } finally {
      setLoading(false);
    }
  }
  function appendSnippet(snippet) {
    setText((prev) => prev ? `${prev}

${snippet}` : snippet);
  }
  return /* @__PURE__ */ React.createElement("main", { className: "workbench-root basir-modern-page" }, /* @__PURE__ */ React.createElement("section", { className: "workbench-shell basir-modern-shell" }, /* @__PURE__ */ React.createElement("header", { className: "hero basir-modern-hero" }, /* @__PURE__ */ React.createElement("div", null, /* @__PURE__ */ React.createElement("div", { className: "eyebrow basir-modern-eyebrow" }, "\u0645\u0633\u0627\u0639\u062F \u0627\u0644\u0645\u062D\u0644\u0644 \u0627\u0644\u0641\u0631\u062F\u064A"), /* @__PURE__ */ React.createElement("h1", null, "\u0648\u0631\u0634\u0629 \u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0627\u0635\u0637\u0646\u0627\u0639\u064A"), /* @__PURE__ */ React.createElement("p", null, "\u0645\u0631\u0643\u0632 \u0623\u0648\u0627\u0645\u0631 \u0645\u0628\u0627\u0634\u0631 \u0644\u0645\u0647\u0627\u0645 \u0627\u0644\u062A\u062D\u0644\u064A\u0644 \u0627\u0644\u0645\u062F\u0639\u0648\u0645\u0629 \u0639\u0628\u0631 Ollama."))), /* @__PURE__ */ React.createElement("section", { className: "action-grid" }, ACTIONS.map((entry) => /* @__PURE__ */ React.createElement(
    "button",
    {
      key: entry.id,
      type: "button",
      className: `action-card card ${action === entry.id ? "active" : ""}`,
      onClick: () => setAction(entry.id)
    },
    /* @__PURE__ */ React.createElement("strong", null, entry.label),
    /* @__PURE__ */ React.createElement("span", null, entry.hint)
  ))), /* @__PURE__ */ React.createElement(BasirToolbar, { className: "toolbar" }, /* @__PURE__ */ React.createElement("label", { htmlFor: "lang" }, "\u0627\u0644\u0644\u063A\u0629"), /* @__PURE__ */ React.createElement("select", { id: "lang", value: language, onChange: (e) => setLanguage(e.target.value) }, /* @__PURE__ */ React.createElement("option", { value: "ar" }, "\u0627\u0644\u0639\u0631\u0628\u064A\u0629"), /* @__PURE__ */ React.createElement("option", { value: "en" }, "\u0627\u0644\u0625\u0646\u062C\u0644\u064A\u0632\u064A\u0629")), action === "summarize" ? /* @__PURE__ */ React.createElement(React.Fragment, null, /* @__PURE__ */ React.createElement("label", { htmlFor: "stype" }, "\u0646\u0648\u0639 \u0627\u0644\u062A\u0644\u062E\u064A\u0635"), /* @__PURE__ */ React.createElement("select", { id: "stype", value: summaryType, onChange: (e) => setSummaryType(e.target.value) }, /* @__PURE__ */ React.createElement("option", { value: "short" }, "\u0642\u0635\u064A\u0631"), /* @__PURE__ */ React.createElement("option", { value: "medium" }, "\u0645\u062A\u0648\u0633\u0637"), /* @__PURE__ */ React.createElement("option", { value: "long" }, "\u0645\u0641\u0635\u0644"))) : null, /* @__PURE__ */ React.createElement(BasirButton, { type: "button", variant: "primary", className: "run", onClick: runAction, disabled: loading }, loading ? "\u062C\u0627\u0631\u064A \u0627\u0644\u062A\u0646\u0641\u064A\u0630..." : "\u062A\u0634\u063A\u064A\u0644 \u0627\u0644\u0623\u0645\u0631 \u0627\u0644\u0630\u0643\u064A")), /* @__PURE__ */ React.createElement(BasirPanel, { as: "section", className: "input-panel" }, /* @__PURE__ */ React.createElement("label", { htmlFor: "title" }, "\u0639\u0646\u0648\u0627\u0646 \u0627\u062E\u062A\u064A\u0627\u0631\u064A"), /* @__PURE__ */ React.createElement(
    "input",
    {
      id: "title",
      value: title,
      onChange: (e) => setTitle(e.target.value),
      placeholder: "\u0639\u0646\u0648\u0627\u0646 \u0627\u0644\u062D\u062F\u062B \u0623\u0648 \u0627\u0644\u0633\u064A\u0627\u0642"
    }
  ), /* @__PURE__ */ React.createElement("label", { htmlFor: "text" }, "\u0627\u0644\u0646\u0635"), /* @__PURE__ */ React.createElement(
    "textarea",
    {
      id: "text",
      value: text,
      onChange: (e) => setText(e.target.value),
      placeholder: "\u0623\u0644\u0635\u0642 \u0627\u0644\u062A\u0642\u0631\u064A\u0631 \u0623\u0648 \u0627\u0644\u0645\u0644\u0627\u062D\u0638\u0627\u062A \u0623\u0648 \u0627\u0644\u0646\u0635 \u0627\u0644\u062E\u0627\u0645 \u0644\u0644\u062A\u062D\u0644\u064A\u0644...",
      rows: 12
    }
  ), /* @__PURE__ */ React.createElement("div", { className: "snippet-wrap" }, PROMPT_SNIPPETS.map((snippet) => /* @__PURE__ */ React.createElement(BasirButton, { key: snippet, type: "button", className: "snippet", onClick: () => appendSnippet(snippet) }, snippet)))), error ? /* @__PURE__ */ React.createElement("p", { className: "error" }, "\u062E\u0637\u0623: ", error) : null, /* @__PURE__ */ React.createElement(BasirPanel, { as: "section", className: "result-panel" }, /* @__PURE__ */ React.createElement("h2", null, "\u0627\u0644\u0646\u062A\u064A\u062C\u0629"), !result && !loading ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0634\u063A\u0651\u0644 \u0623\u0645\u0631\u064B\u0627 \u0630\u0643\u064A\u064B\u0627 \u0644\u0639\u0631\u0636 \u0627\u0644\u0645\u062E\u0631\u062C\u0627\u062A.") : null, result ? /* @__PURE__ */ React.createElement("pre", null, JSON.stringify(result, null, 2)) : null), /* @__PURE__ */ React.createElement(BasirPanel, { as: "section", className: "history-panel" }, /* @__PURE__ */ React.createElement("div", { className: "history-head" }, /* @__PURE__ */ React.createElement("h2", null, "\u0633\u062C\u0644 \u0627\u0644\u062C\u0644\u0633\u0627\u062A"), /* @__PURE__ */ React.createElement(BasirButton, { type: "button", className: "clear-history", onClick: () => setHistory([]), disabled: !history.length }, "\u0645\u0633\u062D \u0627\u0644\u0633\u062C\u0644")), !history.length ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0644\u0627 \u062A\u0648\u062C\u062F \u062C\u0644\u0633\u0627\u062A \u0645\u062D\u0641\u0648\u0638\u0629 \u0628\u0639\u062F.") : null, history.map((item) => /* @__PURE__ */ React.createElement(BasirButton, { key: item.id, type: "button", className: "history-item", onClick: () => loadHistoryItem(item) }, /* @__PURE__ */ React.createElement("strong", null, actionLabel(item.action)), /* @__PURE__ */ React.createElement("span", null, item.title || item.text.slice(0, 68) || "\u0628\u062F\u0648\u0646 \u0639\u0646\u0648\u0627\u0646"), /* @__PURE__ */ React.createElement("em", null, new Date(item.ts).toLocaleString()))))), /* @__PURE__ */ React.createElement("style", null, `
        .workbench-root {
          --bg-a: var(--basir-syr-cream);
          --bg-b: var(--basir-syr-sand);
          --panel: rgba(255, 251, 245, 0.9);
          --line: rgba(var(--basir-syr-charcoal-rgb), 0.2);
          --text: var(--basir-syr-charcoal);
          --muted: var(--basir-syr-umber);
          --accent: var(--basir-syr-forest);
          --radius: 20px;
          --radius-sm: 12px;
          --transition-fast: 0.18s ease;
          min-height: 100vh;
          padding: 20px;
          background:
            radial-gradient(1200px 500px at 10% -20%, rgba(var(--basir-syr-forest-rgb), 0.18), transparent 65%),
            radial-gradient(900px 420px at 100% 0%, rgba(var(--basir-syr-wheat-rgb), 0.18), transparent 60%),
            linear-gradient(145deg, var(--bg-a), var(--bg-b));
          color: var(--text);
          font-family: "Qamra", "Cairo", "Noto Kufi Arabic", sans-serif;
        }

        .workbench-shell {
          max-width: 1240px;
          margin: 0 auto;
          background: var(--panel);
          border: 1px solid var(--line);
          border-radius: var(--radius);
          padding: 20px;
          box-shadow: 0 22px 45px rgba(var(--basir-syr-charcoal-rgb), 0.18);
          backdrop-filter: blur(10px);
        }

        .hero {
          display: flex;
          justify-content: space-between;
          align-items: flex-start;
          gap: 12px;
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

        h1 {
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

        .action-grid {
          display: grid;
          grid-template-columns: repeat(5, minmax(0, 1fr));
          gap: 8px;
          margin-bottom: 12px;
        }

        .action-card {
          text-align: left;
          border: 1px solid rgba(61, 52, 43, 0.22);
          background: linear-gradient(165deg, rgba(255, 255, 255, 0.94), rgba(247, 242, 232, 0.94));
          border-radius: var(--radius-sm);
          padding: 9px;
          cursor: pointer;
          display: flex;
          flex-direction: column;
          gap: 2px;
          transition: all var(--transition-fast);
          box-shadow: 0 8px 20px rgba(var(--basir-syr-charcoal-rgb), 0.1);
        }

        .action-card:hover {
          border-color: rgba(31, 90, 69, 0.45);
          transform: translateY(-1px);
        }

        .action-card strong {
          font-size: 13px;
          color: #3d332b;
        }

        .action-card span {
          font-size: 11px;
          color: #73614f;
        }

        .action-card.active {
          border-color: rgba(31, 90, 69, 0.5);
          background: linear-gradient(165deg, rgba(var(--basir-syr-forest-rgb), 0.14), rgba(var(--basir-syr-wheat-rgb), 0.08));
        }

        .toolbar {
          display: flex;
          align-items: center;
          gap: 8px;
          flex-wrap: wrap;
          margin-bottom: 10px;
          border: 1px solid rgba(61, 52, 43, 0.2);
          border-radius: var(--radius-sm);
          background: rgba(var(--basir-syr-forest-rgb), 0.08);
          padding: 8px;
        }

        .toolbar label {
          font-size: 12px;
          font-weight: 700;
          color: #665343;
        }

        .toolbar select {
          border: 1px solid rgba(61, 52, 43, 0.26);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.8);
          padding: 0.6rem 1rem;
          color: #4f3f33;
          font-weight: 600;
          font-size: 0.95rem;
        }

        .run {
          margin-left: auto;
          border: 1px solid rgba(31, 90, 69, 0.4);
          border-radius: var(--radius-sm);
          background: rgba(var(--basir-syr-forest-rgb), 0.12);
          color: #184a3a;
          font-weight: 600;
          font-size: 0.95rem;
          padding: 0.6rem 1.25rem;
          cursor: pointer;
          transition: all var(--transition-fast);
        }

        .run:hover:not(:disabled) {
          background: rgba(31, 90, 69, 0.2);
          transform: translateY(-1px);
        }

        .run:disabled {
          opacity: 0.7;
          cursor: not-allowed;
        }

        .input-panel {
          border: 1px solid rgba(61, 52, 43, 0.22);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.94);
          padding: 10px;
          display: grid;
          gap: 7px;
          margin-bottom: 12px;
          box-shadow: 0 10px 24px rgba(var(--basir-syr-charcoal-rgb), 0.08);
        }

        .input-panel label {
          font-size: 12px;
          font-weight: 700;
          color: #665343;
        }

        .input-panel input,
        .input-panel textarea {
          border: 1px solid rgba(61, 52, 43, 0.26);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.8);
          color: #2f4f5d;
          padding: 0.6rem 1rem;
          font-family: inherit;
          font-size: 0.95rem;
        }

        .snippet-wrap {
          display: flex;
          gap: 7px;
          flex-wrap: wrap;
        }

        .snippet {
          border: 1px dashed rgba(61, 52, 43, 0.35);
          border-radius: 999px;
          background: rgba(255, 255, 255, 0.76);
          color: #5d4e3f;
          font-size: 11px;
          font-weight: 700;
          padding: 5px 9px;
          cursor: pointer;
        }

        .result-panel {
          border: 1px solid rgba(61, 52, 43, 0.22);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.94);
          padding: 12px;
          margin-bottom: 12px;
          box-shadow: 0 10px 24px rgba(var(--basir-syr-charcoal-rgb), 0.08);
        }

        .result-panel h2 {
          margin: 0 0 8px;
          font-size: 1rem;
        }

        .result-panel pre {
          margin: 0;
          max-height: 480px;
          overflow: auto;
          background: #181a1f;
          color: #eef1f5;
          border-radius: 10px;
          padding: 10px;
          font-family: "Cascadia Code", Consolas, monospace;
          font-size: 12px;
          line-height: 1.4;
        }

        .muted {
          color: #6e6151;
          font-size: 13px;
          margin: 0;
        }

        .error {
          margin: 0 0 10px;
          color: var(--basir-status-error-fg);
          font-size: 13px;
          font-weight: 700;
        }

        .history-panel {
          border: 1px solid rgba(61, 52, 43, 0.22);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.94);
          padding: 12px;
          display: grid;
          gap: 8px;
          box-shadow: 0 10px 24px rgba(var(--basir-syr-charcoal-rgb), 0.08);
        }

        .history-head {
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 10px;
        }

        .history-head h2 {
          margin: 0;
          font-size: 1rem;
        }

        .clear-history {
          border: 1px solid rgba(61, 52, 43, 0.25);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.78);
          color: #5d4e3f;
          font-size: 12px;
          font-weight: 700;
          padding: 6px 9px;
          cursor: pointer;
        }

        .clear-history:disabled {
          opacity: 0.6;
          cursor: not-allowed;
        }

        .history-item {
          text-align: left;
          border: 1px solid rgba(61, 52, 43, 0.22);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.78);
          padding: 8px;
          cursor: pointer;
          display: grid;
          gap: 2px;
          transition: all var(--transition-fast);
        }

        .history-item:hover {
          border-color: rgba(31, 90, 69, 0.45);
          transform: translateY(-1px);
        }

        .history-item strong {
          font-size: 12px;
          color: #3d332b;
        }

        .history-item span {
          font-size: 12px;
          color: var(--basir-syr-umber);
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }

        .history-item em {
          font-style: normal;
          font-size: 11px;
          color: #7a6652;
        }

        @media (max-width: 980px) {
          .action-grid {
            grid-template-columns: repeat(2, minmax(0, 1fr));
          }
        }

        @media (max-width: 640px) {
          .workbench-root {
            padding: 14px;
          }

          .workbench-shell {
            padding: 12px;
          }

          .hero {
            flex-direction: column;
          }

          .action-grid {
            grid-template-columns: 1fr;
          }

          .run {
            margin-left: 0;
            width: 100%;
          }
        }
      `));
}
export {
  AiWorkbenchPage as default
};





