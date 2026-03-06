"use client";
import React, { useMemo, useState } from "react";
import { BasirButton, BasirPanel, BasirToolbar } from "../../components/ui/BasirPrimitives";
const REPORT_TEMPLATES = [
  {
    id: "morning",
    label: "\u0642\u0627\u0644\u0628 \u0635\u0628\u0627\u062D\u064A",
    content: "\u0645\u0644\u062E\u0635 \u0627\u0644\u0648\u0636\u0639 \u0627\u0644\u0639\u0627\u0645 \u062E\u0644\u0627\u0644 24 \u0633\u0627\u0639\u0629.\n\u0623\u0628\u0631\u0632 \u0627\u0644\u062F\u0648\u0644: ...\n\u0623\u0639\u0644\u0649 \u0627\u0644\u0645\u062E\u0627\u0637\u0631: ...\n\u0627\u0644\u062E\u0637\u0648\u0627\u062A \u0627\u0644\u0645\u0642\u062A\u0631\u062D\u0629: ..."
  },
  {
    id: "daily",
    label: "\u0642\u0627\u0644\u0628 \u064A\u0648\u0645\u064A",
    content: "\u0645\u0644\u062E\u0635 \u062A\u0646\u0641\u064A\u0630\u064A.\n---\n\u0623\u0628\u0631\u0632 \u0627\u0644\u0623\u062D\u062F\u0627\u062B \u0648\u0627\u0644\u0627\u062A\u062C\u0627\u0647\u0627\u062A.\n---\n\u0627\u0644\u062A\u0648\u0635\u064A\u0627\u062A \u0627\u0644\u062A\u0634\u063A\u064A\u0644\u064A\u0629 \u0644\u0644\u0640 24 \u0633\u0627\u0639\u0629 \u0627\u0644\u0642\u0627\u062F\u0645\u0629."
  },
  {
    id: "weekly",
    label: "\u0642\u0627\u0644\u0628 \u0623\u0633\u0628\u0648\u0639\u064A",
    content: "\u0645\u0644\u062E\u0635 \u0627\u0644\u0623\u0633\u0628\u0648\u0639.\n---\n\u0627\u0644\u062F\u0648\u0644 \u0627\u0644\u0623\u0643\u062B\u0631 \u062A\u0642\u0644\u0628\u064B\u0627.\n---\n\u062A\u062D\u0648\u0644\u0627\u062A \u0627\u0644\u0633\u0631\u062F\u064A\u0627\u062A.\n---\n\u0645\u0635\u0641\u0648\u0641\u0629 \u0627\u0644\u0645\u062E\u0627\u0637\u0631 \u0644\u0644\u0623\u0633\u0628\u0648\u0639 \u0627\u0644\u0642\u0627\u062F\u0645."
  }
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
function parseDocuments(raw) {
  const chunks = raw.split("\n---\n").map((part) => part.trim()).filter(Boolean);
  return chunks.map((chunk, idx) => ({
    title: `\u0645\u0633\u062A\u0646\u062F ${idx + 1}`,
    content: chunk
  }));
}
function toMarkdown(reportType, language, result) {
  const now = (/* @__PURE__ */ new Date()).toLocaleString();
  const header = [
    "# \u062A\u0642\u0631\u064A\u0631 \u0627\u0633\u062A\u062E\u0628\u0627\u0631\u0627\u062A\u064A",
    "",
    `- \u062A\u0627\u0631\u064A\u062E \u0627\u0644\u062A\u0648\u0644\u064A\u062F: ${now}`,
    `- \u0646\u0648\u0639 \u0627\u0644\u062A\u0642\u0631\u064A\u0631: ${reportType}`,
    `- \u0627\u0644\u0644\u063A\u0629: ${language}`,
    "",
    "## \u0627\u0644\u0645\u062E\u0631\u062C\u0627\u062A",
    ""
  ].join("\n");
  if (typeof result === "string") {
    return `${header}${result}
`;
  }
  let body = "";
  try {
    body = JSON.stringify(result, null, 2);
  } catch {
    body = String(result);
  }
  return `${header}\`\`\`json
${body}
\`\`\`
`;
}
function toJsonText(reportType, language, result) {
  const payload = {
    generated_at: (/* @__PURE__ */ new Date()).toISOString(),
    report_type: reportType,
    language,
    result
  };
  return JSON.stringify(payload, null, 2);
}
function ReportStudioPage() {
  const [reportType, setReportType] = useState("summary");
  const [language, setLanguage] = useState("ar");
  const [rawDocs, setRawDocs] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [selectedTemplate, setSelectedTemplate] = useState("");
  const apiBase = useMemo(() => getApiBase(), []);
  function exportMarkdown() {
    if (!result) {
      return;
    }
    const md = toMarkdown(reportType, language, result);
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `intel-report-${Date.now()}.md`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }
  function exportJson() {
    if (!result) {
      return;
    }
    const text = toJsonText(reportType, language, result);
    const blob = new Blob([text], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `intel-report-${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }
  function applyTemplate(templateId) {
    setSelectedTemplate(templateId);
    const t = REPORT_TEMPLATES.find((item) => item.id === templateId);
    if (!t) {
      return;
    }
    setRawDocs(t.content);
  }
  function printAsPdf() {
    if (!result) {
      return;
    }
    window.print();
  }
  async function generateReport() {
    const docs = parseDocuments(rawDocs);
    if (!docs.length) {
      setError("\u0627\u0644\u0631\u062C\u0627\u0621 \u0625\u062F\u062E\u0627\u0644 \u0645\u062D\u062A\u0648\u0649 \u0645\u0633\u062A\u0646\u062F \u0648\u0627\u062D\u062F \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644.");
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await fetch(`${apiBase}/ai/generate-report`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          documents: docs,
          report_type: reportType,
          language
        })
      });
      const payload = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
      if (!res.ok) {
        throw new Error(payload?.detail || `HTTP ${res.status}`);
      }
      setResult(payload);
    } catch (e) {
      setError(e instanceof Error ? e.message : "\u0641\u0634\u0644 \u062A\u0648\u0644\u064A\u062F \u0627\u0644\u062A\u0642\u0631\u064A\u0631");
    } finally {
      setLoading(false);
    }
  }
  return /* @__PURE__ */ React.createElement("main", { className: "studio-root basir-modern-page" }, /* @__PURE__ */ React.createElement("section", { className: "studio-shell basir-modern-shell" }, /* @__PURE__ */ React.createElement("header", { className: "hero basir-modern-hero" }, /* @__PURE__ */ React.createElement("div", null, /* @__PURE__ */ React.createElement("div", { className: "eyebrow basir-modern-eyebrow" }, "\u062A\u062D\u0644\u064A\u0644 \u0641\u0631\u062F\u064A \u0645\u062F\u0639\u0648\u0645 \u0628\u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0627\u0635\u0637\u0646\u0627\u0639\u064A"), /* @__PURE__ */ React.createElement("h1", null, "\u0627\u0633\u062A\u0648\u062F\u064A\u0648 \u0627\u0644\u062A\u0642\u0627\u0631\u064A\u0631"), /* @__PURE__ */ React.createElement("p", null, "\u0623\u0646\u0634\u0626 \u062A\u0642\u0631\u064A\u0631\u064B\u0627 \u0627\u0633\u062A\u062E\u0628\u0627\u0631\u0627\u062A\u064A\u064B\u0627 \u0645\u0646 \u0639\u062F\u0629 \u0645\u0633\u062A\u0646\u062F\u0627\u062A \u0628\u0627\u0633\u062A\u062E\u062F\u0627\u0645 Ollama."))), /* @__PURE__ */ React.createElement(BasirToolbar, { className: "controls" }, /* @__PURE__ */ React.createElement("label", { htmlFor: "rtype" }, "\u0646\u0648\u0639 \u0627\u0644\u062A\u0642\u0631\u064A\u0631"), /* @__PURE__ */ React.createElement("select", { id: "rtype", value: reportType, onChange: (e) => setReportType(e.target.value) }, /* @__PURE__ */ React.createElement("option", { value: "summary" }, "\u0645\u0644\u062E\u0635 \u062A\u0646\u0641\u064A\u0630\u064A"), /* @__PURE__ */ React.createElement("option", { value: "analysis" }, "\u062A\u062D\u0644\u064A\u0644 \u062A\u0641\u0635\u064A\u0644\u064A"), /* @__PURE__ */ React.createElement("option", { value: "trends" }, "\u0627\u062A\u062C\u0627\u0647\u0627\u062A")), /* @__PURE__ */ React.createElement("label", { htmlFor: "lang" }, "\u0627\u0644\u0644\u063A\u0629"), /* @__PURE__ */ React.createElement("select", { id: "lang", value: language, onChange: (e) => setLanguage(e.target.value) }, /* @__PURE__ */ React.createElement("option", { value: "ar" }, "\u0627\u0644\u0639\u0631\u0628\u064A\u0629"), /* @__PURE__ */ React.createElement("option", { value: "en" }, "\u0627\u0644\u0625\u0646\u062C\u0644\u064A\u0632\u064A\u0629")), /* @__PURE__ */ React.createElement("label", { htmlFor: "template" }, "\u0642\u0627\u0644\u0628 \u062C\u0627\u0647\u0632"), /* @__PURE__ */ React.createElement("select", { id: "template", value: selectedTemplate, onChange: (e) => applyTemplate(e.target.value) }, /* @__PURE__ */ React.createElement("option", { value: "" }, "\u0628\u062F\u0648\u0646 \u0642\u0627\u0644\u0628"), REPORT_TEMPLATES.map((t) => /* @__PURE__ */ React.createElement("option", { key: t.id, value: t.id }, t.label))), /* @__PURE__ */ React.createElement(BasirButton, { type: "button", variant: "primary", onClick: generateReport, disabled: loading }, loading ? "\u062C\u0627\u0631\u064A \u0627\u0644\u062A\u0648\u0644\u064A\u062F..." : "\u062A\u0648\u0644\u064A\u062F \u0627\u0644\u062A\u0642\u0631\u064A\u0631"), /* @__PURE__ */ React.createElement(BasirButton, { type: "button", className: "btn-ghost", onClick: exportMarkdown, disabled: !result || loading }, "\u062A\u0635\u062F\u064A\u0631 Markdown"), /* @__PURE__ */ React.createElement(BasirButton, { type: "button", className: "btn-ghost", onClick: exportJson, disabled: !result || loading }, "\u062A\u0635\u062F\u064A\u0631 JSON"), /* @__PURE__ */ React.createElement(BasirButton, { type: "button", className: "btn-ghost", onClick: printAsPdf, disabled: !result || loading }, "\u0637\u0628\u0627\u0639\u0629 PDF")), /* @__PURE__ */ React.createElement(BasirPanel, { as: "section", className: "editor" }, /* @__PURE__ */ React.createElement("label", { htmlFor: "docs" }, "\u0627\u0644\u0645\u0633\u062A\u0646\u062F\u0627\u062A"), /* @__PURE__ */ React.createElement("p", null, "\u0627\u0641\u0635\u0644 \u0643\u0644 \u0645\u0633\u062A\u0646\u062F \u0639\u0646 \u0627\u0644\u0622\u062E\u0631 \u0628\u0627\u0644\u0633\u0637\u0631 `---`"), /* @__PURE__ */ React.createElement(
    "textarea",
    {
      id: "docs",
      value: rawDocs,
      onChange: (e) => setRawDocs(e.target.value),
      placeholder: "\u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u0645\u0633\u062A\u0646\u062F \u0627\u0644\u0623\u0648\u0644\\n---\\n\u0645\u062D\u062A\u0648\u0649 \u0627\u0644\u0645\u0633\u062A\u0646\u062F \u0627\u0644\u062B\u0627\u0646\u064A",
      rows: 14
    }
  )), error ? /* @__PURE__ */ React.createElement("p", { className: "error" }, "\u062E\u0637\u0623: ", error) : null, /* @__PURE__ */ React.createElement(BasirPanel, { as: "section", className: "result" }, /* @__PURE__ */ React.createElement("h2", null, "\u0645\u062E\u0631\u062C\u0627\u062A \u0627\u0644\u062A\u0642\u0631\u064A\u0631"), !result && !loading ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0644\u0627 \u062A\u0648\u062C\u062F \u0645\u062E\u0631\u062C\u0627\u062A \u0628\u0639\u062F.") : null, result ? /* @__PURE__ */ React.createElement("pre", null, JSON.stringify(result, null, 2)) : null)), /* @__PURE__ */ React.createElement("style", null, `
        .studio-root {
          --radius: 16px;
          --radius-sm: 10px;
          --transition-fast: 0.15s ease;
          --bg-0: var(--basir-syr-cream);
          --bg-1: var(--basir-syr-sand);
          --panel: rgba(255, 251, 245, 0.9);
          --line: rgba(var(--basir-syr-charcoal-rgb), 0.2);
          min-height: 100vh;
          padding: 20px;
          background:
            radial-gradient(1200px 500px at 10% -20%, rgba(var(--basir-syr-forest-rgb), 0.18), transparent 65%),
            radial-gradient(900px 420px at 100% 0%, rgba(var(--basir-syr-wheat-rgb), 0.18), transparent 60%),
            linear-gradient(145deg, var(--bg-0), var(--bg-1));
          color: var(--basir-syr-charcoal);
          font-family: "Qamra", "Cairo", "Noto Kufi Arabic", sans-serif;
        }

        .studio-shell {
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
          color: var(--basir-syr-umber);
          font-size: 0.98rem;
          line-height: 1.6;
        }

        .controls {
          display: flex;
          align-items: center;
          gap: 8px;
          flex-wrap: wrap;
          border: 1px solid rgba(61, 52, 43, 0.2);
          border-radius: var(--radius-sm);
          background: rgba(var(--basir-syr-forest-rgb), 0.08);
          padding: 9px;
          margin-bottom: 10px;
        }

        .controls label {
          font-size: 12px;
          color: #665343;
          font-weight: 700;
        }

        .controls select {
          border: 1px solid rgba(61, 52, 43, 0.26);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.8);
          color: #4f3f33;
          font-weight: 600;
          padding: 0.6rem 1rem;
          font-size: 0.95rem;
        }

        .controls button {
          margin-left: auto;
          border: 1px solid rgba(31, 90, 69, 0.4);
          border-radius: var(--radius-sm);
          background: rgba(var(--basir-syr-forest-rgb), 0.12);
          color: #184a3a;
          font-size: 0.95rem;
          font-weight: 600;
          padding: 0.6rem 1.25rem;
          cursor: pointer;
          transition: all var(--transition-fast);
        }

        .controls button:hover:not(:disabled) {
          background: rgba(31, 90, 69, 0.2);
          transform: translateY(-1px);
        }

        .controls button:disabled {
          opacity: 0.7;
          cursor: not-allowed;
        }

        .controls .btn-ghost {
          margin-left: 0;
          border-color: rgba(61, 52, 43, 0.25);
          background: rgba(255, 255, 255, 0.78);
          color: #5d4e3f;
        }

        .editor {
          border: 1px solid rgba(61, 52, 43, 0.22);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.94);
          padding: 10px;
          margin-bottom: 12px;
          box-shadow: 0 10px 24px rgba(var(--basir-syr-charcoal-rgb), 0.08);
        }

        .editor label {
          display: block;
          margin-bottom: 4px;
          font-size: 12px;
          font-weight: 700;
          color: #665343;
        }

        .editor p {
          margin: 0 0 8px;
          font-size: 12px;
          color: #73614f;
        }

        .editor textarea {
          width: 100%;
          border: 1px solid rgba(61, 52, 43, 0.26);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.8);
          color: #4f3f33;
          padding: 0.6rem 1rem;
          font-family: inherit;
          font-size: 0.95rem;
          resize: vertical;
        }

        .result {
          border: 1px solid rgba(61, 52, 43, 0.22);
          border-radius: var(--radius-sm);
          background: rgba(255, 255, 255, 0.94);
          padding: 10px;
          box-shadow: 0 10px 24px rgba(var(--basir-syr-charcoal-rgb), 0.08);
        }

        .result h2 {
          margin: 0 0 8px;
          font-size: 1rem;
        }

        .result pre {
          margin: 0;
          max-height: 460px;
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
          margin: 0;
          color: #73614f;
          font-size: 13px;
        }

        .error {
          margin: 0 0 10px;
          color: var(--basir-status-error-fg);
          font-size: 13px;
          font-weight: 700;
        }

        @media (max-width: 760px) {
          .studio-root {
            padding: 14px;
          }

          .studio-shell {
            padding: 12px;
          }

          .hero {
            flex-direction: column;
          }

          .controls button {
            margin-left: 0;
            width: 100%;
          }
        }

        @media print {
          .studio-root {
            padding: 0;
            background: #fff;
          }

          .controls,
          .editor,
          .error,
          .muted {
            display: none !important;
          }

          .studio-shell {
            box-shadow: none;
            border: 0;
            padding: 0;
            max-width: 100%;
          }

          .result {
            border: 0;
            padding: 0;
          }

          .result pre {
            max-height: none;
            white-space: pre-wrap;
            overflow: visible;
            background: #fff;
            color: #000;
            padding: 0;
            border-radius: 0;
            font-size: 11px;
          }
        }
      `));
}
export {
  ReportStudioPage as default
};





