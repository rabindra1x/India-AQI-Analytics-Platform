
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
