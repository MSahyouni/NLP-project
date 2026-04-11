"use client";

import { useEffect, useRef, useState, useMemo } from "react";
import { ChevronUp, ChevronDown, Home, Gauge, Layers2 } from "lucide-react";
import { GeoIncidentPoint } from "@/components/dashboard-types";

type MapView = "global" | "mena" | "africa" | "asia" | "europe";
type ClusterLevel = "high" | "medium" | "low";

interface MapPoint extends GeoIncidentPoint {
  x: number;
  y: number;
}

interface PointCluster {
  id: string;
  x: number;
  y: number;
  points: MapPoint[];
  severity: "حرج" | "مرتفع" | "متوسط";
  size: number;
}

type Props = {
  projectedPoints: MapPoint[];
  selectedGeoPoints: MapPoint[];
  onSelectIncident: (incidentId: string) => void;
  generatedAtLabel: string;
};

const VIEW_SETTINGS: Record<MapView, { zoom: number; panX: number; panY: number }> = {
  global: { zoom: 1, panX: 0, panY: 0 },
  mena: { zoom: 2.5, panX: -200, panY: 100 },
  africa: { zoom: 2.2, panX: -100, panY: 150 },
  asia: { zoom: 2, panX: 150, panY: 80 },
  europe: { zoom: 2.3, panX: -50, panY: -80 },
};

const SEVERITY_COLORS = {
  "حرج": { fill: "#6b1f2a", glow: "#a83a50", light: "#4a151e" },
  "مرتفع": { fill: "#054239", glow: "#0a6b57", light: "#032c22" },
  "متوسط": { fill: "#b9a779", glow: "#d4c4a0", light: "#8d7a4b" },
};

