import { MonitorDashboard } from "@/components/monitor-dashboard";
import { resolveGeoPoint } from "@/lib/geo";
import { getApiHealth, getClusteredEvents, getDocumentStats, getManagerSummary, getSearchAnalyticsSummary } from "@/lib/api";
import type { ApiFetchError } from "@/lib/api";

type Incident = {
  id: string;
  title: string;
  sector: string;
  location: string;
  severity: "حرج" | "مرتفع" | "متوسط";
  time: string;
};

type Risk = {
  title: string;
  score: number;
  level: "critical" | "high" | "medium";
};

type GeoIncidentPoint = {
  id: string;
  title: string;
  label: string;
  severity: Incident["severity"];
  lat: number;
  lng: number;
  incidentId?: string;
};

type MetricTile = {
  label: string;
  value: string;
  icon: "api" | "alert" | "events" | "critical";
};

type SourceHealth = {
  health: boolean;
  stats: boolean;
  manager: boolean;
  events: boolean;
};

export default async function HomePage() {
  const [healthResult, statsResult, managerResult, clusteredResult, searchAnalyticsResult] = await Promise.all([
    getApiHealth(),
    getDocumentStats(),
    getManagerSummary(),
    getClusteredEvents(),
    getSearchAnalyticsSummary(24)
  ]);

  const health = healthResult.data;
  const stats = statsResult.data;
  const manager = managerResult.data;
  const clustered = clusteredResult.data;
  const searchAnalytics = searchAnalyticsResult.data;

  const sourceHealth: SourceHealth = {
    health: healthResult.ok,
    stats: statsResult.ok,
    manager: managerResult.ok,
    events: clusteredResult.ok
  };

  const sourceErrors: Record<keyof SourceHealth, ApiFetchError | null> = {
    health: healthResult.error,
    stats: statsResult.error,
    manager: managerResult.error,
    events: clusteredResult.error
  };

  const apiOnline = Boolean(health && health.status !== "error");
  const eventsCount = manager?.kpis.active_events ?? stats?.kpis.events_24h ?? clustered?.total ?? 0;
  const criticalAlerts = manager?.kpis.high_alerts ?? stats?.kpis.active_anomalies ?? 0;
  const alertLevel = getAlertLevel(criticalAlerts, eventsCount);
  const incidents = buildIncidents(manager?.top_events, clustered?.events);
  const risks = buildRisks(clustered?.events, incidents);
  const geoPoints = buildGeoPoints(clustered?.events, incidents);
  const generatedAtLabel = formatGeneratedAt(manager?.generated_at ?? health?.timestamp ?? null);
  const metrics = buildMetricTiles(apiOnline, alertLevel, eventsCount, criticalAlerts);
  const analystNote = buildAnalystNote({
    docs24h: stats?.kpis.documents_24h ?? manager?.kpis.documents ?? 0,
    activeSources: stats?.kpis.active_sources_24h ?? manager?.kpis.enabled_sources ?? 0,
    docsDelta: manager?.kpis.docs_delta ?? 0,
    openFlags: manager?.kpis.open_flags ?? 0,
    incidentsCount: incidents.length
  });

  return (
    <MonitorDashboard
      generatedAtLabel={generatedAtLabel}
      metrics={metrics}
      incidents={incidents}
      risks={risks}
      analystNote={analystNote}
      geoPoints={geoPoints}
      sourceHealth={sourceHealth}
      systemNotice={buildSystemNotice(sourceHealth, sourceErrors)}
      manager={manager}
      stats={stats}
      searchAnalytics={searchAnalytics}
    />
  );
}

function buildSystemNotice(
  sourceHealth: SourceHealth,
  sourceErrors: Record<keyof SourceHealth, ApiFetchError | null>
): string | null {
  const endpointMap: Record<keyof SourceHealth, string> = {
    health: "health",
    stats: "documents/stats",
    manager: "dashboard/manager",
    events: "events/cluster"
  };

  const downReasons: string[] = [];
  for (const key of Object.keys(endpointMap) as Array<keyof SourceHealth>) {
    if (sourceHealth[key]) {
      continue;
    }

    const reason = sourceErrors[key] ? formatErrorReason(sourceErrors[key]!) : "unavailable";
    downReasons.push(`${endpointMap[key]} (${reason})`);
  }

  if (downReasons.length === 0) {
    return null;
  }

  return `بعض مصادر البيانات غير متاحة حالياً: ${downReasons.join("، ")} — يتم عرض بيانات جزئية.`;
}

