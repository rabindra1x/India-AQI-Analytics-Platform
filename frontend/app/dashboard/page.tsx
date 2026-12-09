"use client";

import { useCallback, useEffect, useState } from "react";
import { Card } from "@/components/card";
import { ErrorBanner, Loading } from "@/components/feedback";
import {
  apiGet,
  aqiColor,
  Coverage,
  formatDateTime,
  formatNumber,
  PollutantStat,
  StateOverview,
  StationAQI,
} from "@/lib/api";

export default function DashboardPage() {
  const [coverage, setCoverage] = useState<Coverage | null>(null);
  const [states, setStates] = useState<StateOverview[]>([]);
  const [pollutants, setPollutants] = useState<PollutantStat[]>([]);
  const [stations, setStations] = useState<StationAQI[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [visitDate, setVisitDate] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [cov, stateRows, pollutantRows, stationRows] = await Promise.all([
        apiGet<Coverage>("/coverage"),
        apiGet<StateOverview[]>("/analytics/state"),
        apiGet<PollutantStat[]>("/analytics/pollutants"),
        apiGet<StationAQI[]>("/aqi/stations?limit=1000"),
      ]);
      setCoverage(cov);
      setStates(stateRows);
      setPollutants(pollutantRows);
      setStations(stationRows);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // Shown in the Data Freshness section. Set after mount so every visit
  // displays that day's date without a server/client hydration mismatch.
  useEffect(() => {
    setVisitDate(
      new Date().toLocaleDateString("en-IN", {
        weekday: "long",
        day: "numeric",
        month: "long",
        year: "numeric",
      })
    );
  }, []);

  if (loading) return <Loading label="Loading national dashboard..." />;

  const pm25 = pollutants.find((p) => p.pollutant === "PM2.5");
  const pm10 = pollutants.find((p) => p.pollutant === "PM10");
  const topStates = [...states]
    .filter((s) => s.pm25_avg != null)
    .sort((a, b) => (b.pm25_avg ?? 0) - (a.pm25_avg ?? 0))
    .slice(0, 5);
  const topStations = stations
    .filter((s) => s.overall_aqi != null)
    .slice(0, 5);

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        <h1 className="mb-6 text-4xl font-bold text-primary">National Dashboard</h1>

        {error && <ErrorBanner message={error} onRetry={load} />}

        <div className="mb-8 grid grid-cols-2 gap-4 md:grid-cols-4">
          <Card className="p-4">
            <div className="text-2xl font-bold text-primary">{coverage?.n_states ?? "—"}</div>
            <div className="mt-1 text-muted">Reporting States/UTs</div>
          </Card>
          <Card className="p-4">
            <div className="text-2xl font-bold text-primary">{coverage?.n_cities ?? "—"}</div>
            <div className="mt-1 text-muted">Reporting Cities</div>
          </Card>
          <Card className="p-4">
            <div className="text-2xl font-bold text-primary">{coverage?.n_stations ?? "—"}</div>
            <div className="mt-1 text-muted">Reporting Stations</div>
          </Card>
          <Card className="p-4">
            <div className="text-2xl font-bold text-primary">
              {coverage ? coverage.n_records.toLocaleString("en-IN") : "—"}
            </div>
            <div className="mt-1 text-muted">Observations</div>
          </Card>
        </div>

        <div className="mb-8 grid grid-cols-1 gap-4 md:grid-cols-2">
          <Card>
            <h3 className="mb-3 font-semibold">PM2.5 National Average</h3>
            <div className="text-2xl font-bold">
              {formatNumber(pm25?.mean)} {pm25?.unit ?? "µg/m³"}
            </div>
            <div className="text-muted">
              Median {formatNumber(pm25?.median)} · {pm25?.n_valid ?? 0} valid readings
            </div>
          </Card>
          <Card>
            <h3 className="mb-3 font-semibold">PM10 National Average</h3>
            <div className="text-2xl font-bold">
              {formatNumber(pm10?.mean)} {pm10?.unit ?? "µg/m³"}
            </div>
            <div className="text-muted">
              Median {formatNumber(pm10?.median)} · {pm10?.n_valid ?? 0} valid readings
            </div>
          </Card>
        </div>

        <div className="mb-8 grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Card>
            <h3 className="mb-3 font-semibold">Highest PM2.5 by State</h3>
            {topStates.length === 0 ? (
              <p className="text-muted">No PM2.5 data available.</p>
            ) : (
              <ul className="space-y-2 text-muted">
                {topStates.map((s) => (
                  <li key={s.state} className="flex items-center justify-between gap-3">
                    <span>{s.state}</span>
                    <span className="font-medium text-secondary">
                      {formatNumber(s.pm25_avg)} µg/m³
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <h3 className="mb-3 font-semibold">Highest Indicative AQI Stations</h3>
            {topStations.length === 0 ? (
              <p className="text-muted">No station AQI data available.</p>
            ) : (
              <ul className="space-y-2 text-muted">
                {topStations.map((s) => (
                  <li key={s.station} className="flex items-center justify-between gap-3">
                    <span className="truncate">
                      {s.station}
                      <span className="block text-xs">
                        {s.city}, {s.state}
                      </span>
                    </span>
                    <span
                      className="shrink-0 rounded px-2 py-0.5 text-xs font-semibold text-white"
                      style={{ backgroundColor: aqiColor(s.overall_aqi) }}
                    >
                      {formatNumber(s.overall_aqi, 0)} · {s.overall_aqi_category}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        <Card>
          <h3 className="mb-2 font-semibold">About the AQI shown</h3>
          <p className="text-sm text-muted">
            Overall AQI is the worst pollutant sub-index, per CPCB methodology. This
            dataset is a single live snapshot, so the official 16-hour averaging rule
            cannot be met; values are therefore labelled <em>indicative</em>. The API
            exposes an <code className="rounded bg-gray-100 px-1">aqi_data_sufficient</code>{" "}
            flag for consumers that require the strict rule.
          </p>
        </Card>

        <div className="border-t border-gray-200 pt-8">
          <h3 className="mb-3 font-semibold">Data Freshness</h3>
          <p className="text-muted">
            Current date:{" "}
            <span className="font-medium text-secondary">{visitDate || "—"}</span>
          </p>
          <p className="mt-1 text-muted">
            Latest snapshot: {formatDateTime(coverage?.latest_timestamp)} ·{" "}
            {coverage?.stale ? "older than 2 hours" : "fresh"} · Data retrieved via
            CPCB API
          </p>
        </div>
      </div>
    </section>
  );
}
