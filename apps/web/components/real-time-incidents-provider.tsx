"use client";

import { ReactNode } from "react";
import { useWebSocketChannel } from "@/lib/hooks/useWebSocket";
import { Incident } from "@/components/dashboard-types";

interface RealTimeIncidentsProviderProps {
  children: ReactNode;
  onIncidentsUpdate?: (incidents: Incident[]) => void;
}

/**
 * Real-time incidents provider component
 * Receives live updates from WebSocket and notifies children
 */
export function RealTimeIncidentsProvider({
  children,
  onIncidentsUpdate
}: RealTimeIncidentsProviderProps) {
  // Subscribe to real-time incidents
  const { data: realtimeIncidents, loading, error } = useWebSocketChannel<Incident[]>(
    "incidents",
    (newIncidents: Incident[]) => {
      onIncidentsUpdate?.(newIncidents);
    },
    true
  );

  if (error) {
    console.error("Real-time incidents error:", error);
  }

  return (
    <>
      {children}
      {loading && (
        <div className="fixed bottom-4 right-4 px-3 py-1.5 rounded-lg bg-yellow-100 text-yellow-700 text-xs font-semibold">
          جاري الاتصال بالتحديثات المباشرة...
        </div>
      )}
      {!loading && realtimeIncidents && (
        <div className="fixed bottom-4 right-4 px-3 py-1.5 rounded-lg bg-green-100 text-green-700 text-xs font-semibold">
          ✓ التحديثات المباشرة نشطة
        </div>
      )}
    </>
  );
}

/**
 * Hook for using real-time incidents
 */
export function useRealTimeIncidents(enabled = true) {
  const { data, loading, error } = useWebSocketChannel<Incident[]>(
    "incidents",
    () => {},
    enabled
  );

  return {
    incidents: data || [],
    isLoading: loading,
    error,
    isConnected: !loading && !error
  };
}
