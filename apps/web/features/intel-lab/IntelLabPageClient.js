"use client";
import React, { Suspense, useEffect, useMemo, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { CiiChoroplethMap } from "../../components/intel/CiiChoroplethMap";
import { BasirButton, BasirPanel, BasirToolbar } from "../../components/ui/BasirPrimitives";
function getApiBase() {
  if (typeof window !== "undefined") {
    const fromWindow = window.__BASIR_API_BASE_URL;
    if (fromWindow) {
      return fromWindow;
    }
  }
  return process.env.NEXT_PUBLIC_API_BASE_URL || "";
}
function IntelLabContent() {
  const [hours, setHours] = useState(24);
  const [selectedVariant, setSelectedVariant] = useState("full");
  const [selectedCountry, setSelectedCountry] = useState(null);
  const [countryQuery, setCountryQuery] = useState("");
  const [debouncedCountryQuery, setDebouncedCountryQuery] = useState("");
  const [mapLevelFilter, setMapLevelFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [cii, setCii] = useState(null);
  const [corr, setCorr] = useState(null);
  const [base, setBase] = useState(null);
  const [maps, setMaps] = useState(null);
  const [variants, setVariants] = useState(null);
  const [freshness, setFreshness] = useState(null);
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const apiBase = useMemo(() => getApiBase(), []);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    Promise.all([
      fetch(`${apiBase}/api/intel/cii/country-scores?hours=${hours}`, { signal: controller.signal }).then((r) => r.json()),
      fetch(`${apiBase}/api/intel/correlation/analyze?hours=${hours}&min_signal_types=3`, { signal: controller.signal }).then((r) => r.json()),
      fetch(`${apiBase}/api/intel/anomaly/baseline?lookback_days=90&window_hours=${hours}`, { signal: controller.signal }).then((r) => r.json()),
      fetch(`${apiBase}/api/intel/maps/catalog`, { signal: controller.signal }).then((r) => r.json()),
      fetch(`${apiBase}/api/intel/variants/catalog`, { signal: controller.signal }).then((r) => r.json()),
      fetch(`${apiBase}/api/intel/data-freshness?hours=${hours}`, { signal: controller.signal }).then((r) => r.json())
    ]).then((payload) => {
      setCii(payload[0]);
      setCorr(payload[1]);
      setBase(payload[2]);
      setMaps(payload[3]);
      setVariants(payload[4]);
      setFreshness(payload[5]);
    }).catch((e) => {
      if (e?.name === "AbortError") {
        return;
      }
      setError(e instanceof Error ? e.message : "\u062A\u0639\u0630\u0631 \u062A\u062D\u0645\u064A\u0644 \u0645\u062E\u062A\u0628\u0631 \u0627\u0644\u0627\u0633\u062A\u062E\u0628\u0627\u0631\u0627\u062A");
    }).finally(() => {
      setLoading(false);
    });
    return () => {
      controller.abort();
    };
  }, [apiBase, hours]);
  const avgCii = useMemo(() => {
    const rows = (cii?.countries || []).slice(0, 10);
    if (!rows.length) {
      return 0;
    }
    const total = rows.reduce((acc, row) => acc + row.score, 0);
    return Math.round(total / rows.length * 10) / 10;
  }, [cii]);
  const highCorrelations = useMemo(
    () => (corr?.correlations || []).filter((row) => row.score >= 60).length,
    [corr]
  );
  const highAnomalies = useMemo(
    () => (base?.anomalies || []).filter((row) => row.severity === "high").length,
    [base]
  );
  const criticalCountries = useMemo(
    () => (cii?.countries || []).filter((row) => row.level === "critical").length,
    [cii]
  );
  const activeVariant = useMemo(
    () => (variants?.variants || []).find((v) => v.id === selectedVariant) || null,
    [variants, selectedVariant]
  );
  const hasNoIntelData = useMemo(() => {
    if (loading || error) {
      return false;
    }
    return (cii?.countries || []).length === 0 && (corr?.correlations || []).length === 0 && (base?.anomalies || []).length === 0;
  }, [loading, error, cii, corr, base]);
  const visiblePanels = useMemo(() => new Set(activeVariant?.default_panels || []), [activeVariant]);
  useEffect(() => {
    if (!variants?.variants?.length) {
      return;
    }
    const hasSelection = variants.variants.some((v) => v.id === selectedVariant);
    if (!hasSelection) {
      setSelectedVariant(variants.variants[0].id);
    }
  }, [variants, selectedVariant]);
  useEffect(() => {
    const hoursParam = searchParams.get("hours");
    if (!hoursParam) {
      return;
    }
    const parsed = Number(hoursParam);
    if (!Number.isFinite(parsed)) {
      return;
    }
    const bounded = Math.max(1, Math.min(168, Math.round(parsed)));
    if (bounded !== hours) {
      setHours(bounded);
    }
  }, [searchParams, hours]);
  useEffect(() => {
    const levelParam = (searchParams.get("level") || "").toLowerCase();
    if (!levelParam) {
      return;
    }
    const allowed = ["all", "critical", "high", "elevated", "normal"];
    if (!allowed.includes(levelParam)) {
      return;
    }
    if (levelParam !== mapLevelFilter) {
      setMapLevelFilter(levelParam);
    }
  }, [searchParams, mapLevelFilter]);
  useEffect(() => {
    const variantParam = searchParams.get("variant");
    if (!variantParam || !variants?.variants?.length) {
      return;
    }
    const hasVariant = variants.variants.some((v) => v.id === variantParam);
    if (hasVariant && variantParam !== selectedVariant) {
      setSelectedVariant(variantParam);
    }
  }, [searchParams, variants, selectedVariant]);
  useEffect(() => {
    const countryParam = searchParams.get("country");
    if (!countryParam) {
      return;
    }
    if (countryParam !== selectedCountry) {
      setSelectedCountry(countryParam);
    }
  }, [searchParams, selectedCountry]);
  useEffect(() => {
    const next = new URLSearchParams(searchParams.toString());
    next.set("hours", String(hours));
    if (mapLevelFilter === "all") {
      next.delete("level");
    } else {
      next.set("level", mapLevelFilter);
    }
    if (selectedVariant) {
      next.set("variant", selectedVariant);
    } else {
      next.delete("variant");
    }
    if (selectedCountry) {
      next.set("country", selectedCountry);
    } else {
      next.delete("country");
    }
    const currentQuery = searchParams.toString();
    const nextQuery = next.toString();
    if (currentQuery === nextQuery) {
      return;
    }
    router.replace(nextQuery ? `${pathname}?${nextQuery}` : pathname, { scroll: false });
  }, [hours, mapLevelFilter, selectedVariant, selectedCountry, pathname, router, searchParams]);
  const filteredMapCountries = useMemo(() => {
    const rows = cii?.countries || [];
    if (mapLevelFilter === "all") {
      return rows;
    }
    return rows.filter((row) => row.level.toLowerCase() === mapLevelFilter);
  }, [cii, mapLevelFilter]);
  useEffect(() => {
    if (!selectedCountry) {
      return;
    }
    const exists = (cii?.countries || []).some((row) => row.country === selectedCountry);
    if (!exists) {
      setSelectedCountry(null);
    }
  }, [cii, selectedCountry]);
  useEffect(() => {
    if (selectedCountry) {
      setCountryQuery(selectedCountry);
    }
  }, [selectedCountry]);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedCountryQuery(countryQuery);
    }, 180);
    return () => {
      window.clearTimeout(timer);
    };
  }, [countryQuery]);
  const countrySearchOptions = useMemo(() => {
    const sorted = [...cii?.countries || []].sort((a, b) => a.country.localeCompare(b.country));
    const q = debouncedCountryQuery.trim().toLowerCase();
    if (!q) {
      return sorted;
    }
    return sorted.filter((row) => row.country.toLowerCase().includes(q)).slice(0, 30);
  }, [cii, debouncedCountryQuery]);
  function findCountryByQuery(query) {
    const trimmed = query.trim();
    if (!trimmed) {
      return null;
    }
    const exact = (cii?.countries || []).find((row) => row.country.toLowerCase() === trimmed.toLowerCase());
    if (exact) {
      return exact;
    }
    return (cii?.countries || []).find((row) => row.country.toLowerCase().includes(trimmed.toLowerCase())) || null;
  }
  function applyCountrySearch() {
    const match = findCountryByQuery(countryQuery);
    if (!match) {
      return;
    }
    setSelectedCountry(match.country);
    setMapLevelFilter(match.level.toLowerCase());
  }
  const selectedCountrySummary = useMemo(() => {
    if (!selectedCountry) {
      return null;
    }
    const ciiRow = (cii?.countries || []).find((c) => c.country === selectedCountry) || null;
    const corrRow = (corr?.correlations || []).find((c) => c.country === selectedCountry) || null;
    const anomalyRow = (base?.anomalies || []).find((a) => a.country === selectedCountry) || null;
    return {
      cii: ciiRow,
      corr: corrRow,
      anomaly: anomalyRow
    };
  }, [selectedCountry, cii, corr, base]);
  function levelClass(level) {
    const l = (level || "").toLowerCase();
    if (l === "critical") {
      return "lvl-critical";
    }
    if (l === "high") {
      return "lvl-high";
    }
    if (l === "elevated") {
      return "lvl-elevated";
    }
    return "lvl-normal";
  }
  function levelLabel(level) {
    const l = (level || "").toLowerCase();
    if (l === "critical") {
      return "\u062D\u0631\u062C";
    }
    if (l === "high") {
      return "\u0639\u0627\u0644";
    }
    if (l === "elevated") {
      return "\u0645\u062A\u0648\u0633\u0637";
    }
    if (l === "normal") {
      return "\u0637\u0628\u064A\u0639\u064A";
    }
    return level || "\u063A\u064A\u0631 \u0645\u0639\u0631\u0648\u0641";
  }
  function directionLabel(direction) {
    const d = (direction || "").toLowerCase();
    if (d === "up" || d === "increase" || d === "rising") {
      return "\u0627\u0631\u062A\u0641\u0627\u0639";
    }
    if (d === "down" || d === "decrease" || d === "falling") {
      return "\u0627\u0646\u062E\u0641\u0627\u0636";
    }
    if (d === "stable" || d === "flat") {
      return "\u0645\u0633\u062A\u0642\u0631";
    }
    return direction || "\u063A\u064A\u0631 \u0645\u0639\u0631\u0648\u0641";
  }
  function variantLabel(id, label) {
    const key = (id || "").toLowerCase();
    if (key === "full") {
      return "\u0628\u0635\u064A\u0631 \u0627\u0644\u0634\u0627\u0645\u0644";
    }
    if (key === "tech") {
      return "\u0628\u0635\u064A\u0631 \u0627\u0644\u062A\u0642\u0646\u064A";
    }
    if (key === "finance") {
      return "\u0628\u0635\u064A\u0631 \u0627\u0644\u0645\u0627\u0644\u064A";
    }
    if (key === "happy") {
      return "\u0628\u0635\u064A\u0631 \u0627\u0644\u0625\u064A\u062C\u0627\u0628\u064A";
    }
    return label || id;
  }
  function variantFocusLabel(id, focus) {
    const key = (id || "").toLowerCase();
    if (key === "full") {
      return "\u062C\u064A\u0648\u0633\u064A\u0627\u0633\u064A + \u0635\u0631\u0627\u0639 + \u0628\u0646\u064A\u0629 \u062A\u062D\u062A\u064A\u0629";
    }
    if (key === "tech") {
      return "\u0623\u0645\u0646 \u0633\u064A\u0628\u0631\u0627\u0646\u064A + \u0634\u0631\u0643\u0627\u062A \u0646\u0627\u0634\u0626\u0629 + \u0645\u062E\u0627\u0637\u0631 \u0627\u0644\u0645\u0646\u0635\u0627\u062A";
    }
    if (key === "finance") {
      return "\u0627\u0642\u062A\u0635\u0627\u062F \u0643\u0644\u064A + \u0623\u0633\u0648\u0627\u0642 + \u0633\u0644\u0627\u0633\u0644 \u0627\u0644\u0625\u0645\u062F\u0627\u062F";
    }
    if (key === "happy") {
      return "\u0625\u0634\u0627\u0631\u0627\u062A \u0627\u0644\u062A\u0637\u0648\u0631 \u0627\u0644\u0625\u064A\u062C\u0627\u0628\u064A";
    }
    return focus || "\u063A\u064A\u0631 \u0645\u062A\u0627\u062D";
  }
  function panelLabel(panel) {
    const key = (panel || "").toLowerCase();
    if (key === "signals") {
      return "\u0627\u0644\u0625\u0634\u0627\u0631\u0627\u062A";
    }
    if (key === "freshness") {
      return "\u062D\u062F\u0627\u062B\u0629 \u0627\u0644\u0628\u064A\u0627\u0646\u0627\u062A";
    }
    if (key === "explainability") {
      return "\u0627\u0644\u0634\u0631\u062D";
    }
    if (key === "briefs") {
      return "\u0627\u0644\u0645\u0644\u062E\u0635\u0627\u062A";
    }
    if (key === "cii") {
      return "\u0645\u0624\u0634\u0631 CII";
    }
    if (key === "correlation") {
      return "\u0627\u0644\u062A\u0631\u0627\u0628\u0637";
    }
    if (key === "cyber_ioc") {
      return "\u0645\u0624\u0634\u0631\u0627\u062A \u0627\u0644\u0627\u062E\u062A\u0631\u0627\u0642";
    }
    if (key === "keyword_spikes") {
      return "\u0642\u0641\u0632\u0627\u062A \u0627\u0644\u0643\u0644\u0645\u0627\u062A";
    }
    if (key === "market_risk") {
      return "\u0645\u062E\u0627\u0637\u0631 \u0627\u0644\u0633\u0648\u0642";
    }
    if (key === "trade_routes") {
      return "\u0645\u0633\u0627\u0631\u0627\u062A \u0627\u0644\u062A\u062C\u0627\u0631\u0629";
    }
    if (key === "positive_news") {
      return "\u0627\u0644\u0623\u062E\u0628\u0627\u0631 \u0627\u0644\u0625\u064A\u062C\u0627\u0628\u064A\u0629";
    }
    if (key === "progress_indicators") {
      return "\u0645\u0624\u0634\u0631\u0627\u062A \u0627\u0644\u062A\u0642\u062F\u0645";
    }
    return panel || "\u063A\u064A\u0631 \u0645\u062A\u0627\u062D";
  }
  return /* @__PURE__ */ React.createElement("main", { className: "intel-lab-root basir-modern-page" }, /* @__PURE__ */ React.createElement("section", { className: "intel-lab-shell basir-modern-shell" }, /* @__PURE__ */ React.createElement("header", { className: "hero basir-modern-hero" }, /* @__PURE__ */ React.createElement("div", null, /* @__PURE__ */ React.createElement("div", { className: "eyebrow basir-modern-eyebrow" }, "Basir Intelligence OS"), /* @__PURE__ */ React.createElement("h1", null, "\u0645\u062E\u062A\u0628\u0631 \u0627\u0644\u0627\u0633\u062A\u062E\u0628\u0627\u0631\u0627\u062A"), /* @__PURE__ */ React.createElement("p", null, "\u062F\u0631\u062C\u0627\u062A CII\u060C \u062A\u0631\u0627\u0628\u0637 \u0627\u0644\u0625\u0634\u0627\u0631\u0627\u062A\u060C \u0648\u0631\u0635\u062F \u0627\u0644\u0634\u0630\u0648\u0630 \u0627\u0644\u0632\u0645\u0646\u064A \u0636\u0645\u0646 \u063A\u0631\u0641\u0629 \u0645\u062A\u0627\u0628\u0639\u0629 \u0648\u0627\u062D\u062F\u0629."))), /* @__PURE__ */ React.createElement(BasirToolbar, { className: "toolbar" }, /* @__PURE__ */ React.createElement("label", { htmlFor: "hours" }, "\u0646\u0627\u0641\u0630\u0629 \u0627\u0644\u062A\u062D\u0644\u064A\u0644 (\u0633\u0627\u0639\u0627\u062A)"), /* @__PURE__ */ React.createElement(
    "input",
    {
      id: "hours",
      type: "number",
      min: 1,
      max: 168,
      value: hours,
      onChange: (e) => setHours(Math.max(1, Math.min(168, Number(e.target.value) || 24)))
    }
  ), /* @__PURE__ */ React.createElement("label", { htmlFor: "variant", style: { marginLeft: 8 } }, "\u0627\u0644\u0648\u0636\u0639"), /* @__PURE__ */ React.createElement("select", { id: "variant", value: selectedVariant, onChange: (e) => setSelectedVariant(e.target.value) }, (variants?.variants || []).map((v) => /* @__PURE__ */ React.createElement("option", { key: v.id, value: v.id }, variantLabel(v.id, v.label)))), /* @__PURE__ */ React.createElement("span", { className: "chip" }, "\u0627\u0644\u062F\u0648\u0644: ", (cii?.countries || []).length), /* @__PURE__ */ React.createElement("span", { className: "chip" }, "\u0627\u0644\u062A\u0631\u0627\u0628\u0637\u0627\u062A: ", (corr?.correlations || []).length), /* @__PURE__ */ React.createElement("span", { className: "chip" }, "\u0627\u0644\u0634\u0630\u0648\u0630\u0627\u062A: ", (base?.anomalies || []).length), activeVariant ? /* @__PURE__ */ React.createElement("span", { className: "chip chip-soft" }, "\u0627\u0644\u062A\u0631\u0643\u064A\u0632: ", variantFocusLabel(activeVariant.id, activeVariant.focus)) : null, loading ? /* @__PURE__ */ React.createElement("span", { className: "status loading" }, "\u062C\u0627\u0631\u064A \u0627\u0644\u062A\u062D\u062F\u064A\u062B...") : /* @__PURE__ */ React.createElement("span", { className: "status" }, "\u0645\u0628\u0627\u0634\u0631")), error ? /* @__PURE__ */ React.createElement("p", { className: "error" }, "\u062E\u0637\u0623: ", error) : null, hasNoIntelData ? /* @__PURE__ */ React.createElement("section", { className: "no-data-banner card", role: "status", "aria-live": "polite" }, /* @__PURE__ */ React.createElement("strong", null, "\u0644\u0627 \u062A\u0648\u062C\u062F \u0625\u0634\u0627\u0631\u0627\u062A \u0627\u0633\u062A\u062E\u0628\u0627\u0631\u0627\u062A\u064A\u0629 \u0636\u0645\u0646 \u0647\u0630\u0647 \u0627\u0644\u0646\u0627\u0641\u0630\u0629 \u0627\u0644\u0632\u0645\u0646\u064A\u0629."), /* @__PURE__ */ React.createElement("p", null, "\u063A\u0627\u0644\u0628\u064B\u0627 \u0627\u0644\u0633\u0628\u0628 \u0623\u0646 \u062A\u062C\u0645\u064A\u0639 \u0627\u0644\u0623\u062D\u062F\u0627\u062B/\u0627\u0644\u0625\u0646\u0630\u0627\u0631\u0627\u062A \u0644\u0645 \u064A\u0639\u0645\u0644 \u0645\u0624\u062E\u0631\u064B\u0627 \u0623\u0648 \u0623\u0646 \u0627\u0644\u0645\u0635\u0627\u062F\u0631 \u0628\u0644\u0627 \u0628\u064A\u0627\u0646\u0627\u062A \u0643\u0627\u0641\u064A\u0629.", " ", /* @__PURE__ */ React.createElement("span", { className: "mono" }, "fresh=", freshness?.summary?.fresh ?? 0), " ", /* @__PURE__ */ React.createElement("span", { className: "mono" }, "stale=", freshness?.summary?.stale ?? 0), " ", /* @__PURE__ */ React.createElement("span", { className: "mono" }, "critical=", freshness?.summary?.critical ?? 0), " ", /* @__PURE__ */ React.createElement("span", { className: "mono" }, "no_data=", freshness?.summary?.no_data ?? 0)), /* @__PURE__ */ React.createElement("div", { className: "no-data-actions" }, /* @__PURE__ */ React.createElement(BasirButton, { type: "button", onClick: () => setHours(168) }, "\u062A\u0648\u0633\u064A\u0639 \u0627\u0644\u0646\u0627\u0641\u0630\u0629 \u0625\u0644\u0649 168 \u0633\u0627\u0639\u0629"))) : null, /* @__PURE__ */ React.createElement("section", { className: "kpis" }, /* @__PURE__ */ React.createElement("article", { className: "kpi-card card reveal-1" }, /* @__PURE__ */ React.createElement("div", { className: "kpi-label" }, "\u0645\u062A\u0648\u0633\u0637 CII (\u0623\u0639\u0644\u0649 10)"), /* @__PURE__ */ React.createElement("div", { className: "kpi-value" }, avgCii)), /* @__PURE__ */ React.createElement("article", { className: "kpi-card card reveal-2" }, /* @__PURE__ */ React.createElement("div", { className: "kpi-label" }, "\u0627\u0644\u062F\u0648\u0644 \u0627\u0644\u062D\u0631\u062C\u0629"), /* @__PURE__ */ React.createElement("div", { className: "kpi-value" }, criticalCountries)), /* @__PURE__ */ React.createElement("article", { className: "kpi-card card reveal-3" }, /* @__PURE__ */ React.createElement("div", { className: "kpi-label" }, "\u0627\u0644\u062A\u0631\u0627\u0628\u0637\u0627\u062A \u0627\u0644\u0639\u0627\u0644\u064A\u0629"), /* @__PURE__ */ React.createElement("div", { className: "kpi-value" }, highCorrelations)), /* @__PURE__ */ React.createElement("article", { className: "kpi-card card reveal-4" }, /* @__PURE__ */ React.createElement("div", { className: "kpi-label" }, "\u0627\u0644\u0634\u0630\u0648\u0630\u0627\u062A \u0627\u0644\u0639\u0627\u0644\u064A\u0629"), /* @__PURE__ */ React.createElement("div", { className: "kpi-value" }, highAnomalies))), /* @__PURE__ */ React.createElement("section", { className: "cards-grid" }, visiblePanels.has("cii") || selectedVariant === "full" ? /* @__PURE__ */ React.createElement(BasirPanel, { as: "article", className: "panel card panel-list reveal-1" }, /* @__PURE__ */ React.createElement("h2", null, "\u0623\u0639\u0644\u0649 \u0627\u0644\u062F\u0648\u0644 \u0641\u064A CII"), (cii?.countries || []).slice(0, 6).map((c) => /* @__PURE__ */ React.createElement("div", { key: c.country, className: "row-item" }, /* @__PURE__ */ React.createElement("span", null, c.country), /* @__PURE__ */ React.createElement("strong", null, c.score, " ", /* @__PURE__ */ React.createElement("span", { className: `lvl-pill ${levelClass(c.level)}` }, levelLabel(c.level))))), (cii?.countries || []).length === 0 ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0644\u0627 \u062A\u0648\u062C\u062F \u0646\u062A\u0627\u0626\u062C CII \u0636\u0645\u0646 \u0647\u0630\u0647 \u0627\u0644\u0646\u0627\u0641\u0630\u0629.") : null, /* @__PURE__ */ React.createElement("div", { className: "legend" }, (cii?.choropleth?.stops || []).map((stop) => /* @__PURE__ */ React.createElement("span", { key: `${stop.level}-${stop.min}`, className: "legend-item" }, /* @__PURE__ */ React.createElement("i", { style: { background: stop.color } }), levelLabel(stop.level))))) : null, visiblePanels.has("correlation") || selectedVariant === "full" ? /* @__PURE__ */ React.createElement(BasirPanel, { as: "article", className: "panel card panel-list reveal-2" }, /* @__PURE__ */ React.createElement("h2", null, "\u0628\u0624\u0631 \u0627\u0644\u062A\u0631\u0627\u0628\u0637"), (corr?.correlations || []).slice(0, 6).map((c) => /* @__PURE__ */ React.createElement("div", { key: c.country, className: "stack-item" }, /* @__PURE__ */ React.createElement("div", { className: "row-item" }, /* @__PURE__ */ React.createElement("span", null, c.country), /* @__PURE__ */ React.createElement("strong", null, c.score)), /* @__PURE__ */ React.createElement("div", { className: "subline" }, c.signal_types.slice(0, 4).join(", ")))), (corr?.correlations || []).length === 0 ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0644\u0627 \u062A\u0648\u062C\u062F \u0628\u0624\u0631 \u062A\u0631\u0627\u0628\u0637 \u0643\u0627\u0641\u064A\u0629 \u0628\u0639\u062F.") : null, /* @__PURE__ */ React.createElement("h3", null, "\u0642\u0641\u0632\u0627\u062A \u0627\u0644\u0643\u0644\u0645\u0627\u062A \u0627\u0644\u0645\u0641\u062A\u0627\u062D\u064A\u0629"), (corr?.keyword_spikes || []).slice(0, 5).map((k) => /* @__PURE__ */ React.createElement("div", { key: k.term, className: "row-item" }, /* @__PURE__ */ React.createElement("span", null, k.term), /* @__PURE__ */ React.createElement("strong", null, k.count))), (corr?.keyword_spikes || []).length === 0 ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0644\u0627 \u062A\u0648\u062C\u062F \u0642\u0641\u0632\u0627\u062A \u0643\u0644\u0645\u0627\u062A \u0636\u0645\u0646 \u0627\u0644\u0646\u0627\u0641\u0630\u0629 \u0627\u0644\u062D\u0627\u0644\u064A\u0629.") : null) : null, visiblePanels.has("signals") || selectedVariant === "full" ? /* @__PURE__ */ React.createElement(BasirPanel, { as: "article", className: "panel card panel-list reveal-3" }, /* @__PURE__ */ React.createElement("h2", null, "\u0627\u0644\u0634\u0630\u0648\u0630\u0627\u062A \u0627\u0644\u0632\u0645\u0646\u064A\u0629"), (base?.anomalies || []).slice(0, 6).map((a) => /* @__PURE__ */ React.createElement("div", { key: `${a.country}-${a.z_score}`, className: "row-item" }, /* @__PURE__ */ React.createElement("span", null, a.country), /* @__PURE__ */ React.createElement("strong", null, directionLabel(a.direction), " z=", a.z_score, " ", /* @__PURE__ */ React.createElement("span", { className: `lvl-pill ${levelClass(a.severity)}` }, levelLabel(a.severity))))), (base?.anomalies || []).length === 0 ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0644\u0627 \u062A\u0648\u062C\u062F \u0634\u0630\u0648\u0630\u0627\u062A \u0645\u062A\u062C\u0627\u0648\u0632\u0629 \u0644\u0644\u0639\u062A\u0628\u0627\u062A \u062D\u0627\u0644\u064A\u064B\u0627.") : null) : null, /* @__PURE__ */ React.createElement(BasirPanel, { as: "article", className: "panel card panel-wide reveal-3 geo-board" }, /* @__PURE__ */ React.createElement("h2", null, "\u062E\u0631\u064A\u0637\u0629 \u0627\u0644\u0645\u062E\u0627\u0637\u0631 \u0627\u0644\u062C\u063A\u0631\u0627\u0641\u064A\u0629 (\u062A\u062F\u0631\u062C \u0644\u0648\u0646\u064A)"), /* @__PURE__ */ React.createElement("div", { className: "country-search-row" }, /* @__PURE__ */ React.createElement(
    "input",
    {
      value: countryQuery,
      onChange: (e) => setCountryQuery(e.target.value),
      onKeyDown: (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          applyCountrySearch();
        }
      },
      list: "intel-country-options",
      placeholder: "\u0627\u0628\u062D\u062B \u0639\u0646 \u062F\u0648\u0644\u0629...",
      "aria-label": "\u0627\u0628\u062D\u062B \u0639\u0646 \u062F\u0648\u0644\u0629"
    }
  ), /* @__PURE__ */ React.createElement("datalist", { id: "intel-country-options" }, countrySearchOptions.map((row) => /* @__PURE__ */ React.createElement("option", { key: row.country, value: row.country }))), /* @__PURE__ */ React.createElement(BasirButton, { type: "button", onClick: applyCountrySearch, className: "search-btn" }, "\u062A\u0631\u0643\u064A\u0632"), /* @__PURE__ */ React.createElement(
    BasirButton,
    {
      type: "button",
      className: "btn-ghost",
      onClick: () => {
        setCountryQuery("");
        setSelectedCountry(null);
      }
    },
    "\u0645\u0633\u062D"
  )), /* @__PURE__ */ React.createElement("div", { className: "map-filter-row", role: "group", "aria-label": "Risk level filter" }, ["all", "critical", "high", "elevated", "normal"].map((level) => /* @__PURE__ */ React.createElement(
    BasirButton,
    {
      type: "button",
      key: level,
      className: `btn-filter ${mapLevelFilter === level ? "active" : ""}`,
      onClick: () => setMapLevelFilter(level)
    },
    level === "all" ? "\u0643\u0644 \u0627\u0644\u0645\u0633\u062A\u0648\u064A\u0627\u062A" : levelLabel(level)
  ))), /* @__PURE__ */ React.createElement(
    CiiChoroplethMap,
    {
      countries: filteredMapCountries.slice(0, 250),
      selectedCountry,
      onSelectCountry: setSelectedCountry,
      filterLevel: mapLevelFilter
    }
  ), /* @__PURE__ */ React.createElement("div", { className: "geo-note" }, "\u0627\u0636\u063A\u0637 \u0639\u0644\u0649 \u0627\u0644\u062F\u0648\u0644 \u0627\u0644\u0645\u0638\u0644\u0644\u0629 \u0644\u0645\u0632\u0627\u0645\u0646\u0629 \u062A\u0641\u0627\u0635\u064A\u0644 \u0627\u0644\u062A\u0631\u0643\u064A\u0632."), selectedCountrySummary ? /* @__PURE__ */ React.createElement("div", { className: "focus-box" }, /* @__PURE__ */ React.createElement("strong", null, selectedCountry), /* @__PURE__ */ React.createElement("div", { className: "subline" }, "CII: ", selectedCountrySummary.cii?.score ?? "\u063A\u064A\u0631 \u0645\u062A\u0627\u062D", " (", selectedCountrySummary.cii?.level ? levelLabel(selectedCountrySummary.cii.level) : "\u063A\u064A\u0631 \u0645\u062A\u0627\u062D", ")"), /* @__PURE__ */ React.createElement("div", { className: "subline" }, "\u0627\u0644\u062A\u0631\u0627\u0628\u0637: ", selectedCountrySummary.corr?.score ?? "\u063A\u064A\u0631 \u0645\u062A\u0627\u062D"), /* @__PURE__ */ React.createElement("div", { className: "subline" }, "\u0627\u0644\u0634\u0630\u0648\u0630: ", selectedCountrySummary.anomaly ? `${directionLabel(selectedCountrySummary.anomaly.direction)} z=${selectedCountrySummary.anomaly.z_score}` : "\u0644\u0627 \u064A\u0648\u062C\u062F")) : null), visiblePanels.has("cii") || selectedVariant === "full" ? /* @__PURE__ */ React.createElement(BasirPanel, { as: "article", className: "panel card panel-list reveal-4" }, /* @__PURE__ */ React.createElement("h2", null, "\u0645\u062D\u0631\u0643\u0627\u062A \u0648\u0637\u0628\u0642\u0627\u062A \u0627\u0644\u062E\u0631\u0627\u0626\u0637"), (maps?.engines || []).map((e) => /* @__PURE__ */ React.createElement("div", { key: e.id, className: "row-item" }, /* @__PURE__ */ React.createElement("span", null, e.label), /* @__PURE__ */ React.createElement("strong", { className: "mono" }, e.status))), (maps?.engines || []).length === 0 ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0644\u0627 \u062A\u0648\u062C\u062F \u0645\u062D\u0631\u0643\u0627\u062A \u062E\u0631\u064A\u0637\u0629 \u0645\u062A\u0627\u062D\u0629.") : null, /* @__PURE__ */ React.createElement("h3", null, "\u0641\u0647\u0631\u0633 \u0627\u0644\u0637\u0628\u0642\u0627\u062A"), /* @__PURE__ */ React.createElement("div", { className: "chips-wrap" }, (maps?.layers || []).slice(0, 10).map((l) => /* @__PURE__ */ React.createElement("span", { key: l.id, className: "chip chip-soft" }, l.label))), (maps?.layers || []).length === 0 ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0641\u0647\u0631\u0633 \u0627\u0644\u0637\u0628\u0642\u0627\u062A \u063A\u064A\u0631 \u0645\u062A\u0627\u062D \u062D\u0627\u0644\u064A\u064B\u0627.") : null) : null, /* @__PURE__ */ React.createElement(BasirPanel, { as: "article", className: "panel card panel-list reveal-4" }, /* @__PURE__ */ React.createElement("h2", null, "\u0623\u0646\u0645\u0627\u0637 \u0627\u0644\u0645\u0646\u062A\u062C"), (variants?.variants || []).map((v) => /* @__PURE__ */ React.createElement("div", { key: v.id, className: "stack-item" }, /* @__PURE__ */ React.createElement("strong", { className: "row-title" }, variantLabel(v.id, v.label)), /* @__PURE__ */ React.createElement("div", { className: "subline" }, variantFocusLabel(v.id, v.focus)), /* @__PURE__ */ React.createElement("div", { className: "subline" }, "\u0627\u0644\u0644\u0648\u062D\u0627\u062A: ", (v.default_panels || []).map((p) => panelLabel(p)).join("\u060C ") || "\u063A\u064A\u0631 \u0645\u062A\u0627\u062D"))), (variants?.variants || []).length === 0 ? /* @__PURE__ */ React.createElement("p", { className: "empty-msg" }, "\u0644\u0627 \u062A\u0648\u062C\u062F \u0623\u0646\u0645\u0627\u0637 \u0645\u0646\u062A\u062C \u0645\u0639\u0631\u0641\u0629.") : null))), /* @__PURE__ */ React.createElement("style", null, `
        .intel-lab-root {
          --bg-0: var(--basir-syr-cream);
          --bg-1: var(--basir-syr-sand);
          --panel: rgba(255, 251, 245, 0.9);
          --panel-2: rgba(var(--basir-syr-forest-rgb), 0.08);
          --line: rgba(var(--basir-syr-charcoal-rgb), 0.2);
          --text: var(--basir-syr-charcoal);
          --muted: var(--basir-syr-umber);
          --accent: var(--basir-syr-forest);
          --accent-2: var(--basir-syr-wheat);
          --critical: var(--basir-severity-critical);
          --high: var(--basir-severity-high);
          --elevated: var(--basir-severity-elevated);
          --normal: var(--basir-severity-normal);
          --radius: 20px;
          --radius-sm: 12px;
          --transition-fast: 0.18s ease;
          min-height: 100vh;
          padding: 20px;
          position: relative;
          overflow: hidden;
          background:
            radial-gradient(1200px 500px at 10% -20%, rgba(var(--basir-syr-forest-rgb), 0.18), transparent 65%),
            radial-gradient(900px 420px at 100% 0%, rgba(var(--basir-syr-wheat-rgb), 0.18), transparent 60%),
            linear-gradient(145deg, var(--bg-0), var(--bg-1)) !important;
          color: var(--text) !important;
          font-family: "Qamra", "Cairo", "Noto Kufi Arabic", sans-serif;
        }

        .intel-lab-root::before,
        .intel-lab-root::after {
          content: "";
          position: absolute;
          pointer-events: none;
          z-index: 0;
          border-radius: 50%;
          filter: blur(2px);
        }

        .intel-lab-root::before {
          width: 340px;
          height: 340px;
          background: rgba(var(--basir-syr-forest-rgb), 0.14);
          top: -120px;
          left: -90px;
        }

        .intel-lab-root::after {
          width: 300px;
          height: 300px;
          background: rgba(var(--basir-syr-wheat-rgb), 0.12);
          bottom: -120px;
          right: -90px;
        }

        .intel-lab-shell {
          position: relative;
          z-index: 1;
          max-width: 1240px;
          margin: 0 auto;
          background: var(--panel) !important;
          border: 1px solid var(--line) !important;
          border-radius: var(--radius) !important;
          padding: 20px;
          backdrop-filter: blur(10px);
          box-shadow: 0 22px 45px rgba(var(--basir-syr-charcoal-rgb), 0.18) !important;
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
          padding: 4px 10px;
          border-radius: 999px;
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
          color: #6a5847;
          max-width: 820px;
          font-size: 0.98rem;
          line-height: 1.6;
        }

        .toolbar {
          display: flex;
          align-items: center;
          gap: 10px;
          flex-wrap: wrap;
          margin-bottom: 14px;
          background: var(--panel-2) !important;
          border: 1px solid var(--line) !important;
          border-radius: var(--radius-sm);
          padding: 12px;
        }

        .toolbar label {
          font-size: 11.5px;
          color: var(--muted);
          font-weight: 800;
          letter-spacing: 0.04em;
        }

        .toolbar input {
          width: 92px;
          padding: 0.58rem 0.85rem;
          border-radius: var(--radius-sm);
          border: 1px solid rgba(61, 52, 43, 0.26) !important;
          background: rgba(255, 255, 255, 0.8) !important;
          color: var(--text);
          font-weight: 600;
          font-size: 0.92rem;
        }

        .toolbar select {
          padding: 0.58rem 0.9rem;
          border-radius: var(--radius-sm);
          border: 1px solid rgba(61, 52, 43, 0.26) !important;
          background: rgba(255, 255, 255, 0.8) !important;
          color: var(--text);
          font-weight: 600;
          font-size: 0.92rem;
        }

        .chip {
          border-radius: 999px;
          border: 1px solid rgba(31, 90, 69, 0.26) !important;
          background: rgba(255, 255, 255, 0.72) !important;
          padding: 5px 9px;
          font-size: 11px;
          color: #4f3f33 !important;
          font-weight: 700;
        }

        .chip.chip-soft {
          border-color: rgba(198, 161, 91, 0.35) !important;
          background: rgba(var(--basir-syr-wheat-rgb), 0.12) !important;
        }

        .status {
          margin-left: auto;
          background: var(--basir-status-ok-bg) !important;
          color: var(--basir-status-ok-fg) !important;
          border: 1px solid var(--basir-status-ok-border) !important;
          border-radius: 999px;
          padding: 4px 10px;
          font-size: 11px;
          font-weight: 800;
        }

        .status.loading {
          background: var(--basir-status-loading-bg) !important;
          border-color: var(--basir-status-loading-border) !important;
          color: var(--basir-status-loading-fg) !important;
        }

        .error {
          color: var(--basir-status-error-fg);
          font-weight: 700;
          margin: 6px 0 12px;
        }

        .no-data-banner {
          border: 1px solid var(--basir-status-loading-border);
          background: rgba(255, 247, 230, 0.82);
          color: #835300;
          border-radius: 12px;
          padding: 10px 12px;
          margin: 6px 0 12px;
        }

        .no-data-banner p {
          margin: 6px 0 8px;
          font-size: 12px;
          color: #946932;
        }

        .no-data-actions {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
        }

        .kpis {
          display: grid;
          gap: 12px;
          grid-template-columns: repeat(4, minmax(0, 1fr));
          margin-bottom: 14px;
        }

        .kpi-card {
          background: linear-gradient(165deg, rgba(255, 255, 255, 0.94), rgba(247, 242, 232, 0.94)) !important;
          border: 1px solid var(--line) !important;
          border-radius: 12px;
          padding: 12px;
          min-height: 90px;
          display: flex;
          flex-direction: column;
          justify-content: space-between;
          box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7);
        }

        .kpi-label {
          font-size: 10.5px;
          color: #665343;
          text-transform: uppercase;
          letter-spacing: 0.06em;
          font-weight: 700;
        }

        .kpi-value {
          font-size: clamp(1.3rem, 0.8vw + 1rem, 1.9rem);
          font-weight: 900;
          color: #3d332b;
          line-height: 1.15;
          margin-top: 4px;
          text-shadow: 0 8px 18px rgba(63, 90, 102, 0.18);
        }

        .cards-grid {
          display: grid;
          grid-template-columns: repeat(12, minmax(0, 1fr));
          gap: 12px;
          align-items: stretch;
        }

        .panel {
          grid-column: span 6;
          background: linear-gradient(160deg, rgba(255, 255, 255, 0.94), rgba(244, 250, 251, 0.95)) !important;
          border: 1px solid var(--line) !important;
          border-radius: var(--radius-sm);
          padding: 12px 12px 10px;
          min-height: 220px;
          box-shadow: 0 10px 24px rgba(var(--basir-syr-charcoal-rgb), 0.12) !important;
        }

        .panel-wide {
          grid-column: span 12;
        }

        .panel-list .row-item,
        .panel-list .stack-item {
          border-bottom: 1px dashed rgba(61, 52, 43, 0.24);
          padding-bottom: 6px;
          margin-bottom: 8px;
        }

        .panel-list .stack-item:last-of-type,
        .panel-list .row-item:last-of-type {
          border-bottom: none;
          margin-bottom: 4px;
        }

        .geo-board {
          overflow: hidden;
        }

        .geo-note {
          margin-top: 8px;
          font-size: 11px;
          color: #6b5847;
        }

        .map-filter-row {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          margin: 4px 0 10px;
        }

        .country-search-row {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          margin: 2px 0 10px;
        }

        .country-search-row input {
          flex: 1 1 220px;
          min-width: 180px;
          padding: 0.6rem 1rem;
          border-radius: var(--radius-sm);
          border: 1px solid rgba(61, 52, 43, 0.26);
          background: rgba(255, 255, 255, 0.8);
          color: var(--text);
          font-weight: 600;
          font-size: 0.95rem;
        }

        .country-search-row button {
          border-radius: var(--radius-sm);
          border: 1px solid rgba(31, 90, 69, 0.4);
          background: rgba(var(--basir-syr-forest-rgb), 0.12);
          color: #184a3a;
          font-size: 0.95rem;
          font-weight: 600;
          padding: 0.6rem 1.25rem;
          cursor: pointer;
          transition: all var(--transition-fast);
          position: relative;
          overflow: hidden;
        }

        .country-search-row button:hover {
          background: rgba(31, 90, 69, 0.2);
          transform: translateY(-1px);
        }

        .country-search-row .btn-ghost {
          border-color: rgba(198, 161, 91, 0.4);
          background: rgba(var(--basir-syr-wheat-rgb), 0.1);
          color: #9c4c39;
        }

        .btn-filter {
          border-radius: var(--radius-sm);
          border: 1px solid rgba(61, 52, 43, 0.26);
          background: rgba(255, 255, 255, 0.78);
          color: #4f3f33;
          font-weight: 600;
          font-size: 0.9rem;
          padding: 0.4rem 0.75rem;
          cursor: pointer;
          transition: all var(--transition-fast);
        }

        .btn-filter:hover {
          background: rgba(var(--basir-syr-forest-rgb), 0.14);
          border-color: rgba(31, 90, 69, 0.45);
        }

        .btn-filter.active {
          border-color: rgba(31, 90, 69, 0.5);
          background: rgba(31, 90, 69, 0.2);
          color: #0d4f4a;
        }

        .focus-box {
          margin-top: 8px;
          border: 1px solid rgba(61, 52, 43, 0.24);
          border-radius: 10px;
          background: rgba(255, 255, 255, 0.74);
          padding: 8px;
        }

        .panel h2 {
          margin: 0 0 10px;
          font-size: 1.02rem;
          letter-spacing: 0.01em;
        }

        .empty-note {
          margin: 2px 0 10px;
          color: #73614f;
          font-size: 12px;
        }

        .panel h3 {
          margin: 10px 0 6px;
          font-size: 0.82rem;
          color: #6b5847;
          text-transform: uppercase;
          letter-spacing: 0.03em;
        }

        .row-item {
          display: flex;
          justify-content: space-between;
          gap: 8px;
          font-size: 12.5px;
          margin-bottom: 6px;
        }

        .stack-item {
          margin-bottom: 9px;
        }

        .row-title {
          font-size: 13px;
        }

        .subline {
          font-size: 11.2px;
          color: var(--muted);
          margin-top: 2px;
          line-height: 1.45;
        }

        .lvl-pill {
          display: inline-block;
          border-radius: 999px;
          border: 1px solid transparent;
          font-size: 10px;
          text-transform: uppercase;
          letter-spacing: 0.03em;
          padding: 1px 6px;
          margin-left: 4px;
          vertical-align: 1px;
        }

        .lvl-critical {
          background: rgba(198, 40, 40, 0.12);
          border-color: rgba(198, 40, 40, 0.35);
          color: var(--critical);
        }

        .lvl-high {
          background: var(--basir-status-loading-bg);
          border-color: var(--basir-status-loading-border);
          color: var(--high);
        }

        .lvl-elevated {
          background: rgba(178, 135, 4, 0.12);
          border-color: rgba(178, 135, 4, 0.34);
          color: var(--elevated);
        }

        .lvl-normal {
          background: var(--basir-status-ok-bg);
          border-color: var(--basir-status-ok-border);
          color: var(--normal);
        }

        .legend {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          margin-top: 8px;
        }

        .legend-item {
          display: inline-flex;
          align-items: center;
          gap: 5px;
          font-size: 10.8px;
          color: #587583;
        }

        .legend-item i {
          width: 12px;
          height: 12px;
          border-radius: 3px;
          border: 1px solid rgba(61, 52, 43, 0.35);
        }

        .chips-wrap {
          display: flex;
          flex-wrap: wrap;
          gap: 6px;
        }

        .mono {
          font-family: "Cascadia Code", "Consolas", "Courier New", monospace;
        }

        .reveal-1,
        .reveal-2,
        .reveal-3,
        .reveal-4 {
          animation: riseIn 0.5s ease-out both;
        }

        .reveal-2 {
          animation-delay: 0.07s;
        }

        .reveal-3 {
          animation-delay: 0.14s;
        }

        .reveal-4 {
          animation-delay: 0.2s;
        }

        @keyframes riseIn {
          from {
            opacity: 0;
            transform: translateY(8px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }

        @media (max-width: 1024px) {
          .intel-lab-shell {
            padding: 16px;
          }

          .kpis {
            grid-template-columns: repeat(2, minmax(0, 1fr));
          }

          .panel {
            grid-column: span 12;
          }
        }

        @media (max-width: 700px) {
          .intel-lab-root {
            padding: 10px;
          }

          .intel-lab-shell {
            padding: 11px;
          }

          .hero {
            flex-direction: column;
          }

          .toolbar {
            align-items: flex-start;
            gap: 8px;
          }

          .toolbar input,
          .toolbar select {
            min-height: 36px;
            font-size: 0.9rem;
          }

          .status {
            margin-left: 0;
          }

          .panel {
            min-height: 0;
          }

          .kpis {
            grid-template-columns: repeat(1, minmax(0, 1fr));
            gap: 10px;
          }

          .kpi-value {
            font-size: 1.6rem;
          }

          .hero h1 {
            font-size: 1.55rem;
          }

          .hero p {
            font-size: 0.92rem;
          }
        }

        @media (max-width: 440px) {
          .toolbar {
            padding: 9px;
          }

          .chip {
            font-size: 10.5px;
            padding: 4px 8px;
          }

          .row-item {
            font-size: 12px;
          }

          .country-search-row input {
            min-width: 100%;
          }
        }
      `));
}
function IntelLabPage() {
  return /* @__PURE__ */ React.createElement(Suspense, { fallback: /* @__PURE__ */ React.createElement("main", { style: { padding: 24 } }, "\u062C\u0627\u0631\u064A \u062A\u062D\u0645\u064A\u0644 \u0645\u062E\u062A\u0628\u0631 \u0627\u0644\u0627\u0633\u062A\u062E\u0628\u0627\u0631\u0627\u062A...") }, /* @__PURE__ */ React.createElement(IntelLabContent, null));
}
export {
  IntelLabPage as default
};





