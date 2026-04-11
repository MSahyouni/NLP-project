"use client";

import { Calendar, Filter } from "lucide-react";
import { useState, useCallback } from "react";

export interface SearchFilters {
  dateFrom?: Date;
  dateTo?: Date;
  severity?: "حرج" | "مرتفع" | "متوسط" | "منخفض";
  type?: "incident" | "event" | "alert" | "sector" | "location";
  location?: string;
  sector?: string;
}

interface SearchFiltersProps {
  filters: SearchFilters;
  onFiltersChange: (filters: SearchFilters) => void;
  onClear: () => void;
}

export function SearchFilters({
  filters,
  onFiltersChange,
  onClear
}: SearchFiltersProps) {
  const [isOpen, setIsOpen] = useState(false);

  const handleSeverityChange = useCallback(
    (severity: SearchFilters["severity"]) => {
      onFiltersChange({
        ...filters,
        severity: filters.severity === severity ? undefined : severity
      });
    },
    [filters, onFiltersChange]
  );

  const handleTypeChange = useCallback(
    (type: SearchFilters["type"]) => {
      onFiltersChange({
        ...filters,
        type: filters.type === type ? undefined : type
      });
    },
    [filters, onFiltersChange]
  );

  const handleLocationChange = useCallback(
    (location: string) => {
      onFiltersChange({
        ...filters,
        location: location || undefined
      });
    },
    [filters, onFiltersChange]
  );

  const handleDateFromChange = useCallback(
    (dateFrom: string) => {
      onFiltersChange({
        ...filters,
        dateFrom: dateFrom ? new Date(dateFrom) : undefined
      });
    },
    [filters, onFiltersChange]
  );

  const handleDateToChange = useCallback(
    (dateTo: string) => {
      onFiltersChange({
        ...filters,
        dateTo: dateTo ? new Date(dateTo) : undefined
      });
    },
    [filters, onFiltersChange]
  );

  const hasActiveFilters =
    filters.severity ||
    filters.type ||
    filters.location ||
    filters.dateFrom ||
    filters.dateTo;

  return (
    <div className="relative">
      {/* Filter Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-sm transition ${
          isOpen
            ? "border-[#d4ccb8] bg-[#fbfaf6]"
            : hasActiveFilters
              ? "border-[#d4ccb8] bg-[#f0e5d3]"
              : "border-[#d4ccb8] bg-white hover:bg-[#f9f8f5]"
        }`}
      >
        <Filter className="h-4 w-4" />
        <span>المرشحات</span>
        {hasActiveFilters && (
          <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-red-500 text-xs text-white">
            {Object.values(filters).filter(Boolean).length}
          </span>
        )}
      </button>

      {/* Filter Dropdown */}
      {isOpen && (
        <div className="absolute right-0 top-full z-50 mt-2 w-80 rounded-lg border border-[#d4ccb8] bg-white shadow-lg">
          <div className="space-y-4 p-4">
            {/* Severity Filter */}
            <div>
              <label className="mb-2 block text-xs font-semibold uppercase text-[#6a6465]">
                الخطورة
              </label>
              <div className="flex gap-2">
                {(
                  ["حرج", "مرتفع", "متوسط", "منخفض"] as const
                ).map((severity) => (
                  <button
                    key={severity}
                    onClick={() => handleSeverityChange(severity)}
                    className={`rounded px-3 py-1 text-xs font-semibold transition ${
                      filters.severity === severity
                        ? getSeverityClass(severity, true)
                        : getSeverityClass(severity, false)
                    }`}
                  >
                    {severity}
                  </button>
                ))}
              </div>
            </div>

            {/* Type Filter */}
            <div>
              <label className="mb-2 block text-xs font-semibold uppercase text-[#6a6465]">
                النوع
              </label>
              <div className="grid grid-cols-2 gap-2">
                {(
                  ["incident", "event", "alert", "sector"] as const
                ).map((type) => (
                  <button
                    key={type}
                    onClick={() => handleTypeChange(type)}
                    className={`rounded border px-2 py-1 text-xs transition ${
                      filters.type === type
                        ? "border-[#6b1f2a] bg-[#6b1f2a] text-white"
                        : "border-[#d4ccb8] bg-white text-[#1f1f1f] hover:bg-[#fbfaf6]"
                    }`}
                  >
                    {getTypeLabel(type)}
                  </button>
                ))}
              </div>
            </div>

            {/* Location Filter */}
            <div>
              <label className="mb-2 block text-xs font-semibold uppercase text-[#6a6465]">
                الموقع
              </label>
              <input
                type="text"
                value={filters.location || ""}
                onChange={(e) => handleLocationChange(e.target.value)}
                placeholder="ابحث عن موقع..."
                className="w-full rounded border border-[#d4ccb8] bg-white px-3 py-1.5 text-sm text-[#1f1f1f] placeholder-[#c4beb0] focus:outline-none focus:ring-2 focus:ring-[#6b1f2a]/20"
              />
            </div>

            {/* Date Range Filter */}
            <div>
              <label className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase text-[#6a6465]">
                <Calendar className="h-3 w-3" />
                النطاق الزمني
              </label>
              <div className="flex gap-2">
                <input
                  type="date"
                  value={
                    filters.dateFrom
                      ? filters.dateFrom.toISOString().split("T")[0]
                      : ""
                  }
                  onChange={(e) => handleDateFromChange(e.target.value)}
                  className="flex-1 rounded border border-[#d4ccb8] bg-white px-2 py-1 text-xs text-[#1f1f1f] focus:outline-none focus:ring-2 focus:ring-[#6b1f2a]/20"
                  placeholder="من"
                />
                <input
                  type="date"
                  value={
                    filters.dateTo
                      ? filters.dateTo.toISOString().split("T")[0]
                      : ""
                  }
                  onChange={(e) => handleDateToChange(e.target.value)}
                  className="flex-1 rounded border border-[#d4ccb8] bg-white px-2 py-1 text-xs text-[#1f1f1f] focus:outline-none focus:ring-2 focus:ring-[#6b1f2a]/20"
                  placeholder="إلى"
                />
              </div>
            </div>

            {/* Actions */}
            <div className="flex gap-2 border-t border-[#e3ddcf] pt-4">
              {hasActiveFilters && (
                <button
                  onClick={() => {
                    onClear();
                    setIsOpen(false);
                  }}
                  className="flex-1 rounded border border-[#d4ccb8] bg-white px-3 py-1.5 text-xs font-semibold text-[#6a6465] transition hover:bg-[#fbfaf6]"
                >
                  حذف الكل
                </button>
              )}
              <button
                onClick={() => setIsOpen(false)}
                className="flex-1 rounded bg-[#6b1f2a] px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-[#7d1f2d]"
              >
                تطبيق
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function getSeverityClass(severity: string, isActive: boolean): string {
  if (isActive) {
    switch (severity) {
      case "حرج":
        return "bg-red-600 text-white border-red-600";
      case "مرتفع":
        return "bg-green-600 text-white border-green-600";
      case "متوسط":
        return "bg-yellow-600 text-white border-yellow-600";
      default:
        return "bg-gray-600 text-white border-gray-600";
    }
  }

  switch (severity) {
    case "حرج":
      return "bg-red-100 text-red-700 border-red-200 hover:bg-red-200";
    case "مرتفع":
      return "bg-green-100 text-green-700 border-green-200 hover:bg-green-200";
    case "متوسط":
      return "bg-yellow-100 text-yellow-700 border-yellow-200 hover:bg-yellow-200";
    default:
      return "bg-gray-100 text-gray-700 border-gray-200 hover:bg-gray-200";
  }
}

function getTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    incident: "حادثة",
    event: "حدث",
    alert: "تنبيه",
    sector: "قطاع",
    location: "موقع"
  };
  return labels[type] || type;
}
