"use client";

import { useEffect, useMemo, useState } from "react";
import { Search } from "lucide-react";
import { Incident } from "@/components/dashboard-types";

type IncidentSeverityFilter = "all" | Incident["severity"];
type IncidentTimeFilter = "all" | "15m" | "1h" | "6h" | "24h";

const TIME_FILTER_OPTIONS: Array<{ value: IncidentTimeFilter; label: string }> = [
  { value: "all", label: "الكل" },
  { value: "15m", label: "15د" },
  { value: "1h", label: "1س" },
  { value: "6h", label: "6س" },
  { value: "24h", label: "24س" }
];

type Props = {
  incidents: Incident[];
  selectedIncidentId: string;
  onSelectIncident: (incidentId: string) => void;
  onFilteredIncidentsChange: (incidents: Incident[]) => void;
  externalQuery?: string;
  severityClassMap: Record<Incident["severity"], string>;
};

export function IncidentsPanel({
  incidents,
  selectedIncidentId,
  onSelectIncident,
  onFilteredIncidentsChange,
  externalQuery,
  severityClassMap
}: Props) {
  const [incidentQuery, setIncidentQuery] = useState<string>("");
  const [incidentSeverityFilter, setIncidentSeverityFilter] = useState<IncidentSeverityFilter>("all");
  const [incidentTimeFilter, setIncidentTimeFilter] = useState<IncidentTimeFilter>("all");

  const filteredIncidents = useMemo(() => {
    const query = incidentQuery.trim().toLowerCase();

    return incidents.filter((incident) => {
      const severityMatches = incidentSeverityFilter === "all" || incident.severity === incidentSeverityFilter;
      const timeMatches = matchesTimeFilter(incident.time, incidentTimeFilter);
      const queryMatches =
        query.length === 0 ||
        incident.title.toLowerCase().includes(query) ||
        incident.location.toLowerCase().includes(query) ||
        incident.sector.toLowerCase().includes(query);

      return severityMatches && timeMatches && queryMatches;
    });
  }, [incidents, incidentQuery, incidentSeverityFilter, incidentTimeFilter]);

  useEffect(() => {
    onFilteredIncidentsChange(filteredIncidents);
  }, [filteredIncidents, onFilteredIncidentsChange]);

  useEffect(() => {
    if (typeof externalQuery === "string") {
      setIncidentQuery(externalQuery);
    }
  }, [externalQuery]);

  useEffect(() => {
    if (filteredIncidents.length === 0) {
      return;
    }

    if (!filteredIncidents.some((incident) => incident.id === selectedIncidentId)) {
      onSelectIncident(filteredIncidents[0].id);
    }
  }, [filteredIncidents, selectedIncidentId, onSelectIncident]);

  return (
    <section className="panel-rise panel-rise-delay-3 mt-6 rounded-3xl border border-white/40 bg-white/70 p-5 shadow-panel backdrop-blur md:p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-kufi text-lg font-bold text-[#002623] md:text-xl">موجز الحوادث المباشر</h2>
        <span className="text-xs font-semibold text-[#6b1f2a]">نتائج: {filteredIncidents.length} من {incidents.length}</span>
      </div>

      <div className="mb-4 rounded-2xl border border-[#ddd8ca] bg-[#fbfaf6] p-3">
        <div className="grid gap-3 md:grid-cols-[1fr_180px]">
        <label className="flex items-center gap-2 rounded-xl border border-[#d4ccb8] bg-white px-3 py-2">
          <Search className="h-4 w-4 text-[#6a6465]" />
          <input
            type="text"
            value={incidentQuery}
            onChange={(event) => setIncidentQuery(event.target.value)}
            placeholder="ابحث بالعنوان أو الموقع أو المجال"
            className="w-full border-none bg-transparent text-sm text-[#1f1f1f] outline-none"
          />
        </label>
        <select
          value={incidentSeverityFilter}
          onChange={(event) => setIncidentSeverityFilter(event.target.value as IncidentSeverityFilter)}
          className="rounded-xl border border-[#d4ccb8] bg-white px-3 py-2 text-sm text-[#1f1f1f]"
        >
          <option value="all">كل المستويات</option>
          <option value="حرج">حرج</option>
          <option value="مرتفع">مرتفع</option>
          <option value="متوسط">متوسط</option>
        </select>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-[#6a6465]">فلتر زمني سريع:</span>
          {TIME_FILTER_OPTIONS.map((option) => (
            <button
              key={option.value}
              type="button"
              onClick={() => setIncidentTimeFilter(option.value)}
              className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${incidentTimeFilter === option.value ? "border-[#6b1f2a] bg-[#6b1f2a] text-white" : "border-[#d4ccb8] bg-white text-[#3d3a3b] hover:bg-[#f4efe3]"}`}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {filteredIncidents.length === 0 ? (
        <div className="rounded-2xl border border-[#ddd8ca] bg-white/90 p-6 text-center text-sm text-[#5f5b5c]">
          لا توجد حوادث مطابقة للفلاتر الحالية.
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {filteredIncidents.map((incident) => (
            <article
              key={incident.id}
              className={`group cursor-pointer rounded-2xl border bg-white/90 p-4 transition hover:-translate-y-0.5 hover:shadow-md ${
                selectedIncidentId === incident.id ? "border-[#6b1f2a] shadow-[0_0_0_1px_rgba(107,31,42,0.18)]" : "border-[#ddd8ca]"
              }`}
              onMouseEnter={() => onSelectIncident(incident.id)}
              onClick={() => onSelectIncident(incident.id)}
            >
              <div className="mb-2 flex items-center justify-between">
                <span className={`rounded-full border px-2.5 py-1 text-xs font-bold ${severityClassMap[incident.severity]}`}>
                  {incident.severity}
                </span>
                <span className="text-xs text-[#5f5b5c]">{incident.time}</span>
              </div>
              <h3 className="font-kufi text-sm font-bold leading-6 text-[#1f1d1d]">{incident.title}</h3>
              <p className="mt-2 text-xs text-[#4b4a4a]">
                المجال: <span className="font-semibold text-[#054239]">{incident.sector}</span>
                <br />
                الموقع: <span className="font-semibold text-[#6b1f2a]">{incident.location}</span>
              </p>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

function parseIncidentRelativeMinutes(value: string): number | null {
  const normalized = value.trim();
  if (!normalized || normalized === "الآن") {
    return 0;
  }

  const minuteMatch = normalized.match(/قبل\s+(\d+)\s+دقيقة/);
  if (minuteMatch) {
    return Number.parseInt(minuteMatch[1] ?? "0", 10);
  }

  const hourMatch = normalized.match(/قبل\s+(\d+)\s+ساعة/);
  if (hourMatch) {
    return Number.parseInt(hourMatch[1] ?? "0", 10) * 60;
  }

  const dayMatch = normalized.match(/قبل\s+(\d+)\s+يوم/);
  if (dayMatch) {
    return Number.parseInt(dayMatch[1] ?? "0", 10) * 24 * 60;
  }

  return null;
}

function matchesTimeFilter(relativeLabel: string, filter: IncidentTimeFilter): boolean {
  if (filter === "all") {
    return true;
  }

  const minutes = parseIncidentRelativeMinutes(relativeLabel);
  if (minutes === null) {
    return true;
  }

  if (filter === "15m") {
    return minutes <= 15;
  }

  if (filter === "1h") {
    return minutes <= 60;
  }

  if (filter === "6h") {
    return minutes <= 6 * 60;
  }

  return minutes <= 24 * 60;
}
