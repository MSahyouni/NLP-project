"use client";

import { Radio, AlertTriangle, AlertCircle, Info } from "lucide-react";
import { Incident } from "@/components/dashboard-types";

type Props = {
  incidents: Incident[];
  selectedIncidentId: string;
  onSelectIncident: (incidentId: string) => void;
  prioritizeByRisk?: boolean;
};

export function LiveEventTicker({ 
  incidents, 
  selectedIncidentId, 
  onSelectIncident,
  prioritizeByRisk = true 
}: Props) {
  if (incidents.length === 0) {
    return null;
  }

  // Smart prioritization: قائمة بالحوادث مرتبة حسب الحدة
  const prioritizedIncidents = prioritizeByRisk
    ? [...incidents].sort((a, b) => {
        const severityOrder: Record<Incident["severity"], number> = {
          "حرج": 0,
          "مرتفع": 1,
          "متوسط": 2
        };
        return severityOrder[a.severity] - severityOrder[b.severity];
      })
    : incidents;

  const getSeverityIcon = (severity: Incident["severity"]) => {
    switch (severity) {
      case "حرج":
        return <AlertTriangle className="h-3.5 w-3.5" />;
      case "مرتفع":
        return <AlertCircle className="h-3.5 w-3.5" />;
      case "متوسط":
        return <Info className="h-3.5 w-3.5" />;
    }
  };

  const getSeverityStyles = (severity: Incident["severity"]) => {
    switch (severity) {
      case "حرج":
        return "border-[#6b1f2a] bg-[#6b1f2a] text-white";
      case "مرتفع":
        return "border-[#054239] bg-[#054239]/10 text-[#054239]";
      case "متوسط":
        return "border-[#b9a779] bg-[#b9a779]/10 text-[#b9a779]";
    }
  };

  const trackItems = [...prioritizedIncidents, ...prioritizedIncidents];

  return (
    <section className="panel-rise mb-4 overflow-hidden rounded-2xl border border-white/40 bg-white/65 shadow-panel backdrop-blur">
      <div className="flex items-center gap-3 border-b border-[#e3ddcf] px-4 py-3">
        <span className="inline-flex items-center gap-2 rounded-full border border-[#d7c49d] bg-[#fff8ea] px-2.5 py-1 text-xs font-bold text-[#6b1f2a]">
          <Radio className="h-3.5 w-3.5" />
          بث الإشارات
        </span>
        <p className="text-xs text-[#5f5b5c]">موجز متحرك بأولويات ذكية للحوادث - الحرجة أولاً، ويمكن النقر على أي عنصر للتركيز عليه.</p>
      </div>

      <div className="ticker-shell py-3">
        <div className="ticker-track">
          {trackItems.map((incident, index) => {
            const active = incident.id === selectedIncidentId;
            const severityColor = getSeverityStyles(incident.severity);
            return (
              <button
                key={`${incident.id}-${index}`}
                type="button"
                onClick={() => onSelectIncident(incident.id)}
                className={`mx-2 inline-flex min-w-max items-center gap-2 rounded-full border px-3 py-2 text-xs font-semibold transition ${
                  active 
                    ? "border-[#6b1f2a] bg-[#6b1f2a] text-white" 
                    : severityColor + " hover:opacity-80"
                }`}
              >
                {getSeverityIcon(incident.severity)}
                <span>{incident.title}</span>
                <span className={`rounded-full px-2 py-0.5 ${
                  active 
                    ? "bg-white/15 text-white" 
                    : "bg-opacity-20"
                }`}>
                  {incident.time}
                </span>
                <span className="hidden sm:inline opacity-70">{incident.location}</span>
              </button>
            );
          })}
        </div>
      </div>

      {prioritizeByRisk && (
        <div className="px-4 py-2 bg-[#fbfaf6] text-xs text-[#6a6465] border-t border-[#e3ddcf] flex items-center gap-2">
          <span className="inline-block w-2 h-2 rounded-full bg-[#6b1f2a]"></span>
          <span>الحوادث مرتبة بحسب الأولوية: حرج &gt; مرتفع &gt; متوسط</span>
        </div>
      )}
    </section>
  );
}