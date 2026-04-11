"use client";

type DashboardTab = "overview" | "live" | "incidents";

type Props = {
  activeTab: DashboardTab;
  onSelectTab: (tab: DashboardTab) => void;
};

export function DashboardSectionTabs({ activeTab, onSelectTab }: Props) {
  return (
    <nav className="panel-rise mb-5 flex flex-wrap gap-2 rounded-2xl border border-white/40 bg-white/60 p-2 shadow-panel backdrop-blur">
      <button
        type="button"
        onClick={() => onSelectTab("overview")}
        className={`rounded-xl px-3 py-2 text-sm font-semibold transition ${
          activeTab === "overview" ? "bg-[#fff6ea] text-[#4a151e]" : "text-[#3d3a3b] hover:bg-white/70"
        }`}
      >
        نظرة عامة
      </button>
      <button
        type="button"
        onClick={() => onSelectTab("live")}
        className={`rounded-xl px-3 py-2 text-sm font-semibold transition ${
          activeTab === "live" ? "bg-[#fff6ea] text-[#4a151e]" : "text-[#3d3a3b] hover:bg-white/70"
        }`}
      >
        البث المباشر
      </button>
      <button
        type="button"
        onClick={() => onSelectTab("incidents")}
        className={`rounded-xl px-3 py-2 text-sm font-semibold transition ${
          activeTab === "incidents" ? "bg-[#fff6ea] text-[#4a151e]" : "text-[#3d3a3b] hover:bg-white/70"
        }`}
      >
        الحوادث
      </button>
    </nav>
  );
}