export function EnhancedMap({
  projectedPoints,
  selectedGeoPoints,
  onSelectIncident,
  generatedAtLabel,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [view, setView] = useState<MapView>("global");
  const [clusterLevel, setClusterLevel] = useState<ClusterLevel>("medium");
  const [showHeatmap, setShowHeatmap] = useState(false);
  const [hoveredPointId, setHoveredPointId] = useState<string | null>(null);

  // Calculate clusters based on zoom level and cluster setting
  const clusterRadius = useMemo(() => {
    if (clusterLevel === "high") return 25;
    if (clusterLevel === "low") return 60;
    return 40;
  }, [clusterLevel]);

  const clusters = useMemo(() => {
    if (zoom >= 3 && clusterLevel !== "high") return [];
    if (projectedPoints.length === 0) return [];

    const clustered: PointCluster[] = [];
    const used = new Set<string>();

    projectedPoints.forEach((point) => {
      if (used.has(point.id)) return;

      const cluster: PointCluster = {
        id: point.id,
        x: point.x,
        y: point.y,
        points: [point],
        severity: point.severity,
        size: 16,
      };

      projectedPoints.forEach((other) => {
        if (used.has(other.id) || other.id === point.id) return;
        const dist = Math.hypot(other.x - point.x, other.y - point.y);
        if (dist < clusterRadius) {
          cluster.points.push(other);
          used.add(other.id);
          // Update cluster center and severity
          const avgSeverity = [
            cluster.points.filter((p) => p.severity === "حرج").length,
            cluster.points.filter((p) => p.severity === "مرتفع").length,
            cluster.points.filter((p) => p.severity === "متوسط").length,
          ];
          if (avgSeverity[0] > 0) cluster.severity = "حرج";
          else if (avgSeverity[1] > 0) cluster.severity = "مرتفع";
          cluster.size = Math.min(28, 16 + cluster.points.length * 1.5);
        }
      });

      used.add(point.id);
      clustered.push(cluster);
    });

    return clustered;
  }, [projectedPoints, clusterRadius, clusterLevel, zoom]);

  // Display points (either individual or clustered)
  const displayPoints = useMemo(() => {
    if (zoom < 3 && clusters.length > 0) {
      return clusters;
    }
    return projectedPoints.map((p) => ({
      id: p.id,
      x: p.x,
      y: p.y,
      points: [p],
      severity: p.severity,
      size: p.severity === "حرج" ? 16 : p.severity === "مرتفع" ? 12 : 9,
    })) as PointCluster[];
  }, [clusters, projectedPoints, zoom]);

  // Apply view settings
  useEffect(() => {
    const settings = VIEW_SETTINGS[view];
    setZoom(settings.zoom);
    setPan({ x: settings.panX, y: settings.panY });
  }, [view]);

  const handleZoomIn = () => setZoom((z) => Math.min(z + 0.3, 4));
  const handleZoomOut = () => setZoom((z) => Math.max(z - 0.3, 0.8));
  const handleReset = () => {
    setView("global");
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  // Render heatmap layer
  const renderHeatmapLayer = () => {
    if (!showHeatmap || projectedPoints.length === 0) return null;

    const heatmapData: { x: number; y: number; intensity: number }[] = [];
    const gridSize = 30;

    projectedPoints.forEach((point) => {
      heatmapData.push({
        x: point.x,
        y: point.y,
        intensity: point.severity === "حرج" ? 3 : point.severity === "مرتفع" ? 2 : 1,
      });
    });

    return (
      <g className="heatmap-layer" opacity={0.3}>
        {heatmapData.map((heat, idx) => (
          <circle
            key={`heat-${idx}`}
            cx={heat.x}
            cy={heat.y}
            r={gridSize * heat.intensity}
            fill="#6b1f2a"
            opacity={0.15}
          />
        ))}
      </g>
    );
  };

  return (
    <div ref={containerRef} className="relative w-full bg-[#f8f7f3]">
      {/* Header */}
      <div className="absolute top-0 left-0 right-0 z-10 flex items-center justify-between border-b border-[#d9d5c6] bg-white/80 px-4 py-3 backdrop-blur">
        <div>
          <h2 className="font-kufi text-lg font-bold text-[#002623]">خريطة التوتر التشغيلي</h2>
          <p className="text-xs text-[#6b1f2a]">التحديث: {generatedAtLabel}</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-[#6a6465]">
            الزوم: {zoom.toFixed(1)}x
          </span>
          <span className="text-xs text-[#998b7c]">المنطقة: {view}</span>
        </div>
      </div>

      {/* Main Map Container */}
      <div className="relative overflow-hidden rounded-2xl border border-[#d9d5c6] bg-[#f8f7f3]" style={{ height: "420px" }}>
        {/* Decorative blurs */}
        <div className="pointer-events-none absolute -left-12 -top-16 h-40 w-40 rounded-full bg-[#6b1f2a]/10 blur-3xl" />
        <div className="pointer-events-none absolute -right-8 -bottom-14 h-40 w-40 rounded-full bg-[#054239]/15 blur-3xl" />

        {/* SVG Map */}
        <svg
          ref={svgRef}
          viewBox="0 0 800 360"
          className="h-full w-full"
          style={{
            transform: `scale(${zoom}) translate(${pan.x}px, ${pan.y}px)`,
            transformOrigin: "center",
            transition: "transform 0.3s ease-out",
          }}
        >
          <defs>
            <linearGradient id="mapBg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#edebe0" />
              <stop offset="100%" stopColor="#f7f5ef" />
            </linearGradient>
            <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="3" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {/* Background */}
          <rect width="800" height="360" fill="url(#mapBg)" rx="18" />

          {/* Grid */}
          <g stroke="#d6d1be" strokeWidth="1" opacity="0.4">
            {Array.from({ length: 13 }).map((_, i) => (
              <line
                key={`v-${i}`}
                x1={i * 66}
                y1="0"
                x2={i * 66}
                y2="360"
              />
            ))}
            {Array.from({ length: 7 }).map((_, i) => (
              <line
                key={`h-${i}`}
                x1="0"
                y1={i * 60}
                x2="800"
                y2={i * 60}
              />
            ))}
          </g>

          {/* Land masses (simplified) */}
          <g opacity="0.94">
            <path
              d="M100 90L142 76L190 68L240 68L284 80L320 106L362 116L420 118L471 108L534 108L602 125L651 160L687 208L704 252L683 282L650 296L606 294L557 278L505 271L447 274L392 288L330 290L282 280L235 258L205 226L162 219L124 204L95 173L87 129Z"
              fill="#efe9d7"
              stroke="#cdbf98"
              strokeWidth="2"
            />
          </g>

          {/* Heatmap layer */}
          {renderHeatmapLayer()}

          {/* Point clusters and individual points */}
          <g>
            {displayPoints.map((cluster) => {
              const isSelected = selectedGeoPoints.some((p) =>
                cluster.points.some((cp) => cp.id === p.id)
              );
              const color = SEVERITY_COLORS[cluster.severity];
              const opacity = isSelected ? 1 : 0.82;

              return (
                <g key={cluster.id}>
                  {/* Selection glow */}
                  {isSelected && (
                    <circle
                      cx={cluster.x}
                      cy={cluster.y}
                      r={cluster.size + 12}
                      fill={color.fill}
                      opacity="0.15"
                      filter="url(#glow)"
                    />
                  )}

                  {/* Pulse animation background */}
                  {isSelected && (
                    <circle
                      cx={cluster.x}
                      cy={cluster.y}
                      r={cluster.size}
                      fill={color.glow}
                      opacity="0.3"
                      className="animate-pulse"
                    />
                  )}

                  {/* Main point circle */}
                  <circle
                    cx={cluster.x}
                    cy={cluster.y}
                    r={cluster.size}
                    fill={color.fill}
                    opacity={opacity}
                    className="cursor-pointer transition-all duration-200 hover:opacity-100"
                    filter={isSelected ? "url(#glow)" : undefined}
                    onMouseEnter={() => {
                      setHoveredPointId(cluster.id);
                      if (cluster.points[0]?.incidentId) {
                        onSelectIncident(cluster.points[0].incidentId);
                      }
                    }}
                    onMouseLeave={() => setHoveredPointId(null)}
                    onClick={() => {
                      if (cluster.points[0]?.incidentId) {
                        onSelectIncident(cluster.points[0].incidentId);
                      }
                    }}
                  />

                  {/* Cluster count badge */}
                  {cluster.points.length > 1 && (
                    <g>
                      <circle
                        cx={cluster.x + cluster.size + 6}
                        cy={cluster.y - cluster.size}
                        r={9}
                        fill={color.fill}
                        opacity="0.9"
                      />
                      <text
                        x={cluster.x + cluster.size + 6}
                        y={cluster.y - cluster.size + 3.5}
                        fontSize="10"
                        fontWeight="bold"
                        fill="white"
                        textAnchor="middle"
                      >
                        {cluster.points.length}
                      </text>
                    </g>
                  )}

                  {/* Label */}
                  <text
                    x={Math.min(cluster.x + 14, 730)}
                    y={Math.max(cluster.y - 10, 18)}
                    fill={isSelected ? "#4a151e" : "#1f1d1d"}
                    fontSize="12"
                    fontWeight="700"
                    opacity={zoom >= 1.5 ? 1 : 0}
                  >
                    {cluster.points[0]?.label || "حدث"}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>
      </div>

      {/* Control Panel - Left Side */}
      <div className="absolute right-4 top-20 space-y-2">
        {/* Zoom Controls */}
        <div className="flex flex-col gap-1 rounded-lg border border-[#d9d5c6] bg-white/90 backdrop-blur">
          <button
            onClick={handleZoomIn}
            className="p-2 hover:bg-[#f3efe4] transition-colors"
            title="تكبير"
          >
            <ChevronUp className="h-4 w-4 text-[#6b1f2a]" />
          </button>
          <button
            onClick={handleReset}
            className="p-2 hover:bg-[#f3efe4] transition-colors border-t border-b border-[#e0ddd0]"
            title="إعادة تعيين"
          >
            <Home className="h-4 w-4 text-[#054239]" />
          </button>
          <button
            onClick={handleZoomOut}
            className="p-2 hover:bg-[#f3efe4] transition-colors"
            title="تصغير"
          >
            <ChevronDown className="h-4 w-4 text-[#6b1f2a]" />
          </button>
        </div>

        {/* Cluster Level */}
        <div className="rounded-lg border border-[#d9d5c6] bg-white/90 p-2 backdrop-blur">
          <p className="mb-2 text-xs font-semibold text-[#6a6465]">التجميع</p>
          <div className="flex gap-1">
            {(["high", "medium", "low"] as const).map((level) => (
              <button
                key={level}
                onClick={() => setClusterLevel(level)}
                className={`px-2 py-1 text-xs font-medium rounded transition-colors ${
                  clusterLevel === level
                    ? "bg-[#6b1f2a] text-white"
                    : "bg-[#f3efe4] text-[#6a6465] hover:bg-[#e8e2d5]"
                }`}
              >
                {level === "high" ? "عالي" : level === "medium" ? "متوسط" : "منخفض"}
              </button>
            ))}
          </div>
        </div>

        {/* Heatmap Toggle */}
        <button
          onClick={() => setShowHeatmap(!showHeatmap)}
          className={`w-full rounded-lg border transition-colors p-2 flex items-center justify-center gap-2 ${
            showHeatmap
              ? "border-[#6b1f2a] bg-[#6b1f2a]/10 text-[#6b1f2a]"
              : "border-[#d9d5c6] bg-white/90 text-[#6a6465] hover:bg-[#f3efe4]"
          }`}
          title="خريطة الحرارة"
        >
          <Gauge className="h-4 w-4" />
          <span className="text-xs font-medium">حرارة</span>
        </button>
      </div>

      {/* View Selector - Bottom Right */}
      <div className="absolute bottom-4 right-4 rounded-lg border border-[#d9d5c6] bg-white/90 backdrop-blur">
        <div className="flex items-center gap-2 p-2">
          <Layers2 className="h-4 w-4 text-[#6b1f2a]" />
          <select
            value={view}
            onChange={(e) => setView(e.target.value as MapView)}
            className="text-xs font-medium text-[#1f1f1f] bg-transparent border-none outline-none cursor-pointer px-1"
          >
            <option value="global">عالمي</option>
            <option value="mena">الشرق الأوسط</option>
            <option value="africa">أفريقيا</option>
            <option value="asia">آسيا</option>
            <option value="europe">أوروبا</option>
          </select>
        </div>
      </div>

      {/* Legend */}
      <div className="absolute bottom-4 left-4 space-y-2 rounded-lg border border-[#d9d5c6] bg-white/90 p-3 backdrop-blur">
        <p className="text-xs font-bold uppercase text-[#6b1f2a]">مستويات الحدة</p>
        {(["حرج", "مرتفع", "متوسط"] as const).map((severity) => (
          <div key={severity} className="flex items-center gap-2">
            <div
              className="h-3 w-3 rounded-full"
              style={{ backgroundColor: SEVERITY_COLORS[severity].fill }}
            />
            <span className="text-xs text-[#1f1f1f]">{severity}</span>
          </div>
        ))}
      </div>

      {/* Hover Tooltip */}
      {hoveredPointId && (
        <div className="absolute bottom-4 translate-x-2 rounded-md bg-black/80 px-2 py-1 text-xs text-white">
          <p className="font-semibold">انقر للتفاصيل</p>
        </div>
      )}
    </div>
  );
}
