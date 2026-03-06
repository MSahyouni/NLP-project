"use client";
import React, { useEffect, useMemo, useState } from "react";
import { LegacyUiFrame } from "../../components/layout/LegacyUiFrame";
function getApiBase() {
  if (typeof window !== "undefined") {
    const fromWindow = window.__BASIR_API_BASE_URL;
    if (fromWindow) {
      return fromWindow;
    }
  }
  return process.env.NEXT_PUBLIC_API_BASE_URL || "";
}
function Home() {
  const [payload, setPayload] = useState(null);
  const [error, setError] = useState(null);
  const endpoint = useMemo(() => `${getApiBase()}/api/intel/explainability?hours=24`, []);
  useEffect(() => {
    let active = true;
    fetch(endpoint).then(async (res) => {
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      return res.json();
    }).then((data) => {
      if (active) {
        setPayload(data);
      }
    }).catch((e) => {
      if (active) {
        setError(e instanceof Error ? e.message : "Failed to load");
      }
    });
    return () => {
      active = false;
    };
  }, [endpoint]);
  const severity = payload?.signal_overview.by_severity || {};
  const freshness = payload?.data_freshness.summary || {};
  return /* @__PURE__ */ React.createElement("main", { className: "home-root basir-modern-page" }, /* @__PURE__ */ React.createElement("section", { className: "home-shell basir-modern-shell" }, /* @__PURE__ */ React.createElement("header", { className: "hero basir-modern-hero" }, /* @__PURE__ */ React.createElement("div", null, /* @__PURE__ */ React.createElement("div", { className: "eyebrow basir-modern-eyebrow" }, "Basir Intelligence OS"), /* @__PURE__ */ React.createElement("h1", null, "\u0627\u0644\u0631\u0626\u064A\u0633\u064A\u0629"), /* @__PURE__ */ React.createElement("p", null, "\u0639\u0631\u0636 \u062A\u0641\u0627\u0639\u0644\u064A \u0645\u0648\u062D\u062F \u0645\u0639 \u0644\u0642\u0637\u0629 \u0627\u0633\u062A\u062E\u0628\u0627\u0631\u0627\u062A\u064A\u0629 \u0633\u0631\u064A\u0639\u0629 \u0645\u0646 \u0627\u0644\u0646\u0638\u0627\u0645."))), /* @__PURE__ */ React.createElement("section", { className: "snapshot-panel card" }, /* @__PURE__ */ React.createElement("div", { className: "snapshot-title" }, "\u0644\u0642\u0637\u0629 \u0627\u0633\u062A\u062E\u0628\u0627\u0631\u0627\u062A\u064A\u0629 (24 \u0633\u0627\u0639\u0629)"), error ? /* @__PURE__ */ React.createElement("div", { className: "snapshot-note error" }, "\u063A\u064A\u0631 \u0645\u062A\u0627\u062D: ", error) : null, !payload && !error ? /* @__PURE__ */ React.createElement("div", { className: "snapshot-note" }, "\u062C\u0627\u0631\u064A \u062A\u062D\u0645\u064A\u0644 \u0627\u0644\u0645\u0644\u062E\u0635...") : null, payload ? /* @__PURE__ */ React.createElement(React.Fragment, null, /* @__PURE__ */ React.createElement("div", { className: "metric-line" }, "\u0625\u062C\u0645\u0627\u0644\u064A \u0627\u0644\u0625\u0634\u0627\u0631\u0627\u062A: ", /* @__PURE__ */ React.createElement("strong", null, payload.signal_overview.total_signals)), /* @__PURE__ */ React.createElement("div", { className: "chip-wrap" }, /* @__PURE__ */ React.createElement("span", { className: "chip" }, "\u062D\u0631\u062C: ", severity.CRITICAL || 0), /* @__PURE__ */ React.createElement("span", { className: "chip" }, "\u0639\u0627\u0644: ", severity.HIGH || 0), /* @__PURE__ */ React.createElement("span", { className: "chip" }, "\u0645\u062A\u0623\u062E\u0631: ", freshness.stale || 0), /* @__PURE__ */ React.createElement("span", { className: "chip" }, "\u0645\u0635\u0627\u062F\u0631 \u062D\u0631\u062C\u0629: ", freshness.critical || 0)), /* @__PURE__ */ React.createElement("div", { className: "updated" }, "\u062A\u062D\u062F\u064A\u062B: ", new Date(payload.generated_at).toLocaleString())) : null), /* @__PURE__ */ React.createElement("section", { className: "legacy-wrap card" }, /* @__PURE__ */ React.createElement(LegacyUiFrame, { height: "calc(100vh - 260px)" }))), /* @__PURE__ */ React.createElement("style", null, `
        .home-root {
          --bg-0: var(--basir-syr-cream);
          --bg-1: var(--basir-syr-sand);
          --panel: rgba(255, 251, 245, 0.9);
          --line: rgba(var(--basir-syr-charcoal-rgb), 0.2);
          --text: var(--basir-syr-charcoal);
          --muted: var(--basir-syr-umber);
          --accent: var(--basir-syr-forest);
          --accent-2: var(--basir-syr-wheat);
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

        .home-root::before,
        .home-root::after {
          content: "";
          position: absolute;
          pointer-events: none;
          z-index: 0;
          border-radius: 50%;
        }

        .home-root::before {
          width: 340px;
          height: 340px;
          background: rgba(var(--basir-syr-forest-rgb), 0.14);
          top: -120px;
          left: -90px;
        }

        .home-root::after {
          width: 300px;
          height: 300px;
          background: rgba(var(--basir-syr-wheat-rgb), 0.12);
          bottom: -120px;
          right: -90px;
        }

        .home-shell {
          position: relative;
          z-index: 1;
          max-width: 1240px;
          margin: 0 auto;
          background: var(--panel);
          border: 1px solid var(--line);
          border-radius: 20px;
          padding: 20px;
          backdrop-filter: blur(10px);
          box-shadow: 0 22px 45px rgba(var(--basir-syr-charcoal-rgb), 0.18);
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

        .snapshot-panel {
          border: 1px solid rgba(var(--basir-syr-charcoal-rgb), 0.22);
          border-radius: 12px;
          background: linear-gradient(165deg, rgba(255, 255, 255, 0.94), rgba(247, 242, 232, 0.94));
          padding: 12px;
          margin-bottom: 12px;
          box-shadow: 0 10px 24px rgba(var(--basir-syr-charcoal-rgb), 0.12);
        }

        .snapshot-title {
          font-size: 14px;
          font-weight: 700;
          margin-bottom: 6px;
          color: #3d332b;
        }

        .snapshot-note {
          font-size: 12px;
          color: #73614f;
        }

        .snapshot-note.error {
          color: var(--basir-status-error-fg);
        }

        .metric-line {
          font-size: 12px;
          color: #5d4e3f;
          margin-bottom: 8px;
        }

        .chip-wrap {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          margin-bottom: 8px;
        }

        .chip {
          font-size: 12px;
          background: rgba(255, 255, 255, 0.78);
          padding: 4px 6px;
          border-radius: 6px;
          border: 1px solid rgba(31, 90, 69, 0.26);
          color: #4f3f33;
        }

        .updated {
          font-size: 11px;
          color: #73614f;
        }

        .legacy-wrap {
          border: 1px solid rgba(var(--basir-syr-charcoal-rgb), 0.22);
          border-radius: 12px;
          overflow: hidden;
          background: rgba(255, 255, 255, 0.96);
          box-shadow: 0 10px 24px rgba(var(--basir-syr-charcoal-rgb), 0.12);
        }

        @media (max-width: 700px) {
          .home-root {
            padding: 10px;
          }

          .home-shell {
            padding: 12px;
          }
        }
      `));
}
export {
  Home as default
};





