"use client";

import { Clock, X } from "lucide-react";
import { useSearchHistory } from "@/lib/hooks/useSearchHistory";

interface SearchHistoryPanelProps {
  onSelectQuery: (query: string) => void;
  onClose: () => void;
}

export function SearchHistoryPanel({
  onSelectQuery,
  onClose
}: SearchHistoryPanelProps) {
  const { history, clearHistory, removeFromHistory } = useSearchHistory();

  if (history.length === 0) {
    return (
      <div className="rounded-lg border border-[#d4ccb8] bg-white p-6 text-center">
        <Clock className="mx-auto h-8 w-8 text-[#c4beb0] mb-2" />
        <p className="text-sm text-[#6a6465]">لا توجد عمليات بحث سابقة</p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-[#d4ccb8] bg-white overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#e3ddcf] px-4 py-3">
        <div className="flex items-center gap-2">
          <Clock className="h-4 w-4 text-[#6b1f2a]" />
          <h3 className="font-semibold text-[#1f1f1f]">عمليات البحث السابقة</h3>
        </div>
        {history.length > 0 && (
          <button
            onClick={clearHistory}
            className="text-xs text-[#6a6465] hover:text-[#6b1f2a] transition"
          >
            حذف الكل
          </button>
        )}
      </div>

      {/* History List */}
      <div className="divide-y divide-[#e3ddcf] max-h-96 overflow-y-auto">
        {history.map((item, index) => (
          <div
            key={index}
            className="w-full px-4 py-3 flex items-center justify-between gap-2 group hover:bg-[#fbfaf6] transition"
          >
            <button
              onClick={() => {
                onSelectQuery(item.query);
                onClose();
              }}
              className="flex-1 min-w-0 text-left"
            >
              <p className="font-medium text-[#1f1f1f] truncate">
                {item.query}
              </p>
              <div className="flex gap-2 mt-1 text-xs text-[#6a6465]">
                <span>{item.resultCount} نتيجة</span>
                <span>•</span>
                <span>{item.formattedScore} تطابق</span>
                <span>•</span>
                <span>{item.formattedTime}</span>
              </div>
            </button>

            <button
              onClick={() => removeFromHistory(item.query)}
              className="ml-2 rounded p-1 hover:bg-[#e3ddcf] transition opacity-0 group-hover:opacity-100"
              aria-label="حذف من السجل"
            >
              <X className="h-3.5 w-3.5 text-[#6a6465]" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
