export type Incident = {
  id: string;
  title: string;
  sector: string;
  location: string;
  severity: "حرج" | "مرتفع" | "متوسط";
  time: string;
};

export type Risk = {
  title: string;
  score: number;
  level: "critical" | "high" | "medium";
};

export type GeoIncidentPoint = {
  id: string;
  title: string;
  label: string;
  severity: Incident["severity"];
  lat: number;
  lng: number;
  incidentId?: string;
};

export type MetricTile = {
  label: string;
  value: string;
  icon: "api" | "alert" | "events" | "critical";
};

export type LiveChannel = {
  id: string;
  name: string;
  type: "hls" | "youtube-channel";
  url: string;
};
