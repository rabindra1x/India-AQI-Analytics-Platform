"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Card } from "@/components/card";
import { ErrorBanner, Loading } from "@/components/feedback";
import {
  apiGet,
  aqiColor,
  formatNumber,
  StationAQI,
} from "@/lib/api";

const LON_MIN = 67;
const LON_MAX = 98;
const LAT_MIN = 6;
const LAT_MAX = 38;

export default function MapPage() {
  const [stations, setStations] = useState<StationAQI[]>([]);
  const [selectedState, setSelectedState] = useState("All");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setStations(await apiGet<StationAQI[]>("/aqi/stations?limit=1000"));
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const states = useMemo(
    () => Array.from(new Set(stations.map((s) => s.state))).sort(),
    [stations]
  );

  const visible = useMemo(
    () =>
      stations.filter(
        (s) =>
          selectedState === "All" ||
          s.state === selectedState
      ),
    [stations, selectedState]
  );

  const mapped = visible.filter(
    (s) => s.latitude != null && s.longitude != null
  );

  if (loading) return <Loading label="Loading station map..." />;

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        <h1 className="mb-6 text-4xl font-bold text-primary">India Air Quality Map</h1>

        {error && <ErrorBanner message={error} onRetry={load} />}

        <Card className="mb-6">
          <div className="flex flex-wrap items-end gap-4">
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-secondary">State / UT</span>
              <select
                value={selectedState}
                onChange={(e) => setSelectedState(e.target.value)}
                className="min-w-52 rounded-md border border-gray-300 px-3 py-2"
              >
                <option value="All">All states ({stations.length} stations)</option>
                {states.map((state) => (
                  <option key={state} value={state}>
                    {state}
                  </option>
                ))}
              </select>
            </label>
            <p className="text-sm text-muted">
              Showing {visible.length} stations · {mapped.length} with coordinates
            </p>
          </div>
        </Card>

        <Card className="mb-8">
          <h3 className="mb-3 font-semibold">Station distribution</h3>
          <p className="mb-4 text-sm text-muted">
            Each dot is a monitoring station positioned by latitude/longitude and
            coloured by its indicative AQI. Hover a dot for details.
          </p>
          <div className="relative aspect-[4/3] w-full overflow-hidden rounded-lg border border-gray-200 bg-slate-50">
            {mapped.map((s) => {
              const left = ((s.longitude! - LON_MIN) / (LON_MAX - LON_MIN)) * 100;
              const top = (1 - (s.latitude! - LAT_MIN) / (LAT_MAX - LAT_MIN)) * 100;
              return (
                <div
                  key={`${s.station}-${s.latitude}-${s.longitude}`}
                  className="group absolute h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-1 ring-white"
                  style={{
                    left: `${Math.min(100, Math.max(0, left))}%`,
                    top: `${Math.min(100, Math.max(0, top))}%`,
                    backgroundColor: aqiColor(s.overall_aqi),
                  }}
                >
                  <div className="pointer-events-none absolute bottom-4 left-1/2 z-10 hidden w-52 -translate-x-1/2 rounded-md bg-secondary p-2 text-xs text-white shadow-lg group-hover:block">
                    <div className="font-medium">{s.station}</div>
                    <div>
                      {s.city}, {s.state}
                    </div>
                    <div>
                      AQI {formatNumber(s.overall_aqi, 0)} ·{" "}
                      {s.overall_aqi_category ?? "unavailable"}
                    </div>
                  </div>
                </div>
              );
            })}
            {mapped.length === 0 && (
              <div className="absolute inset-0 flex items-center justify-center text-sm text-muted">
                No stations with coordinates for this filter.
              </div>
            )}
          </div>
          <div className="mt-3 flex flex-wrap gap-3 text-xs text-muted">
            {[
              ["Good", "#22c55e"],
              ["Satisfactory", "#84cc16"],
              ["Moderate", "#eab308"],
              ["Poor", "#f97316"],
              ["Very Poor", "#ef4444"],
              ["Severe", "#b91c1c"],
              ["No AQI", "#94a3b8"],
            ].map(([label, colour]) => (
              <span key={label} className="flex items-center gap-1">
                <span
                  className="inline-block h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: colour }}
                />
                {label}
              </span>
            ))}
          </div>
        </Card>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {visible.map((s) => (
            <Card
              key={s.station}
              className="h-full p-4"
              style={{ borderLeft: `4px solid ${aqiColor(s.overall_aqi)}` }}
            >
              <div className="flex items-start gap-3">
                <div
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md text-xs font-bold text-white"
                  style={{ backgroundColor: aqiColor(s.overall_aqi) }}
                >
                  {s.overall_aqi != null ? formatNumber(s.overall_aqi, 0) : "—"}
                </div>
                <div className="min-w-0">
                  <p className="truncate font-medium">{s.station}</p>
                  <p className="text-xs text-muted">
                    {s.city}, {s.state}
                  </p>
                  <p className="mt-1 text-xs text-muted">
                    {s.n_pollutants} pollutants · {s.overall_aqi_category ?? "no AQI"}
                  </p>
                </div>
              </div>
            </Card>
          ))}
        </div>

        <div className="border-t border-gray-200 pt-8">
          <h3 className="mb-3 font-semibold">Map Data</h3>
          <p className="text-muted">
            {stations.length} monitoring stations ·{" "}
            {new Set(stations.map((s) => s.state)).size} states/UTs · CPCB via
            data.gov.in
          </p>
        </div>
      </div>
    </section>
  );
}
