"use client";

import { useMemo } from "react";
import { PieChart } from "lucide-react";
import { Incident } from "@/components/dashboard-types";

type Props = {
  incidents: Incident[];
};

interface SectorTrend {
  sector: string;
  count: number;
  percentage: number;
  critical: number;
  high: number;
  medium: number;
  color: string;
}

export function SectorTrendsPanel({ incidents }: Props) {
  const sectorTrends = useMemo(() => {
    const sectorMap = new Map<
      string,
      { count: number; critical: number; high: number; medium: number }
    >();

    incidents.forEach((incident) => {
      if (!sectorMap.has(incident.sector)) {
        sectorMap.set(incident.sector, {
          count: 0,
          critical: 0,
          high: 0,
          medium: 0
        });
      }

      const sector = sectorMap.get(incident.sector)!;
      sector.count++;

      if (incident.severity === "حرج") sector.critical++;
      else if (incident.severity === "مرتفع") sector.high++;
      else sector.medium++;
    });

    const total = incidents.length;
    const severityColors: Record<string, string> = {
      "حرج": "#6b1f2a",
      "مرتفع": "#054239",
      "متوسط": "#b9a779"
    };

    return Array.from(sectorMap.entries())
      .map(([sector, data]) => ({
        sector,
        ...data,
        percentage: total > 0 ? (data.count / total) * 100 : 0,
        color: data.critical > 0 ? severityColors["حرج"] : data.high > 0 ? severityColors["مرتفع"] : severityColors["متوسط"]
      } as SectorTrend))
      .sort((a, b) => b.count - a.count);
  }, [incidents]);

  if (incidents.length === 0 || sectorTrends.length === 0) {
    return null;
  }

  const topSector = sectorTrends[0];
  const criticalCount = sectorTrends.reduce((sum, s) => sum + s.critical, 0);

  return (
    <section className="rounded-3xl border border-white/40 bg-white/70 p-5 shadow-panel backdrop-blur md:p-6">
      <div className="mb-4 flex items-center gap-2">
        <PieChart className="h-5 w-5 text-[#054239]" />
        <h2 className="font-kufi text-lg font-bold text-[#002623] md:text-xl">
          اتجاهات القطاعات
        </h2>
      </div>

      <div className="grid grid-cols-2 gap-3 mb-4 md:grid-cols-4">
        <div className="rounded-xl border border-[#d4ccb8] bg-[#fbfaf6] p-3">
          <p className="text-xs text-[#6a6465]">إجمالي القطاعات</p>
          <p className="text-xl font-bold text-[#1f1f1f]">{sectorTrends.length}</p>
        </div>
        <div className="rounded-xl border border-[#d4ccb8] bg-[#fbfaf6] p-3">
          <p className="text-xs text-[#6a6465]">إجمالي الحوادث</p>
          <p className="text-xl font-bold text-[#1f1f1f]">{incidents.length}</p>
        </div>
        <div className="rounded-xl border border-red-200 bg-red-50 p-3">
          <p className="text-xs text-red-600">حرجة</p>
          <p className="text-xl font-bold text-red-700">{criticalCount}</p>
        </div>
        <div className="rounded-xl border border-[#ddd4bd] bg-[#fbfaf6] p-3">
          <p className="text-xs text-[#6a6465]">الأكثر نشاطاً</p>
          <p className="text-sm font-bold text-[#1f1f1f] truncate">{topSector.sector}</p>
        </div>
      </div>

      <div className="space-y-2">
        {sectorTrends.slice(0, 5).map((trend) => (
          <div key={trend.sector} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-[#1f1f1f]">{trend.sector}</span>
              <span className="text-[#6a6465]">
                {trend.count} حادثة ({trend.percentage.toFixed(1)}%)
              </span>
            </div>

            <div className="flex gap-1 h-6 rounded-lg overflow-hidden bg-[#e3ddcf]">
              {trend.critical > 0 && (
                <div
                  className="flex items-center justify-center bg-[#6b1f2a] text-white text-xs font-bold"
                  style={{ width: `${(trend.critical / trend.count) * 100}%` }}
                  title={`حرج: ${trend.critical}`}
                >
                  {trend.critical > 0 && trend.count > 2 && `${trend.critical}`}
                </div>
              )}
              {trend.high > 0 && (
                <div
                  className="flex items-center justify-center bg-[#054239] text-white text-xs font-bold"
                  style={{ width: `${(trend.high / trend.count) * 100}%` }}
                  title={`مرتفع: ${trend.high}`}
                >
                  {trend.high > 0 && trend.count > 3 && `${trend.high}`}
                </div>
              )}
              {trend.medium > 0 && (
                <div
                  className="flex items-center justify-center bg-[#b9a779] text-white text-xs font-bold"
                  style={{ width: `${(trend.medium / trend.count) * 100}%` }}
                  title={`متوسط: ${trend.medium}`}
                >
                  {trend.medium > 0 && trend.count > 3 && `${trend.medium}`}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {sectorTrends.length > 5 && (
        <p className="mt-3 text-xs text-[#6a6465] text-center">
          و {sectorTrends.length - 5} قطاعات أخرى...
        </p>
      )}
    </section>
  );
}
