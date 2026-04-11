"use client";

import { AlertTriangle, Flame, MapPinned, Radar, ShieldAlert, Siren, Waves } from "lucide-react";
import { GeoIncidentPoint, Incident, MetricTile, Risk } from "@/components/dashboard-types";
import { EnhancedMap } from "@/components/enhanced-map";

type Props = {
  generatedAtLabel: string;
  metrics: MetricTile[];
  risks: Risk[];
  analystNote: string;
  projectedPoints: Array<GeoIncidentPoint & { x: number; y: number }>;
  selectedIncident: Incident | null;
  selectedGeoPoints: Array<GeoIncidentPoint & { x: number; y: number }>;
  onSelectIncident: (incidentId: string) => void;
};

export function DashboardOverviewPanel({
  generatedAtLabel,
  metrics,
  risks,
  analystNote,
  projectedPoints,
  selectedIncident,
  selectedGeoPoints,
  onSelectIncident
}: Props) {
  return (
    <>
      <header className="panel-rise mb-8 rounded-3xl border border-white/40 bg-white/70 p-5 shadow-glow backdrop-blur md:p-7">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="mb-2 inline-flex items-center gap-2 rounded-full border border-[#b9a779] bg-[#f8f6ef] px-4 py-1 text-xs font-bold text-[#6b1f2a]">
              Basir Live Board
              <ArrowUpRightIcon />
            </p>
            <h1 data-testid="dashboard-title" className="font-kufi text-2xl font-bold tracking-tight text-[#002623] md:text-4xl">
              غرفة متابعة الإشارات الحرجة
            </h1>
            <p className="mt-2 max-w-2xl text-sm text-[#3d3a3b] md:text-base">
              لوحة تشغيل مبنية للمتابعة السريعة: مؤشرات مخاطرة، موجز أحداث، وتدفق زمني
              يدعم قرار التحليل خلال دقائق.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3 text-sm md:min-w-[360px]">
            {metrics.map((metric) => (
              <StatusTile key={metric.label} label={metric.label} value={metric.value} icon={metric.icon} />
            ))}
          </div>
        </div>
      </header>

      <section className="panel-rise panel-rise-delay-1 grid gap-5 lg:grid-cols-[1.35fr_0.65fr]">
        <article className="rounded-3xl border border-white/40 bg-white/70 p-5 shadow-panel backdrop-blur md:p-6">
          <EnhancedMap
            projectedPoints={projectedPoints}
            selectedGeoPoints={selectedGeoPoints}
            onSelectIncident={onSelectIncident}
            generatedAtLabel={generatedAtLabel}
          />

          <div className="mt-4 grid gap-4 rounded-2xl border border-[#dfd7c4] bg-[#fbfaf6] p-4 lg:grid-cols-[1fr_0.75fr]">
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-[0.18em] text-[#6b1f2a]">Selected Incident</p>
              <h3 className="font-kufi text-lg font-bold text-[#1f1d1d]">{selectedIncident?.title ?? "لا يوجد حدث محدد"}</h3>
              <p className="mt-2 text-sm leading-7 text-[#494545]">
                {selectedIncident
                  ? `القطاع ${selectedIncident.sector} يتحرك حاليًا في ${selectedIncident.location} مع مستوى ${selectedIncident.severity}. تم إسقاط الإشارة على الخريطة انطلاقًا من موقع الحدث المتاح في الباكند.`
                  : "بانتظار وصول بيانات أحداث قابلة للتحديد على الخريطة."}
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-1">
              <MiniInsight label="الموقع" value={selectedIncident?.location ?? "غير محدد"} icon={<MapPinned className="h-4 w-4" />} />
              <MiniInsight label="الزمن" value={selectedIncident?.time ?? "الآن"} icon={<Waves className="h-4 w-4" />} />
              <MiniInsight label="الحالة" value={selectedIncident?.severity ?? "متوسط"} icon={<Siren className="h-4 w-4" />} />
            </div>
          </div>
        </article>

        <aside className="rounded-3xl border border-white/40 bg-white/70 p-5 shadow-panel backdrop-blur md:p-6">
          <h2 className="font-kufi text-lg font-bold text-[#002623] md:text-xl">مصفوفة المخاطر</h2>
          <p className="mt-1 text-sm text-[#3d3a3b]">ترتيب المجالات حسب تقاطع الشدة مع التكرار خلال آخر 24 ساعة.</p>

          <div className="mt-4 space-y-3">
            {risks.map((risk) => (
              <RiskRow key={risk.title} title={risk.title} score={risk.score} level={risk.level} />
            ))}
          </div>

          <div className="mt-5 rounded-2xl border border-[#d6cfb8] bg-[#f8f6ef] p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-[#6b1f2a]">ملحوظة تحليلية</p>
            <p className="mt-2 text-sm leading-6 text-[#2b2a2a]">{analystNote}</p>
          </div>
        </aside>
      </section>
    </>
  );
}

function ArrowUpRightIcon() {
  return <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2"><path d="M7 17L17 7" /><path d="M9 7h8v8" /></svg>;
}

type StatusTileProps = {
  label: string;
  value: string;
  icon: MetricTile["icon"];
};

function StatusTile({ label, value, icon }: StatusTileProps) {
  const Icon = metricIconMap[icon];

  return (
    <div className="rounded-2xl border border-[#d5cfbc] bg-[#faf8f2] p-3">
      <p className="mb-1 flex items-center gap-2 text-xs text-[#5d5858]">
        <Icon className="h-4 w-4" />
        {label}
      </p>
      <p className="font-kufi text-base font-bold text-[#002623]">{value}</p>
    </div>
  );
}

function MiniInsight({ label, value, icon }: { label: string; value: string; icon: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-[#ddd4bd] bg-white p-3">
      <p className="mb-1 flex items-center gap-2 text-xs text-[#6a6465]">{icon}{label}</p>
      <p className="font-kufi text-sm font-bold text-[#002623]">{value}</p>
    </div>
  );
}

type RiskRowProps = {
  title: string;
  score: number;
  level: "critical" | "high" | "medium";
};

function RiskRow({ title, score, level }: RiskRowProps) {
  const barColor = {
    critical: "bg-[#6b1f2a]",
    high: "bg-[#988561]",
    medium: "bg-[#428177]"
  }[level];

  return (
    <div className="rounded-xl border border-[#dfd9c8] bg-[#fbfaf6] p-3">
      <div className="mb-2 flex items-center justify-between text-sm">
        <span className="font-kufi font-semibold text-[#1f1f1f]">{title}</span>
        <span className="font-bold text-[#4a151e]">{score}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-[#ece7d9]">
        <div className={`${barColor} h-full rounded-full`} style={{ width: `${score}%` }} />
      </div>
    </div>
  );
}

const metricIconMap = {
  api: ShieldAlert,
  alert: AlertTriangle,
  events: Radar,
  critical: Flame
} satisfies Record<MetricTile["icon"], typeof ShieldAlert>;
