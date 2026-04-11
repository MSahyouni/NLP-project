"use client";

import { useWebSocket } from "@/lib/hooks/useWebSocket";
import { Radio, WifiOff, AlertCircle } from "lucide-react";

interface RealtimeStatusIndicatorProps {
  className?: string;
  showLabel?: boolean;
  detailed?: boolean;
}

/**
 * Display real-time connection status
 */
export function RealTimeStatusIndicator({
  className = "",
  showLabel = true,
  detailed = true
}: RealtimeStatusIndicatorProps) {
  const { isConnected, isConnecting, error } = useWebSocket({
    autoConnect: true
  });

  if (error) {
    return (
      <div
        className={`inline-flex items-center gap-2 rounded-full px-2.5 py-1 ${className}`}
      >
        <AlertCircle className="h-4 w-4 text-red-600" />
        {showLabel && (
          <span className="text-xs font-semibold text-red-600">
            {detailed ? "خطأ في الاتصال" : "خطأ"}
          </span>
        )}
      </div>
    );
  }

  if (isConnecting) {
    return (
      <div
        className={`inline-flex items-center gap-2 rounded-full px-2.5 py-1 ${className}`}
      >
        <div className="h-2 w-2 rounded-full bg-yellow-500 animate-pulse" />
        {showLabel && (
          <span className="text-xs font-semibold text-yellow-600">
            {detailed ? "جاري الاتصال..." : "الاتصال..."}
          </span>
        )}
      </div>
    );
  }

  if (isConnected) {
    return (
      <div
        className={`inline-flex items-center gap-2 rounded-full border border-green-200 bg-green-50 px-2.5 py-1 ${className}`}
      >
        <Radio className="h-3.5 w-3.5 text-green-600" />
        {showLabel && (
          <span className="text-xs font-semibold text-green-600">
            {detailed ? "تحديثات مباشرة نشطة" : "نشط"}
          </span>
        )}
      </div>
    );
  }

  return (
    <div
      className={`inline-flex items-center gap-2 rounded-full px-2.5 py-1 ${className}`}
    >
      <WifiOff className="h-4 w-4 text-gray-400" />
      {showLabel && (
        <span className="text-xs font-semibold text-gray-500">
          {detailed ? "غير متصل" : "قطع"}
        </span>
      )}
    </div>
  );
}

/**
 * Simple dot indicator
 */
export function RealtimeDot({
  className = ""
}: { className?: string }) {
  const { isConnected, error } = useWebSocket({
    autoConnect: true
  });

  if (error) {
    return <div className={`h-2 w-2 rounded-full bg-red-500 ${className}`} />;
  }

  if (!isConnected) {
    return <div className={`h-2 w-2 rounded-full bg-gray-300 ${className}`} />;
  }

  return (
    <div className={`h-2 w-2 rounded-full bg-green-500 animate-pulse ${className}`} />
  );
}
