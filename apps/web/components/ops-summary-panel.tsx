"use client";

import { Activity, AlertOctagon, Radar, ShieldCheck } from "lucide-react";

type Props = {
  healthySources: number;
  totalSources: number;
  criticalIncidents: number;
  topRisk: { title: string; score: number } | null;
  freshestIncidentTime: string;
};

export function OpsSummaryPanel({ healthySources, totalSources, criticalIncidents, topRisk, freshestIncidentTime }: Props) {
  const cards = [
    {
      label: "المصادر الجاهزة",
      value: `${healthySources}/${totalSources}`,
      hint: healthySources === totalSources ? "التغذية مستقرة" : "هناك مسارات جزئية",
      icon: ShieldCheck,
      tone: "text-[#175b34] bg-[#edf8f1] border-[#b7d7c4]"
    },
    {
      label: "الحوادث الحرجة",
      value: criticalIncidents.toLocaleString("en-US"),
      hint: criticalIncidents > 0 ? "تحتاج متابعة مباشرة" : "لا تصعيد حرج الآن",
      icon: AlertOctagon,
      tone: "text-[#8c2f3a] bg-[#fff1f4] border-[#e1b7bf]"
    },
    {
      label: "أعلى مخاطرة",
      value: topRisk ? `${topRisk.title}` : "غير متاح",
      hint: topRisk ? `Score ${topRisk.score}` : "بانتظار بيانات",
      icon: Radar,
      tone: "text-[#6b1f2a] bg-[#fff8ea] border-[#d7c49d]"
    },
    {
      label: "أحدث إشارة",
      value: freshestIncidentTime,
      hint: "آخر وقت ظهر في موجز الحوادث",
      icon: Activity,
      tone: "text-[#054239] bg-[#eef5f2] border-[#bfd7d0]"
    }
  ];

  return (
    <section className="panel-rise mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <article key={card.label} className="rounded-2xl border border-white/40 bg-white/70 p-4 shadow-panel backdrop-blur">
            <div className="mb-3 flex items-center justify-between">
              <span className={`inline-flex h-10 w-10 items-center justify-center rounded-xl border ${card.tone}`}>
                <Icon className="h-5 w-5" />
              </span>
              <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#7d7568]">Ops</span>
            </div>
            <p className="text-xs text-[#6a6465]">{card.label}</p>
            <h3 className="mt-1 font-kufi text-base font-bold text-[#1f1d1d]">{card.value}</h3>
            <p className="mt-1 text-xs text-[#5f5b5c]">{card.hint}</p>
          </article>
        );
      })}
    </section>
  );
}