"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { CheckCircle2, RefreshCcw, TriangleAlert } from "lucide-react";
import { DashboardOverviewPanel } from "@/components/dashboard-overview-panel";
import { DashboardSectionTabs } from "@/components/dashboard-section-tabs";
import { IncidentsPanel } from "@/components/incidents-panel";
import { LiveChannelsPanel } from "@/components/live-channels-panel";
import { LiveEventTicker } from "@/components/live-event-ticker";
import { OpsSummaryPanel } from "@/components/ops-summary-panel";
import { WatchlistPanel } from "@/components/watchlist-panel";
import { SectorTrendsPanel } from "@/components/sector-trends-panel";
import { ExtendedAPIPanel } from "@/components/extended-api-panel";
import { GeoIncidentPoint, Incident, MetricTile, Risk } from "@/components/dashboard-types";
import { projectGeoPoint } from "@/lib/geo";
import { SearchModal } from "@/components/search-modal";
import { SearchKeyboardIndicator } from "@/components/search-keyboard-indicator";
import { useGlobalSearchShortcut } from "@/lib/hooks/useGlobalSearchShortcut";
import { SearchResult } from "@/lib/search/search-engine";

type Props = {
  generatedAtLabel: string;
  metrics: MetricTile[];
  incidents: Incident[];
  risks: Risk[];
  analystNote: string;
  geoPoints: GeoIncidentPoint[];
  sourceHealth: {
    health: boolean;
    stats: boolean;
    manager: boolean;
    events: boolean;
  };
  systemNotice: string | null;
  manager?: unknown;
  stats?: unknown;
  searchAnalytics?: unknown;
};

type DashboardTab = "overview" | "live" | "incidents";

const severityClassMap: Record<Incident["severity"], string> = {
  "حرج": "bg-[#4a151e] text-[#f7ecee] border-[#6b1f2a]",
  "مرتفع": "bg-[#6b1f2a] text-[#fff5e6] border-[#988561]",
  "متوسط": "bg-[#f3efe4] text-[#054239] border-[#b9a779]"
};

