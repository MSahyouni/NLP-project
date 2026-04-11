
"use client";

import { useSearchHistory } from "@/lib/hooks/useSearchHistory";
import { searchAnalytics } from "@/lib/search/search-analytics";
import {
  SearchFilters as SearchFiltersType,
  SearchFilters
} from "@/components/search-filters";
import { SearchHistoryPanel } from "@/components/search-history-panel";

import { useEffect, useMemo, useRef, useState } from "react";
import { Search, X, Loader, AlertTriangle, MapPin, Lightbulb } from "lucide-react";
import { useSearch } from "@/lib/hooks/useSearch";
import { Incident } from "@/components/dashboard-types";
import { groupSearchResults, SearchResult } from "@/lib/search/search-engine";

interface SearchModalProps {
  incidents: Incident[];
  isOpen: boolean;
  onClose: () => void;
  onSelectResult?: (result: SearchResult) => void;
}

/**
 * Global search modal with keyboard support
 */
export function SearchModal({
  incidents,
  isOpen,
  onClose,
  onSelectResult
}: SearchModalProps) {
  const { query, setQuery, results, isSearching, clearSearch } =
    useSearch(incidents);

  const [filters, setFilters] = useState<SearchFiltersType>({});
  const [showHistory, setShowHistory] = useState(false);

  const { addToHistory } = useSearchHistory();
  const searchInputRef = useRef<HTMLInputElement>(null);
  const modalRef = useRef<HTMLDivElement>(null);
  const lastRecordedSearchRef = useRef<string>("");

  const filteredResults = useMemo(() => {
    return results.filter((result) => {
      if (filters.severity && result.metadata.severity !== filters.severity) {
        return false;
      }
      if (filters.type && result.type !== filters.type) {
        return false;
      }
      if (
        filters.location &&
        !result.metadata.location?.toLowerCase().includes(filters.location.toLowerCase())
      ) {
        return false;
      }

      if (filters.dateFrom || filters.dateTo) {
        const resultTime = result.metadata.timestamp
          ? new Date(result.metadata.timestamp).getTime()
          : NaN;

        if (!Number.isNaN(resultTime)) {
          if (filters.dateFrom && resultTime < filters.dateFrom.getTime()) {
            return false;
          }
          if (filters.dateTo && resultTime > filters.dateTo.getTime()) {
            return false;
          }
        }
      }

      return true;
    });
  }, [results, filters]);

  const groupedFilteredResults = useMemo(() => {
    return groupSearchResults(filteredResults) as Record<string, SearchResult[]>;
  }, [filteredResults]);

  useEffect(() => {
    if (isSearching || query.trim().length < 2) {
      return;
    }

    const signature = `${query.trim()}::${results.map((r) => r.id).join("|")}`;
    if (lastRecordedSearchRef.current === signature) {
      return;
    }

    const avgScore =
      results.length > 0
        ? results.reduce((sum, r) => sum + r.score, 0) / results.length
        : 0;

    const resultTypes = results.reduce<Record<string, number>>((acc, result) => {
      acc[result.type] = (acc[result.type] || 0) + 1;
      return acc;
    }, {});

    searchAnalytics.recordSearch(query, results.length, avgScore, resultTypes, 0);
    lastRecordedSearchRef.current = signature;
  }, [isSearching, query, results]);

  // Auto-focus input when modal opens
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => {
        searchInputRef.current?.focus();
      }, 100);
    }
  }, [isOpen]);

  // Close modal on Escape
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };

    if (isOpen) {
      window.addEventListener("keydown", handleEscape);
      return () => {
        window.removeEventListener("keydown", handleEscape);
      };
    }
  }, [isOpen, onClose]);

  // Close modal when clicking outside
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (
        modalRef.current &&
        !modalRef.current.contains(e.target as Node)
      ) {
        onClose();
      }
    };

    if (isOpen) {
      window.addEventListener("mousedown", handleClickOutside);
      return () => {
        window.removeEventListener("mousedown", handleClickOutside);
      };
    }
  }, [isOpen, onClose]);

  const handleSelectResult = (result: SearchResult) => {
    // Record analytics
    searchAnalytics.recordSelection(result.id, result.type, 0);

    // Add to history
    addToHistory(query, results);

    onSelectResult?.(result);
    onClose();
  };


  const getSeverityColor = (severity?: string) => {
    switch (severity) {
      case "حرج":
        return "bg-red-100 text-red-700 border-red-200";
      case "مرتفع":
        return "bg-green-100 text-green-700 border-green-200";
      case "متوسط":
        return "bg-yellow-100 text-yellow-700 border-yellow-200";
      default:
        return "bg-gray-100 text-gray-700 border-gray-200";
    }
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case "incident":
        return <AlertTriangle className="h-4 w-4" />;
      case "location":
        return <MapPin className="h-4 w-4" />;
      case "sector":
        return <Lightbulb className="h-4 w-4" />;
      default:
        return <Search className="h-4 w-4" />;
    }
  };

  const getTypeLabel = (type: string) => {
    const labels: Record<string, string> = {
      incident: "حادثة",
      event: "حدث",
      alert: "تنبيه",
      sector: "قطاع",
      location: "موقع"
    };
    return labels[type] || type;
  };

  if (!isOpen) {
    return null;
  }

  return (
    <div data-testid="search-modal" className="fixed inset-0 z-50 flex items-start justify-center bg-black/30 backdrop-blur-sm pt-20">
      <div
        ref={modalRef}
        className="w-full max-w-2xl rounded-2xl border border-[#d4ccb8] bg-white shadow-2xl"
      >
        {/* Search Input */}
        <div className="flex items-center gap-3 border-b border-[#e3ddcf] px-4 py-3">
          <Search className="h-5 w-5 text-[#6a6465]" />
          <input
            ref={searchInputRef}
            data-testid="search-input"
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="ابحث عن الحوادث والأحداث... (Ctrl+K)"
            className="flex-1 border-none bg-transparent text-base outline-none text-[#1f1f1f] placeholder-[#a9a6a2]"
          />
          {query && (
            <button
              onClick={() => clearSearch()}
              className="rounded-lg p-1 hover:bg-[#f0e5d3] transition"
            >
              <X className="h-4 w-4 text-[#6a6465]" />
            </button>
          )}
          <button
            onClick={() => setShowHistory((prev) => !prev)}
            className={`rounded-lg border px-2 py-1 text-xs font-semibold transition ${
              showHistory
                ? "border-[#6b1f2a] bg-[#6b1f2a] text-white"
                : "border-[#d4ccb8] bg-white text-[#6a6465] hover:bg-[#f0e5d3]"
            }`}
          >
            السجل
          </button>
          <SearchFilters
            filters={filters}
            onFiltersChange={setFilters}
            onClear={() => setFilters({})}
          />
        </div>

        {/* Results */}
        <div className="max-h-96 overflow-y-auto">
          {isSearching && (
            <div className="flex items-center justify-center gap-2 p-6">
              <Loader className="h-5 w-5 animate-spin text-[#6b1f2a]" />
              <span className="text-sm text-[#6a6465]">جاري البحث...</span>
            </div>
          )}

          {!isSearching && query.trim() && Object.keys(groupedFilteredResults).length === 0 && (
            <div className="p-6 text-center">
              <p className="text-sm text-[#6a6465]">
                لم يتم العثور على نتائج لـ &quot;{query}&quot;
              </p>
            </div>
          )}

          {!isSearching && query.trim() && Object.entries(groupedFilteredResults).map(([type, items]) => (
            <div key={type} className="border-t border-[#e3ddcf]">
              {/* Group Header */}
              <div className="sticky top-0 bg-[#fbfaf6] px-4 py-2">
                <p className="text-xs font-semibold text-[#6a6465] uppercase">
                  {getTypeLabel(type)} ({items.length})
                </p>
              </div>

              {/* Group Items */}
              {items.map((result) => (
                <button
                  key={result.id}
                  onClick={() => handleSelectResult(result)}
                  className="w-full border-b border-[#ebe5d7] px-4 py-3 text-left hover:bg-[#fbfaf6] transition"
                >
                  <div className="flex items-start gap-3">
                    {/* Icon */}
                    <div className="mt-1 text-[#6b1f2a]">
                      {getTypeIcon(result.type)}
                    </div>

                    {/* Content */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <p className="font-semibold text-[#1f1f1f] truncate">
                          {result.title}
                        </p>
                        {result.metadata.severity && (
                          <span
                            className={`inline-flex items-center rounded-full px-2 py-1 text-xs font-semibold border ${getSeverityColor(
                              result.metadata.severity
                            )}`}
                          >
                            {result.metadata.severity}
                          </span>
                        )}
                      </div>

                      {result.subtitle && (
                        <p className="text-xs text-[#6a6465] mt-1">
                          {result.subtitle}
                        </p>
                      )}

                      {result.description && (
                        <p className="text-xs text-[#8a8682] mt-1">
                          {result.description}
                        </p>
                      )}

                      {/* Metadata */}
                      {(result.metadata.location || result.metadata.timestamp) && (
                        <div className="flex items-center gap-2 mt-2 text-xs text-[#6a6465]">
                          {result.metadata.location && (
                            <span className="inline-flex items-center gap-1">
                              <MapPin className="h-3 w-3" />
                              {result.metadata.location}
                            </span>
                          )}
                          {result.metadata.timestamp && (
                            <span>{result.metadata.timestamp}</span>
                          )}
                        </div>
                      )}
                    </div>

                    {/* Score */}
                    <div className="text-right">
                      <div className="text-xs font-semibold text-[#6b1f2a]">
                        {Math.round(result.score)}%
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          ))}

          {!isSearching && !query.trim() && showHistory && (
            <div className="p-3">
              <SearchHistoryPanel
                onSelectQuery={(selectedQuery) => {
                  setQuery(selectedQuery);
                  setShowHistory(false);
                }}
                onClose={() => setShowHistory(false)}
              />
            </div>
          )}

          {!query.trim() && !showHistory && (
            <div className="p-6 text-center">
              <div className="inline-flex items-center justify-center h-12 w-12 rounded-full bg-[#fbfaf6] mb-3">
                <Search className="h-6 w-6 text-[#6a6465]" />
              </div>
              <p className="text-sm font-semibold text-[#1f1f1f] mb-1">
                ابدأ البحث
              </p>
              <p className="text-xs text-[#6a6465]">
                اكتب لتبحث عن حوادث وأحداث...
              </p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="border-t border-[#e3ddcf] px-4 py-2 bg-[#fbfaf6] text-xs text-[#6a6465] flex items-center justify-between">
          <div className="flex gap-4">
            <span>
              <kbd className="rounded border border-[#d4ccb8] bg-white px-2 py-1 text-[10px] font-semibold">
                ↑↓
              </kbd>{" "}
              للتنقل
            </span>
            <span>
              <kbd className="rounded border border-[#d4ccb8] bg-white px-2 py-1 text-[10px] font-semibold">
                Enter
              </kbd>{" "}
              للاختيار
            </span>
            <span>
              <kbd className="rounded border border-[#d4ccb8] bg-white px-2 py-1 text-[10px] font-semibold">
                Esc
              </kbd>{" "}
              لإغلاق
            </span>
          </div>
          <span className="text-right">
            {filteredResults.length} نتيجة
          </span>
        </div>
      </div>
    </div>
  );
}
