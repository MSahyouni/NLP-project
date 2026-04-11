"use client";

import { useEffect, useMemo, useState } from "react";
import { BarChart3, TrendingUp, Activity, Database } from "lucide-react";
import { getDocumentStats, getManagerSummary, getSearchAnalyticsSummary } from "@/lib/api";
import type { DashboardSummary, DocumentsStats, SearchAnalyticsSummary } from "@/lib/api";

type Props = {
  manager?: DashboardSummary | unknown;
  stats?: DocumentsStats | unknown;
  searchAnalytics?: SearchAnalyticsSummary | unknown;
};

export function ExtendedAPIPanel({ manager, stats, searchAnalytics }: Props) {
  const [timeRange, setTimeRange] = useState<"1h" | "24h" | "7d">("24h");
  const [liveManagerData, setLiveManagerData] = useState<DashboardSummary | undefined>(
    manager as DashboardSummary | undefined
  );
  const [liveStatsData, setLiveStatsData] = useState<DocumentsStats | undefined>(
    stats as DocumentsStats | undefined
  );
  const [liveSearchAnalytics, setLiveSearchAnalytics] = useState<SearchAnalyticsSummary | undefined>(
    searchAnalytics as SearchAnalyticsSummary | undefined
  );
  const [isRefreshingMetrics, setIsRefreshingMetrics] = useState(false);
  const [isRefreshingAnalytics, setIsRefreshingAnalytics] = useState(false);

  const managerData = liveManagerData;
  const statsData = liveStatsData;
  const searchAnalyticsData = liveSearchAnalytics;

  useEffect(() => {
    setLiveManagerData(manager as DashboardSummary | undefined);
  }, [manager]);

  useEffect(() => {
    setLiveStatsData(stats as DocumentsStats | undefined);
  }, [stats]);

  useEffect(() => {
    setLiveSearchAnalytics(searchAnalytics as SearchAnalyticsSummary | undefined);
  }, [searchAnalytics]);

  useEffect(() => {
    let isMounted = true;
    const hours = timeRange === "1h" ? 1 : timeRange === "24h" ? 24 : 168;

    const refreshMetrics = async () => {
      setIsRefreshingMetrics(true);
      const [managerResult, statsResult] = await Promise.all([
        getManagerSummary(hours),
        getDocumentStats()
      ]);

      if (!isMounted) {
        return;
      }

      if (managerResult.ok && managerResult.data) {
        setLiveManagerData(managerResult.data);
      }

      if (statsResult.ok && statsResult.data) {
        setLiveStatsData(statsResult.data);
      }

      setIsRefreshingMetrics(false);
    };

    void refreshMetrics();
    const intervalId = window.setInterval(() => {
      void refreshMetrics();
    }, 60000);

    return () => {
      isMounted = false;
      window.clearInterval(intervalId);
    };
  }, [timeRange]);

  useEffect(() => {
    let isMounted = true;

    const hours = timeRange === "1h" ? 1 : timeRange === "24h" ? 24 : 168;

    const refreshAnalytics = async () => {
      setIsRefreshingAnalytics(true);
      const result = await getSearchAnalyticsSummary(hours);

      if (!isMounted) {
        return;
      }

      if (result.ok && result.data) {
        setLiveSearchAnalytics(result.data);
      }

      setIsRefreshingAnalytics(false);
    };

    void refreshAnalytics();
    const intervalId = window.setInterval(() => {
      void refreshAnalytics();
    }, 60000);

    return () => {
      isMounted = false;
      window.clearInterval(intervalId);
    };
  }, [timeRange]);

  const metrics = useMemo(() => {
    const useStatsSnapshot = timeRange === "24h";

    return {
      documents: useStatsSnapshot
        ? statsData?.kpis.documents_24h ?? managerData?.kpis.documents ?? 0
        : managerData?.kpis.documents ?? statsData?.kpis.documents_24h ?? 0,
      sources: useStatsSnapshot
        ? statsData?.kpis.active_sources_24h ?? managerData?.kpis.enabled_sources ?? 0
        : managerData?.kpis.enabled_sources ?? statsData?.kpis.active_sources_24h ?? 0,
      events: useStatsSnapshot
        ? statsData?.kpis.events_24h ?? managerData?.kpis.active_events ?? 0
        : managerData?.kpis.active_events ?? statsData?.kpis.events_24h ?? 0,
      alerts: managerData?.kpis.high_alerts ?? 0,
      anomalies: statsData?.kpis.active_anomalies ?? 0,
      entities: 0,
      flags: managerData?.kpis.open_flags ?? 0,
      watchers: 0
    };
  }, [managerData, statsData, timeRange]);

  const docsDelta = managerData?.kpis.docs_delta ?? 0;
  const deltaPercentage = metrics.documents > 0 
    ? ((docsDelta / (metrics.documents - docsDelta)) * 100).toFixed(1)
    : "0";

  return (
    <section data-testid="api-panel" className="rounded-3xl border border-white/40 bg-white/70 p-5 shadow-panel backdrop-blur md:p-6">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-5 w-5 text-[#054239]" />
          <h2 className="font-kufi text-lg font-bold text-[#002623] md:text-xl">
            لوحة معلومات API الموسعة
          </h2>
        </div>
        <div className="flex gap-1.5">
          {(["1h", "24h", "7d"] as const).map((range) => (
            <button
              key={range}
              data-testid={`time-range-${range}`}
              aria-pressed={timeRange === range ? "true" : "false"}
              onClick={() => setTimeRange(range)}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                timeRange === range
                  ? "bg-[#054239] text-white"
                  : "border border-[#d4ccb8] text-[#6a6465] hover:bg-[#fbfaf6]"
              }`}
            >
              {range === "1h" ? "ساعة" : range === "24h" ? "يوم" : "أسبوع"}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {/* Documents */}
        <div className="rounded-2xl border border-blue-200 bg-blue-50 p-3">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-blue-600">الوثائق</p>
              <p className="text-2xl font-bold text-blue-900">{metrics.documents.toLocaleString()}</p>
              {docsDelta > 0 && (
                <p className="text-xs text-blue-600 mt-1">
                  +{docsDelta} ({deltaPercentage}%) اليوم
                </p>
              )}
            </div>
            <Database className="h-8 w-8 text-blue-400" />
          </div>
        </div>

        {/* Active Sources */}
        <div className="rounded-2xl border border-green-200 bg-green-50 p-3">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-green-600">مصادر فعالة</p>
              <p className="text-2xl font-bold text-green-900">{metrics.sources}</p>
            </div>
            <Activity className="h-8 w-8 text-green-400" />
          </div>
        </div>

        {/* Events */}
        <div className="rounded-2xl border border-purple-200 bg-purple-50 p-3">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-purple-600">أحداث نشطة</p>
              <p className="text-2xl font-bold text-purple-900">{metrics.events}</p>
            </div>
            <TrendingUp className="h-8 w-8 text-purple-400" />
          </div>
        </div>

        {/* Critical Alerts */}
        <div className="rounded-2xl border border-red-200 bg-red-50 p-3">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-red-600">تنبيهات حرجة</p>
              <p className="text-2xl font-bold text-red-900">{metrics.alerts}</p>
            </div>
            <Activity className="h-8 w-8 text-red-400" />
          </div>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        {/* More Metrics */}
        {[
          { label: "الشذوذات", value: metrics.anomalies, color: "yellow" },
          { label: "الكيانات", value: metrics.entities, color: "indigo" },
          { label: "الأعلام المفتوحة", value: metrics.flags, color: "orange" },
          { label: "المراقبون النشطون", value: metrics.watchers, color: "cyan" }
        ].map((metric) => (
          <div
            key={metric.label}
            className={`rounded-xl border border-${metric.color}-200 bg-${metric.color}-50 p-3`}
          >
            <p className={`text-xs text-${metric.color}-600`}>{metric.label}</p>
            <p className={`text-xl font-bold text-${metric.color}-900`}>
              {metric.value.toLocaleString()}
            </p>
          </div>
        ))}
      </div>

      <div className="mt-4 rounded-xl bg-[#fbfaf6] p-3 border border-[#d4ccb8]">
        <p className="text-xs text-[#6a6465]">
          <span className="font-semibold">آخر تحديث:</span>{" "}
          {isRefreshingMetrics || isRefreshingAnalytics
            ? "جاري تحديث بيانات اللوحة..."
            : "يتم التحديث تلقائياً كل 60 ثانية"}
        </p>
        <p className="text-xs text-[#6a6465] mt-1">
          تعرض البطاقة الآن بيانات حية من API Dashboard و Document Stats وفق المدى الزمني المختار.
        </p>
      </div>

      <div className="mt-4 rounded-2xl border border-[#d6cfb8] bg-[#f8f6ef] p-4">
        <div className="flex items-center justify-between gap-3">
          <h3 className="font-kufi text-sm font-bold text-[#002623]">
            تحليلات البحث {searchAnalyticsData?.hours ? `(آخر ${searchAnalyticsData.hours} ساعة)` : ""}
          </h3>
          <span className="text-[11px] font-semibold text-[#6a6465]">
            {isRefreshingAnalytics ? "تحديث..." : "مباشر"}
          </span>
        </div>

        <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-4">
          <div className="rounded-xl border border-[#ddd4bd] bg-white p-3">
            <p className="text-xs text-[#6a6465]">إجمالي عمليات البحث</p>
            <p className="text-lg font-bold text-[#1f1f1f]">{(searchAnalyticsData?.total_searches ?? 0).toLocaleString()}</p>
          </div>
          <div className="rounded-xl border border-[#ddd4bd] bg-white p-3">
            <p className="text-xs text-[#6a6465]">الاستعلامات الفريدة</p>
            <p className="text-lg font-bold text-[#1f1f1f]">{(searchAnalyticsData?.unique_queries ?? 0).toLocaleString()}</p>
          </div>
          <div className="rounded-xl border border-[#ddd4bd] bg-white p-3">
            <p className="text-xs text-[#6a6465]">CTR</p>
            <p className="text-lg font-bold text-[#1f1f1f]">{(searchAnalyticsData?.click_through_rate ?? 0).toFixed(1)}%</p>
          </div>
          <div className="rounded-xl border border-[#ddd4bd] bg-white p-3">
            <p className="text-xs text-[#6a6465]">متوسط زمن البحث</p>
            <p className="text-lg font-bold text-[#1f1f1f]">{Math.round(searchAnalyticsData?.average_duration_ms ?? 0)}ms</p>
          </div>
        </div>

        <div className="mt-3 rounded-xl border border-[#ddd4bd] bg-white p-3">
          <p className="text-xs font-semibold text-[#6a6465]">أكثر الاستعلامات استخدامًا</p>
          {searchAnalyticsData?.top_queries?.length ? (
            <div className="mt-2 space-y-1.5">
              {searchAnalyticsData.top_queries.slice(0, 5).map((item) => (
                <div key={item.query} className="flex items-center justify-between text-xs">
                  <span className="text-[#1f1f1f]">{item.query}</span>
                  <span className="font-semibold text-[#6b1f2a]">{item.count}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-2 text-xs text-[#8a8682]">لا توجد بيانات بحث كافية بعد.</p>
          )}
        </div>
      </div>
    </section>
  );
}