function formatErrorReason(error: ApiFetchError): string {
  if (error.kind === "http") {
    return error.status ? `HTTP ${error.status}` : "HTTP error";
  }

  if (error.kind === "timeout") {
    return "timeout";
  }

  if (error.kind === "parse") {
    return "invalid payload";
  }

  return "network";
}

function getAlertLevel(criticalAlerts: number, eventsCount: number): string {
  if (criticalAlerts >= 5 || eventsCount >= 25) {
    return "High";
  }

  if (criticalAlerts >= 2 || eventsCount >= 10) {
    return "Amber";
  }

  return "Stable";
}

function buildIncidents(
  topEvents?: Array<{
    id: string;
    title: string;
    status?: string;
    trend_score?: number;
    confidence_score?: number;
    last_updated?: string | null;
    locations?: string[];
  }>,
  clusteredEvents?: Array<{
    id?: string | null;
    title: string;
    category: string;
    last_updated: string;
    trend_score: number;
    confidence_score?: number | null;
    status?: string | null;
    geographic_locations?: Array<Record<string, unknown>> | null;
  }>
): Incident[] {
  const preferred = topEvents?.length
    ? topEvents.map((event) => ({
        id: event.id,
        title: event.title,
        sector: normalizeSector(event.status ?? "تشغيلي"),
        location: normalizeLocation(event.locations),
        severity: severityFromScores(event.trend_score ?? 0, event.confidence_score ?? 0),
        time: relativeTime(event.last_updated ?? null)
      }))
    : [];

  if (preferred.length > 0) {
    return preferred.slice(0, 6);
  }

  const fallback =
    clusteredEvents?.map((event, index) => ({
      id: event.id ?? `event-${index}`,
      title: event.title,
      sector: normalizeSector(event.category),
      location: normalizeGeoLocation(event.geographic_locations),
      severity: severityFromScores(event.trend_score ?? 0, event.confidence_score ?? 0),
      time: relativeTime(event.last_updated)
    })) ?? [];

  if (fallback.length > 0) {
    return fallback.slice(0, 6);
  }

  return [
    {
      id: "fallback-1",
      title: "لا توجد أحداث مهيأة للعرض حاليًا",
      sector: "تشغيلي",
      location: "بانتظار البيانات",
      severity: "متوسط",
      time: "الآن"
    }
  ];
}

function buildRisks(
  clusteredEvents: Array<{
    category: string;
    trend_score: number;
    confidence_score?: number | null;
  }> | undefined,
  incidents: Incident[]
): Risk[] {
  const categoryScores = new Map<string, number[]>();

  for (const event of clusteredEvents ?? []) {
    const key = normalizeSector(event.category);
    const compositeScore = Math.min(100, Math.round((event.trend_score ?? 0) * 10 + (event.confidence_score ?? 0) * 35));
    const scores = categoryScores.get(key) ?? [];
    scores.push(compositeScore);
    categoryScores.set(key, scores);
  }

  const risks = Array.from(categoryScores.entries())
    .map(([title, scores]) => {
      const score = Math.max(24, Math.min(100, Math.round(scores.reduce((sum, current) => sum + current, 0) / scores.length)));

      return {
        title,
        score,
        level: score >= 80 ? "critical" : score >= 60 ? "high" : "medium"
      } as Risk;
    })
    .sort((left, right) => right.score - left.score)
    .slice(0, 4);

  if (risks.length > 0) {
    return risks;
  }

  return incidents.slice(0, 4).map((incident, index) => ({
    title: incident.sector,
    score: Math.max(35, 76 - index * 12),
    level: incident.severity === "حرج" ? "critical" : incident.severity === "مرتفع" ? "high" : "medium"
  }));
}

function buildAnalystNote(input: {
  docs24h: number;
  activeSources: number;
  docsDelta: number;
  openFlags: number;
  incidentsCount: number;
}): string {
  const trendDirection = input.docsDelta > 0 ? "تصاعد" : input.docsDelta < 0 ? "تراجع" : "استقرار";

  return `خلال آخر 24 ساعة تم رصد ${input.docs24h} مستندًا من ${input.activeSources} مصادر نشطة، مع ${input.incidentsCount} أحداث معروضة حاليًا. الاتجاه العام يشير إلى ${trendDirection} في التدفق اليومي، بينما بقيت الأعلام المفتوحة عند ${input.openFlags}.`;
}

