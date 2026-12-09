
const defaultApiBase =
  process.env.NODE_ENV === "production"
    ? "/api/v1"
    : "http://localhost:8000/api/v1";

export const API_BASE = (
  process.env.NEXT_PUBLIC_API_BASE_URL || defaultApiBase
).replace(/\/$/, "");


export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      /* keep default message */
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

export async function apiPost<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      /* keep default message */
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

// ---------------------------------------------------------------------------
// API response types
// ---------------------------------------------------------------------------
export interface Coverage {
  n_states: number;
  n_cities: number;
  n_stations: number;
  n_records: number;
  pollutants: string[];
  states: string[];
  latest_timestamp: string | null;
  data_age_minutes: number | null;
  stale: boolean;
}

export interface NationalStats {
  n_records: number;
  n_states: number;
  n_cities: number;
  n_stations: number;
  pollutants: string[];
  latest_timestamp: string | null;
}

export interface Observation {
  observation_id: string;
  timestamp: string;
  country: string;
  state: string;
  city: string;
  station_name: string;
  station_id: string | null;
  latitude: number | null;
  longitude: number | null;
  pollutant: string;
  pollutant_value: number | null;
  unit: string | null;
  reported_aqi: number | null;
  calculated_aqi: number | null;
  aqi_category: string | null;
  data_quality_status: string | null;
  data_source: string | null;
  retrieval_timestamp: string | null;
}

export interface ObservationPage {
  total: number;
  offset: number;
  limit: number;
  records: Observation[];
}

export interface Station {
  station_id: string;
  station_name: string;
  state: string;
  city: string;
  latitude: number | null;
  longitude: number | null;
  n_pollutants_reported: number;
  last_update: string | null;
}

export interface PollutantStat {
  pollutant: string;
  unit: string;
  n_records: number;
  n_valid: number;
  mean: number | null;
  median: number | null;
  min: number | null;
  max: number | null;
  std: number | null;
}

export interface StateOverview {
  state: string;
  n_stations: number;
  n_cities: number;
  n_records: number;
  pm25_avg: number | null;
  pm10_avg: number | null;
}

export interface StateDetail {
  state: string;
  n_stations: number;
  n_cities: number;
  n_records: number;
  pollutants: PollutantStat[];
}

export interface StationBrief {
  station_name: string;
  station_id: string | null;
  latitude: number | null;
  longitude: number | null;
}

export interface CityDetail {
  state: string;
  city: string;
  n_stations: number;
  n_records: number;
  stations: StationBrief[];
  pollutants: PollutantStat[];
}

export interface SubIndex {
  pollutant: string;
  value: number;
  concentration: number | null;
  category: string | null;
}

export interface StationAQI {
  station: string;
  station_id: string | null;
  state: string;
  city: string;
  latitude: number | null;
  longitude: number | null;
  n_pollutants: number;
  subindices: SubIndex[];
  overall_aqi: number | null;
  overall_aqi_category: string | null;
  aqi_data_sufficient: boolean;
}

export interface ValidationReport {
  source_file?: string;
  validation_timestamp_utc?: string;
  total_rows: number;
  flagged_rows: number;
  valid_rows: number;
  flag_breakdown: Record<string, number>;
  coverage?: {
    states: number;
    cities: number;
    stations: number;
    pollutants: string[];
  };
  staleness?: Record<string, unknown>;
  rules?: string;
}

export interface TrendPoint {
  timestamp: string;
  avg_value: number;
}

// ---------------------------------------------------------------------------
// Presentation helpers
// ---------------------------------------------------------------------------
export const AQI_COLORS: Record<string, string> = {
  Good: "#22c55e",
  Satisfactory: "#84cc16",
  Moderate: "#eab308",
  Poor: "#f97316",
  "Very Poor": "#ef4444",
  Severe: "#b91c1c",
};

export function aqiColor(aqi: number | null | undefined): string {
  if (aqi == null) return "#94a3b8";
  if (aqi <= 50) return AQI_COLORS.Good;
  if (aqi <= 100) return AQI_COLORS.Satisfactory;
  if (aqi <= 200) return AQI_COLORS.Moderate;
  if (aqi <= 300) return AQI_COLORS.Poor;
  if (aqi <= 400) return AQI_COLORS["Very Poor"];
  // CPCB's scale tops out at 500 (Severe); anything above is still Severe.
  return AQI_COLORS.Severe;
}

export function categoryColor(category: string | null | undefined): string {
  if (!category) return "#94a3b8";
  return AQI_COLORS[category] ?? "#94a3b8";
}

