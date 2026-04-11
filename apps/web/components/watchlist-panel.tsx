"use client";

import { useEffect, useState } from "react";
import { Trash2, Star, Clock, AlertTriangle } from "lucide-react";
import { Incident } from "@/components/dashboard-types";

type WatchlistItem = Incident & {
  pinnedAt: string;
  priority: number;
};

type Props = {
  incidents: Incident[];
  selectedIncidentId: string;
  onSelectIncident: (incidentId: string) => void;
};

export function WatchlistPanel({ incidents, selectedIncidentId, onSelectIncident }: Props) {
  const [watchlist, setWatchlist] = useState<WatchlistItem[]>([]);

  // Load watchlist from localStorage  
  useEffect(() => {
    const stored = localStorage.getItem("incident-watchlist");
    if (stored) {
      try {
        setWatchlist(JSON.parse(stored));
      } catch (e) {
        console.error("Failed to load watchlist", e);
      }
    }
  }, []);

  // Save watchlist to localStorage
  useEffect(() => {
    localStorage.setItem("incident-watchlist", JSON.stringify(watchlist));
  }, [watchlist]);

  const addToWatchlist = (incident: Incident): void => {
    if (!watchlist.some(item => item.id === incident.id)) {
      const watchlistItem: WatchlistItem = {
        ...incident,
        pinnedAt: new Date().toISOString(),
        priority: incident.severity === "حرج" ? 1 : incident.severity === "مرتفع" ? 2 : 3
      };
      setWatchlist([...watchlist, watchlistItem].sort((a, b) => a.priority - b.priority));
    }
  };

  const removeFromWatchlist = (incidentId: string) => {
    setWatchlist(watchlist.filter(item => item.id !== incidentId));
  };

  const isInWatchlist = (incidentId: string) => watchlist.some(item => item.id === incidentId);

  const activeIncidentInWatchlist = incidents.find(inc => inc.id === selectedIncidentId);

  return (
    <section className="rounded-3xl border border-white/40 bg-white/70 p-5 shadow-panel backdrop-blur md:p-6">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Star className="h-5 w-5 text-[#6b1f2a]" />
          <h2 className="font-kufi text-lg font-bold text-[#002623] md:text-xl">
            قائمة المراقبة
          </h2>
          <span className="rounded-full bg-[#6b1f2a]/10 px-2.5 py-1 text-xs font-semibold text-[#6b1f2a]">
            {watchlist.length}
          </span>
        </div>
        <button
          onClick={() =>
            activeIncidentInWatchlist &&
            (isInWatchlist(activeIncidentInWatchlist.id)
              ? removeFromWatchlist(activeIncidentInWatchlist.id)
              : addToWatchlist(activeIncidentInWatchlist))
          }
          disabled={!activeIncidentInWatchlist}
          className={`rounded-lg px-3 py-1.5 text-sm font-semibold transition ${
            isInWatchlist(selectedIncidentId)
              ? "bg-[#6b1f2a] text-white"
              : "border border-[#d4ccb8] bg-white text-[#6b1f2a] hover:bg-[#ebe5d7]"
          } disabled:opacity-50`}
        >
          {isInWatchlist(selectedIncidentId) ? "مضافة" : "إضافة"}
        </button>
      </div>

      {watchlist.length === 0 ? (
        <div className="text-center py-6">
          <Clock className="mx-auto h-8 w-8 text-[#d4ccb8] mb-2" />
          <p className="text-sm text-[#6a6465]">لم تضف أي حوادث للمراقبة بعد</p>
        </div>
      ) : (
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {watchlist.map((item) => (
            <button
              key={item.id}
              onClick={() => onSelectIncident(item.id)}
              className={`w-full text-left rounded-2xl border p-3 transition ${
                item.id === selectedIncidentId
                  ? "border-[#6b1f2a] bg-[#6b1f2a]/5"
                  : "border-[#ddd4bd] hover:bg-[#fbfaf6]"
              }`}
            >
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-[#6b1f2a]" />
                    <h3 className="text-sm font-semibold text-[#1f1f1f] truncate">{item.title}</h3>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-2 text-xs text-[#6a6465]">
                    <span>{item.location}</span>
                    <span>•</span>
                    <span>{item.sector}</span>
                  </div>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    removeFromWatchlist(item.id);
                  }}
                  className="ml-2 p-1 hover:bg-[#f0e5d3] rounded transition"
                >
                  <Trash2 className="h-4 w-4 text-[#6b1f2a]" />
                </button>
              </div>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