function buildGeoPoints(
  clusteredEvents: Array<{
    id?: string | null;
    title: string;
    trend_score: number;
    confidence_score?: number | null;
    geographic_locations?: Array<Record<string, unknown>> | null;
  }> | undefined,
  incidents: Incident[]
): GeoIncidentPoint[] {
  const points: GeoIncidentPoint[] = [];

  for (const [index, event] of (clusteredEvents ?? []).entries()) {
    for (const location of event.geographic_locations ?? []) {
      const resolved = resolveGeoPoint({
        name: asString(location.name),
        country: asString(location.country),
        region: asString(location.region),
        latitude: asNumber(location.latitude),
        longitude: asNumber(location.longitude)
      });

      if (!resolved) {
        continue;
      }

      points.push({
        id: `${event.id ?? `event-${index}`}-${resolved.label}`,
        title: event.title,
        label: resolved.label,
        severity: severityFromScores(event.trend_score ?? 0, event.confidence_score ?? 0),
        lat: resolved.lat,
        lng: resolved.lng,
        incidentId: event.id ?? undefined
      });

      break;
    }
  }

  if (points.length > 0) {
    return dedupeGeoPoints(points).slice(0, 8);
  }

  const fallbackPoints: GeoIncidentPoint[] = [];

  for (const incident of incidents) {
    const resolved = resolveGeoPoint({ name: incident.location });
    if (!resolved) {
      continue;
    }

    fallbackPoints.push({
      id: incident.id,
      title: incident.title,
      label: resolved.label,
      severity: incident.severity,
      lat: resolved.lat,
      lng: resolved.lng,
      incidentId: incident.id
    });
  }

  return fallbackPoints.slice(0, 8);
}

function normalizeSector(value: string | null | undefined): string {
  if (!value) {
    return "تشغيلي";
  }

  const normalized = value.trim();
  return normalized.length > 0 ? normalized : "تشغيلي";
}

function normalizeLocation(locations: string[] | undefined): string {
  if (!locations || locations.length === 0) {
    return "غير محدد";
  }

  return locations[0] ?? "غير محدد";
}

function normalizeGeoLocation(locations: Array<Record<string, unknown>> | null | undefined): string {
  if (!locations || locations.length === 0) {
    return "غير محدد";
  }

  const location = locations[0];
  const label = location.name ?? location.label ?? location.city ?? location.country;

  return typeof label === "string" && label.length > 0 ? label : "غير محدد";
}

function dedupeGeoPoints(points: GeoIncidentPoint[]): GeoIncidentPoint[] {
  const seen = new Set<string>();
  return points.filter((point) => {
    const key = `${point.label}-${point.lat}-${point.lng}`;
    if (seen.has(key)) {
      return false;
    }

    seen.add(key);
    return true;
  });
}

function asString(value: unknown): string | null {
  return typeof value === "string" && value.trim().length > 0 ? value : null;
}

function asNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function severityFromScores(trendScore: number, confidenceScore: number): Incident["severity"] {
  if (trendScore >= 7 || confidenceScore >= 0.78) {
    return "حرج";
  }

  if (trendScore >= 4 || confidenceScore >= 0.55) {
    return "مرتفع";
  }

  return "متوسط";
}

function relativeTime(value: string | null): string {
  if (!value) {
    return "الآن";
  }

  const timestamp = new Date(value);

  if (Number.isNaN(timestamp.getTime())) {
    return "الآن";
  }

  const diffMinutes = Math.max(0, Math.round((Date.now() - timestamp.getTime()) / 60000));

  if (diffMinutes < 1) {
    return "الآن";
  }

  if (diffMinutes < 60) {
    return `قبل ${diffMinutes} دقيقة`;
  }

  const diffHours = Math.round(diffMinutes / 60);

  if (diffHours < 24) {
    return `قبل ${diffHours} ساعة`;
  }

  const diffDays = Math.round(diffHours / 24);
  return `قبل ${diffDays} يوم`;
}

function formatGeneratedAt(value: string | null): string {
  if (!value) {
    return "الآن";
  }

  const timestamp = new Date(value);

  if (Number.isNaN(timestamp.getTime())) {
    return "الآن";
  }

  return new Intl.DateTimeFormat("ar-SY", {
    hour: "2-digit",
    minute: "2-digit"
  }).format(timestamp);
}

function buildMetricTiles(apiOnline: boolean, alertLevel: string, eventsCount: number, criticalAlerts: number): MetricTile[] {
  return [
    {
      label: "حالة API",
      value: apiOnline ? "متصل" : "غير متاح",
      icon: "api"
    },
    {
      label: "درجة التأهب",
      value: alertLevel,
      icon: "alert"
    },
    {
      label: "الأحداث/24س",
      value: eventsCount.toLocaleString("en-US"),
      icon: "events"
    },
    {
      label: "تنبيه حرِج",
      value: criticalAlerts.toLocaleString("en-US"),
      icon: "critical"
    }
  ];
}