/**
 * Parse a timestamp coming from the API.
 *
 * FastAPI serializes naive datetimes without a timezone suffix (e.g.
 * "2026-12-07T14:30:00"). Browsers interpret such strings as local time, which
 * shifts every displayed timestamp by the viewer's UTC offset. The database
 * stores UTC, so append "Z" when no offset is present.
 */
export function parseApiDate(value: string | null | undefined): Date | null {
  if (!value) return null;
  let text = value.trim();
  if (/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(text)) {
    text = text.replace(" ", "T") + "Z";
  }
  const date = new Date(text);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDateTime(value: string | null | undefined): string {
  const date = parseApiDate(value);
  if (!date) return value ?? "—";
  return date.toLocaleString("en-IN", { timeZone: "Asia/Kolkata" });
}

export function formatNumber(
  value: number | null | undefined,
  digits = 1
): string {
  if (value == null || Number.isNaN(value)) return "—";
  return value.toLocaleString("en-IN", {
    maximumFractionDigits: digits,
    minimumFractionDigits: 0,
  });
}

// ---------------------------------------------------------------------------
// Live AQI tracker types (/api/v1/live/*)
// ---------------------------------------------------------------------------

export interface LiveFreshness {
  observation_time: string | null;
  retrieval_time: string | null;
  age_minutes: number | null;
  status: "latest" | "recent" | "delayed" | "stale" | "unavailable" | "no_data" | string;
  label: string;
  is_live: boolean;
  is_current: boolean;
  source_status: string;
  explanation: string;
}

export interface LiveReading {
  pollutant: string;
  display_name: string;
  value: number | null;
  min_value: number | null;
  max_value: number | null;
  unit: string;
  observed_at: string | null;
  sub_index: number | null;
  sub_index_category: string | null;
  sub_index_source: string | null;
  sub_index_indicative: number | null;
  sub_index_indicative_category: string | null;
  averaging_period_hours: number;
  averaging_period_satisfied: boolean;
  averaging_hours_available: number;
  averaging_minimum_hours: number;
  included_in_aqi: boolean;
  valid: boolean;
  quality_note: string | null;
  is_primary: boolean;
  exceeds_scale?: boolean;
}

export interface LiveSubIndex {
  pollutant: string;
  sub_index: number;
  category: string;
  concentration: number | null;
  unit: string;
  source: string;
  averaging_period_satisfied: boolean;
}

export interface LiveSufficiency {
  n_pollutants_reported?: number;
  n_valid_readings?: number;
  n_sub_indices?: number;
  n_aqi_candidates?: number;
  has_primary_pollutant?: boolean;
  minimum_three_pollutants?: boolean;
  has_primary_aqi_candidate?: boolean;
  averaging_periods_satisfied?: boolean;
  official_aqi_available?: boolean;
  minimum_met?: boolean;
  required?: {
    minimum_pollutants?: number;
    primary_pollutant_required?: string[];
    averaging_hours_24h?: number;
    minimum_hours_24h?: number;
    averaging_hours_8h?: number;
    minimum_hours_8h?: number;
  };
  reasons?: string[];
}

export interface LiveAQIResult {
  status: "official" | "calculated" | "insufficient_data" | "no_data" | string;
  label: string;
  official_aqi: number | null;
  official_aqi_category: string | null;
  calculated_aqi: number | null;
  calculated_aqi_category: string | null;
  indicative_max_sub_index: number | null;
  indicative_category: string | null;
  dominant_pollutant: string | null;
  sub_indices: LiveSubIndex[];
  sufficiency: LiveSufficiency;
  methodology: Record<string, unknown>;
}

export interface LiveStation {
  station_id: string;
  station_name: string;
  state: string;
  city: string;
  latitude: number | null;
  longitude: number | null;
  agency: string | null;
  source_station_name?: string | null;
  observation_time: string | null;
  retrieval_time?: string | null;
  freshness: LiveFreshness;
  aqi?: LiveAQIResult;
  pollutants?: LiveReading[];
  n_pollutants: number;
  n_valid_pollutants: number;
  data_quality_status?: string | null;
  quality?: Record<string, unknown>;
  source?: Record<string, unknown>;
  display_aqi: number | null;
  display_aqi_category: string | null;
  display_aqi_kind: "official" | "calculated" | "indicative_sub_index" | null;
  is_current: boolean;
  is_live: boolean;
  distance_km?: number | null;
  has_recent_data?: boolean;
  nearby?: LiveStation[];
  disclaimer?: string;
  aqi_status?: string;
}

export interface LiveStationPage {
  total: number;
  offset: number;
  limit: number;
  stations: LiveStation[];
  scope: { state?: string | null; city?: string | null; query?: string | null };
  note: string;
}

export interface LiveArea {
  scope: string;
  state: string | null;
  city: string | null;
  query?: string | null;
  total: number;
  stations: LiveStation[];
  aggregation: string;
  note: string;
  source?: Record<string, unknown>;
  generated_at: string;
}

export interface LiveCity {
  state: string;
  city: string;
  n_stations: number;
  n_current_stations: number;
  latest_observation: string | null;
  has_current_data: boolean;
}

export interface LiveState {
  state: string;
  n_stations: number;
  n_current_stations: number;
  latest_observation: string | null;
  has_current_data: boolean;
}

export interface LiveCityList {
  count: number;
  cities: LiveCity[];
  scope?: Record<string, unknown>;
  note?: string;
}

export interface LiveStatus {
  source: {
    provider: string;
    dataset_title: string;
    resource_id: string;
    source_url: string;
    resource_page_url: string;
    cpcb_url: string;
    cpcb_docs_url: string;
    license: string;
    update_frequency: string;
    api_key_configured: boolean;
    official_aqi_in_feed: boolean;
    notes: string[];
  };
  data: {
    n_stations: number;
    n_current_stations: number;
    n_states: number;
    n_cities: number;
    n_snapshots: number;
    n_observations: number;
    latest_observation: string | null;
    latest_retrieval: string | null;
    age_minutes: number | null;
    freshness: LiveFreshness;
    data_status: string;
    data_status_label: string;
    calculated_aqi_stations: number;
    official_aqi_stations: number;
    insufficient_data_stations: number;
  };
  ingestion: Record<string, unknown> & {
    status: string;
    last_success_at: string | null;
    last_error: string | null;
    next_scheduled_at: string | null;
    interval_minutes: number;
    scheduler?: Record<string, unknown>;
  };
  refresh: {
    recommended_frontend_refresh_seconds: number;
    observation_update_frequency: string;
    note: string;
  };
  warnings: string[];
  limitations: string[];
  generated_at: string;
}

export interface LiveNearestResponse {
  reference: string;
  radius_km: number;
  nearest: LiveStation | null;
  nearest_with_recent_data: LiveStation | null;
  stations: LiveStation[];
  count: number;
  message: string;
  disclaimer: string;
  source?: Record<string, unknown>;
  generated_at: string;
}

export interface LiveHistoryPoint {
  timestamp: string;
  value: number | null;
  unit: string | null;
  sub_index: number | null;
  category: string | null;
  aqi_usable: boolean;
  quality_status: string | null;
}

export interface LiveHistorySeries {
  pollutant: string;
  unit: string;
  points: LiveHistoryPoint[];
  n_points: number;
  min: number | null;
  max: number | null;
  latest: LiveHistoryPoint | null;
}

export interface LiveHistory {
  station_id: string;
  station_name: string;
  state: string;
  city: string;
  from_time: string;
  to_time: string;
  hours: number;
  n_points: number;
  available_pollutants: string[];
  series: LiveHistorySeries[];
  source?: Record<string, unknown>;
  note: string;
}

export interface LiveRefreshResponse {
  refreshed: boolean;
  status: string;
  cooldown_remaining_seconds?: number;
  summary?: Record<string, unknown>;
  message: string;
}

// Freshness presentation helpers. A reading is only styled as "live" when the
// backend says it is inside the configured fresh window.
export const FRESHNESS_STYLES: Record<string, { bg: string; text: string; dot: string }> = {
  latest: { bg: "bg-emerald-50", text: "text-emerald-700", dot: "#059669" },
  recent: { bg: "bg-sky-50", text: "text-sky-700", dot: "#0284c7" },
  delayed: { bg: "bg-amber-50", text: "text-amber-700", dot: "#d97706" },
  stale: { bg: "bg-orange-50", text: "text-orange-700", dot: "#ea580c" },
  unavailable: { bg: "bg-red-50", text: "text-red-700", dot: "#dc2626" },
  no_data: { bg: "bg-gray-100", text: "text-gray-600", dot: "#6b7280" },
};

export function freshnessStyle(status: string | null | undefined) {
  return FRESHNESS_STYLES[status ?? "no_data"] ?? FRESHNESS_STYLES.no_data;
}

export function formatAge(minutes: number | null | undefined): string {
  if (minutes == null || Number.isNaN(minutes)) return "—";
  if (minutes < 1) return "less than a minute ago";
  if (minutes < 60) return `${Math.round(minutes)} min ago`;
  const hours = minutes / 60;
  if (hours < 48) return `${formatNumber(hours, 1)} hours ago`;
  return `${formatNumber(hours / 24, 1)} days ago`;
}
