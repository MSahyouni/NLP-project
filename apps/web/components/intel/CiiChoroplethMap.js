"use client";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
const LEAFLET_CSS_ID = "basir-leaflet-css";
const LEAFLET_JS_ID = "basir-leaflet-js";
const WORLD_GEOJSON_URL = "https://raw.githubusercontent.com/datasets/geo-countries/master/data/countries.geojson";
const COUNTRY_ALIAS_GROUPS = [
  ["united states", "united states of america", "usa", "us", "u s", "u s a"],
  ["united kingdom", "uk", "u k", "great britain", "britain"],
  ["united arab emirates", "uae", "u a e"],
  ["russia", "russian federation"],
  ["south korea", "republic of korea", "korea south"],
  ["north korea", "democratic peoples republic of korea", "dprk", "korea north"],
  ["iran", "iran islamic republic of"],
  ["syria", "syrian arab republic"],
  ["venezuela", "venezuela bolivarian republic of"],
  ["moldova", "moldova republic of"],
  ["tanzania", "tanzania united republic of"],
  ["laos", "lao peoples democratic republic", "lao pdr"],
  ["vietnam", "viet nam"],
  ["bolivia", "bolivia plurinational state of"],
  ["brunei", "brunei darussalam"],
  ["czechia", "czech republic"],
  ["ivory coast", "cote d ivoire", "cote divoire"]
];
const ALIAS_LOOKUP = COUNTRY_ALIAS_GROUPS.reduce((acc, group) => {
  const normalized = Array.from(new Set(group.map((item) => normalizeCountryName(item)).filter(Boolean)));
  for (const name of normalized) {
    acc[name] = normalized;
  }
  return acc;
}, {});
function normalizeCountryName(value) {
  return (value || "").toLowerCase().replace(/[()]/g, " ").replace(/[^a-z0-9\s]/g, " ").replace(/\b(the|republic|state|kingdom|federal|islamic|arab|of|and)\b/g, " ").replace(/\s+/g, " ").trim();
}
function scoreColor(score) {
  if (score >= 81) {
    return "#7f1d1d";
  }
  if (score >= 66) {
    return "#e03131";
  }
  if (score >= 51) {
    return "#f08c00";
  }
  if (score >= 31) {
    return "#e6b422";
  }
  return "#2f9e44";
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
function loadLeafletAssets() {
  return new Promise((resolve, reject) => {
    if (window.L) {
      resolve();
      return;
    }
    if (!document.getElementById(LEAFLET_CSS_ID)) {
      const css = document.createElement("link");
      css.id = LEAFLET_CSS_ID;
      css.rel = "stylesheet";
      css.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
      document.head.appendChild(css);
    }
    const existing = document.getElementById(LEAFLET_JS_ID);
    if (existing) {
      existing.addEventListener("load", () => resolve(), { once: true });
      existing.addEventListener("error", () => reject(new Error("Leaflet JS failed to load")), { once: true });
      return;
    }
    const script = document.createElement("script");
    script.id = LEAFLET_JS_ID;
    script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Leaflet JS failed to load"));
    document.body.appendChild(script);
  });
}
function CiiChoroplethMap({ countries, selectedCountry, onSelectCountry, filterLevel }) {
  const hostRef = useRef(null);
  const mapRef = useRef(null);
  const layerRef = useRef(null);
  const [error, setError] = useState(null);
  const index = useMemo(() => {
    const byName = {};
    for (const row of countries) {
      const normalized = normalizeCountryName(row.country);
      const keys = ALIAS_LOOKUP[normalized] || [normalized];
      for (const key of keys) {
        byName[key] = row;
      }
    }
    return byName;
  }, [countries]);
  const findCountryRowFromFeature = useCallback((props) => {
    const rawCandidates = [
      props.ADMIN,
      props.name,
      props.NAME,
      props.NAME_LONG,
      props.SOVEREIGNT,
      props.BRK_NAME,
      props.FORMAL_EN,
      props.ISO_A2,
      props.ISO_A3
    ].map((v) => String(v || "").trim()).filter(Boolean);
    for (const candidate of rawCandidates) {
      const key = normalizeCountryName(candidate);
      const aliasKeys = ALIAS_LOOKUP[key] || [key];
      for (const aliasKey of aliasKeys) {
        if (index[aliasKey]) {
          return index[aliasKey];
        }
      }
    }
    return null;
  }, [index]);
  useEffect(() => {
    let cancelled = false;
    async function init() {
      try {
        setError(null);
        await loadLeafletAssets();
        if (cancelled || !hostRef.current || !window.L) {
          return;
        }
        if (!mapRef.current) {
          mapRef.current = window.L.map(hostRef.current, {
            zoomControl: false,
            attributionControl: false,
            minZoom: 1,
            maxZoom: 7
          });
          const map = mapRef.current;
          map.setView([20, 10], 2);
          window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 7
          }).addTo(map);
        }
        const res = await fetch(WORLD_GEOJSON_URL);
        if (!res.ok) {
          throw new Error("World GeoJSON fetch failed");
        }
        const geo = await res.json();
        if (cancelled || !mapRef.current || !window.L) {
          return;
        }
        if (layerRef.current) {
          layerRef.current.remove();
          layerRef.current = null;
        }
        layerRef.current = window.L.geoJSON(geo, {
          style: (feature) => {
            const props = feature?.properties || {};
            const row = findCountryRowFromFeature(props);
            const isActiveLevel = !row ? false : row.level.toLowerCase() === filterLevel || filterLevel === "all";
            const score = row ? row.score : 0;
            return {
              color: "#2b2a27",
              weight: row && isActiveLevel ? 1 : 0.4,
              fillOpacity: row && isActiveLevel ? 0.65 : 0.12,
              fillColor: row && isActiveLevel ? scoreColor(score) : "#d9d4c9"
            };
          },
          onEachFeature: (feature, layer) => {
            const props = feature?.properties || {};
            const rawName = String(props.ADMIN || props.name || props.NAME || "Unknown");
            const row = findCountryRowFromFeature(props);
            const isActiveLevel = !row ? false : row.level.toLowerCase() === filterLevel || filterLevel === "all";
            const label = row ? `${rawName}: ${row.score} (${levelLabel(row.level)})` : `${rawName}: \u0644\u0627 \u062A\u0648\u062C\u062F \u062F\u0631\u062C\u0629 CII \u0646\u0634\u0637\u0629`;
            layer.bindTooltip(label, { sticky: true });
            if (row && isActiveLevel) {
              layer.on("click", () => onSelectCountry(row.country));
            }
            if (selectedCountry && row && row.country === selectedCountry && isActiveLevel) {
              layer.setStyle({ weight: 2.4, color: "#111827" });
            }
          }
        }).addTo(mapRef.current);
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "\u0641\u0634\u0644 \u062A\u0647\u064A\u0626\u0629 \u0627\u0644\u062E\u0631\u064A\u0637\u0629");
        }
      }
    }
    init();
    return () => {
      cancelled = true;
    };
  }, [filterLevel, findCountryRowFromFeature, onSelectCountry, selectedCountry]);
  useEffect(() => {
    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);
  return /* @__PURE__ */ React.createElement("div", null, error ? /* @__PURE__ */ React.createElement("div", { style: { fontSize: 12, color: "#8f2020", marginBottom: 6 } }, "\u062E\u0637\u0623 \u0641\u064A \u0627\u0644\u062E\u0631\u064A\u0637\u0629: ", error) : null, /* @__PURE__ */ React.createElement("div", { ref: hostRef, style: { width: "100%", height: 300, borderRadius: 12, border: "1px solid #d4c6b2", overflow: "hidden" } }));
}
export {
  CiiChoroplethMap
};