export function MonitorDashboard({ generatedAtLabel, metrics, incidents, risks, analystNote, geoPoints, sourceHealth, systemNotice, manager, stats, searchAnalytics }: Props) {
  const [activeTab, setActiveTab] = useState<DashboardTab>("overview");
  const [selectedIncidentId, setSelectedIncidentId] = useState<string>(incidents[0]?.id ?? "");
  const [filteredIncidents, setFilteredIncidents] = useState<Incident[]>(incidents);
  const [externalIncidentQuery, setExternalIncidentQuery] = useState<string>("");
  const [isProgrammaticScroll, setIsProgrammaticScroll] = useState<boolean>(false);
  const didInitHashRef = useRef<boolean>(false);
    const { isSearchModalOpen, setIsSearchModalOpen } = useGlobalSearchShortcut();
    const [selectedSearchResult, setSelectedSearchResult] = useState<SearchResult | null>(null);
  const overviewRef = useRef<HTMLElement | null>(null);
  const liveRef = useRef<HTMLDivElement | null>(null);
  const incidentsRef = useRef<HTMLDivElement | null>(null);

  const projectedPoints = geoPoints.slice(0, 8).map((point) => ({
    ...point,
    ...projectGeoPoint(point.lat, point.lng, 800, 360)
  }));

  const selectedIncident = filteredIncidents.find((incident) => incident.id === selectedIncidentId) ?? filteredIncidents[0] ?? null;
  const selectedGeoPoints = useMemo(() => {
    if (!selectedIncident) {
      return projectedPoints.slice(0, 2);
    }

    const direct = projectedPoints.filter((point) => point.incidentId === selectedIncident.id);
    if (direct.length > 0) {
      return direct;
    }

    const byTitle = projectedPoints.filter((point) => point.title === selectedIncident.title);
    return byTitle.length > 0 ? byTitle : projectedPoints.slice(0, 2);
  }, [projectedPoints, selectedIncident]);

  const healthySources = useMemo(
    () => Object.values(sourceHealth).filter(Boolean).length,
    [sourceHealth]
  );

  const criticalIncidents = useMemo(
    () => incidents.filter((incident) => incident.severity === "حرج").length,
    [incidents]
  );

  const topRisk = risks[0] ? { title: risks[0].title, score: risks[0].score } : null;
  const freshestIncidentTime = incidents[0]?.time ?? "الآن";

  useEffect(() => {
    const sections: Array<{ tab: DashboardTab; element: Element | null }> = [
      { tab: "overview", element: overviewRef.current },
      { tab: "live", element: liveRef.current },
      { tab: "incidents", element: incidentsRef.current }
    ];

    const observer = new IntersectionObserver(
      (entries) => {
        if (isProgrammaticScroll) {
          return;
        }

        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];

        if (!visible) {
          return;
        }

        const matched = sections.find((section) => section.element === visible.target);
        if (matched) {
          setActiveTab(matched.tab);
        }
      },
      {
        rootMargin: "-20% 0px -55% 0px",
        threshold: [0.25, 0.5, 0.75]
      }
    );

    for (const section of sections) {
      if (section.element) {
        observer.observe(section.element);
      }
    }

    return () => {
      observer.disconnect();
    };
  }, [isProgrammaticScroll]);

  useEffect(() => {
    function parseHashToTab(hash: string): DashboardTab | null {
      const normalized = hash.replace(/^#/, "").trim().toLowerCase();
      if (normalized === "overview" || normalized === "live" || normalized === "incidents") {
        return normalized;
      }
      return null;
    }

    const applyHashNavigation = () => {
      const tabFromHash = parseHashToTab(window.location.hash);
      if (!tabFromHash) {
        return;
      }

      scrollToTab(tabFromHash, { updateHash: false });
    };

    applyHashNavigation();
    didInitHashRef.current = true;

    window.addEventListener("hashchange", applyHashNavigation);
    return () => {
      window.removeEventListener("hashchange", applyHashNavigation);
    };
  }, []);

  useEffect(() => {
    if (!didInitHashRef.current) {
      return;
    }

    const nextHash = `#${activeTab}`;
    if (window.location.hash !== nextHash) {
      window.history.replaceState(null, "", nextHash);
    }
  }, [activeTab]);

  function scrollToTab(tab: DashboardTab, options?: { updateHash?: boolean }) {
    const updateHash = options?.updateHash ?? true;
    setIsProgrammaticScroll(true);
    setActiveTab(tab);

    const target = tab === "overview"
      ? overviewRef.current
      : tab === "live"
        ? liveRef.current
        : incidentsRef.current;

    target?.scrollIntoView({ behavior: "smooth", block: "start" });

    if (updateHash) {
      const nextHash = `#${tab}`;
      if (window.location.hash !== nextHash) {
        window.history.replaceState(null, "", nextHash);
      }
    }

    window.setTimeout(() => {
      setIsProgrammaticScroll(false);
    }, 450);
  }

    const handleSearchResultSelect = (result: SearchResult) => {
      setSelectedSearchResult(result);

      // Route based on result type
      if (result.type === "incident") {
          setExternalIncidentQuery("");
        const incident = incidents.find((i) => i.id === result.id);
        if (incident) {
          setSelectedIncidentId(result.id);
          // Scroll to incidents section to show the selected incident
          scrollToTab("incidents", { updateHash: true });
        }
      } else if (result.type === "location" && result.metadata.location) {
          const location = result.metadata.location;
          const locationIncident = incidents.find((incident) =>
            incident.location.toLowerCase().includes(location.toLowerCase())
          );

          if (locationIncident) {
            setSelectedIncidentId(locationIncident.id);
          }
          setExternalIncidentQuery(location);
          scrollToTab("overview", { updateHash: true });
      } else if (result.type === "sector") {
          const sector = result.metadata.sector ?? result.title;
          const sectorIncident = incidents.find((incident) =>
            incident.sector.toLowerCase().includes(sector.toLowerCase())
          );

          if (sectorIncident) {
            setSelectedIncidentId(sectorIncident.id);
          }
          setExternalIncidentQuery(sector);
          scrollToTab("incidents", { updateHash: true });
      }

      // Close modal after 200ms to allow highlight animation
      setTimeout(() => {
        setIsSearchModalOpen(false);
      }, 200);
    };

  return (
    <main className="relative z-10 mx-auto w-full max-w-[1400px] px-4 pb-10 pt-6 md:px-6 lg:px-10">
      <section data-testid="system-notice" className={`mb-4 rounded-2xl border p-3 backdrop-blur ${systemNotice ? "border-[#d9b1b8] bg-[#faecef]/90" : "border-[#cdd9d2] bg-white/60"}`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm">
            {systemNotice ? (
              <TriangleAlert className="h-4 w-4 text-[#7d1f2d]" />
            ) : (
              <CheckCircle2 className="h-4 w-4 text-[#175b34]" />
            )}
            <span className={systemNotice ? "text-[#7d1f2d]" : "text-[#175b34]"}>
              {systemNotice ?? "جميع مصادر البيانات تعمل بشكل طبيعي."}
            </span>
          </div>

          <button
            type="button"
            onClick={() => window.location.reload()}
            className="inline-flex items-center gap-2 rounded-xl border border-[#d6cfb8] bg-[#fbfaf6] px-3 py-1.5 text-xs font-semibold text-[#4a151e] transition hover:bg-white"
          >
            <RefreshCcw className="h-3.5 w-3.5" />
            تحديث الآن
          </button>
            <SearchKeyboardIndicator
              onClick={() => setIsSearchModalOpen(true)}
            />
        </div>

        <div className="mt-2 flex flex-wrap gap-2 text-xs">
          <HealthChip label="health" ok={sourceHealth.health} />
          <HealthChip label="documents/stats" ok={sourceHealth.stats} />
          <HealthChip label="dashboard/manager" ok={sourceHealth.manager} />
          <HealthChip label="events/cluster" ok={sourceHealth.events} />
        </div>
      </section>

      <LiveEventTicker
        incidents={incidents}
        selectedIncidentId={selectedIncidentId}
        onSelectIncident={setSelectedIncidentId}
        prioritizeByRisk={true}
      />

      <OpsSummaryPanel
        healthySources={healthySources}
        totalSources={Object.keys(sourceHealth).length}
        criticalIncidents={criticalIncidents}
        topRisk={topRisk}
        freshestIncidentTime={freshestIncidentTime}
      />

      <div className="grid gap-4 md:grid-cols-2 my-4">
        <WatchlistPanel
          incidents={incidents}
          selectedIncidentId={selectedIncidentId}
          onSelectIncident={setSelectedIncidentId}
        />
        <SectorTrendsPanel incidents={incidents} />
      </div>

      <ExtendedAPIPanel manager={manager} stats={stats} searchAnalytics={searchAnalytics} />

      <DashboardSectionTabs activeTab={activeTab} onSelectTab={scrollToTab} />

      <section ref={overviewRef} id="overview">
        <DashboardOverviewPanel
          generatedAtLabel={generatedAtLabel}
          metrics={metrics}
          risks={risks}
          analystNote={analystNote}
          projectedPoints={projectedPoints}
          selectedIncident={selectedIncident}
          selectedGeoPoints={selectedGeoPoints}
          onSelectIncident={setSelectedIncidentId}
        />
      </section>

      <div ref={liveRef} id="live">
        <LiveChannelsPanel />
      </div>

      <div ref={incidentsRef} id="incidents" data-testid="incidents-section">
        <IncidentsPanel
          incidents={incidents}
          selectedIncidentId={selectedIncidentId}
          onSelectIncident={setSelectedIncidentId}
          onFilteredIncidentsChange={setFilteredIncidents}
          externalQuery={externalIncidentQuery}
          severityClassMap={severityClassMap}
        />
      </div>

        {/* Search Modal */}
        <SearchModal
          incidents={incidents}
          isOpen={isSearchModalOpen}
          onClose={() => setIsSearchModalOpen(false)}
          onSelectResult={handleSearchResultSelect}
        />

        {/* Show selected search result indicator */}
        {selectedSearchResult && (
          <div data-testid="selected-search-result" className="fixed bottom-4 right-4 z-40 p-4 bg-[#d4ccb8]/20 border border-[#d4ccb8] rounded-lg text-sm text-[#1f1f1f] max-w-xs">
            <div className="font-semibold">Selected from search:</div>
            <div className="text-xs text-[#6a6465] mt-1">{selectedSearchResult.title}</div>
          </div>
        )}
    </main>
  );
}

function HealthChip({ label, ok }: { label: string; ok: boolean }) {
  return (
    <span
      className={`rounded-full border px-2.5 py-1 ${ok ? "border-[#b7d7c4] bg-[#edf8f1] text-[#175b34]" : "border-[#e1b7bf] bg-[#fff1f4] text-[#8c2f3a]"}`}
    >
      {label}: {ok ? "OK" : "DOWN"}
    </span>
  );
}
