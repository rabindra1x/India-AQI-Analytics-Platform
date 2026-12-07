"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Card } from "@/components/card";
import { ErrorBanner, Loading } from "@/components/feedback";
import { apiGet, CityDetail, formatNumber } from "@/lib/api";

interface CityRow {
  state: string;
  city: string;
  n_stations: number;
  n_records: number;
}

export default function CityAnalysisPage() {
  const [cities, setCities] = useState<CityRow[]>([]);
  const [stateFilter, setStateFilter] = useState("All");
  const [selectedKey, setSelectedKey] = useState("");
  const [detail, setDetail] = useState<CityDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");

  const loadDetail = useCallback(async (city: string, state?: string) => {
    if (!city) return;
    setDetailLoading(true);
    setError("");
    try {
      const query = state ? `?state=${encodeURIComponent(state)}` : "";
      setDetail(
        await apiGet<CityDetail>(
          `/analytics/city/${encodeURIComponent(city)}${query}`
        )
      );
    } catch (exc) {
      setDetail(null);
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const loadCities = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const rows = await apiGet<CityRow[]>("/analytics/city");
      setCities(rows);
      const first = rows[0];
      if (first) {
        setSelectedKey(`${first.state}||${first.city}`);
        await loadDetail(first.city, first.state);
      }
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }, [loadDetail]);

  useEffect(() => {
    loadCities();
  }, [loadCities]);

  const states = useMemo(
    () => Array.from(new Set(cities.map((c) => c.state))).sort(),
    [cities]
  );

  const visibleCities = useMemo(() => {
    const rows =
      stateFilter === "All"
        ? cities
        : cities.filter((c) => c.state === stateFilter);
    return [...rows].sort((a, b) => a.city.localeCompare(b.city));
  }, [cities, stateFilter]);

  if (loading) return <Loading label="Loading cities..." />;

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        <h1 className="mb-6 text-4xl font-bold text-primary">City-wise Analysis</h1>

        {error && <ErrorBanner message={error} onRetry={loadCities} />}

        <Card className="mb-8">
          <div className="flex flex-wrap items-end gap-4">
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-secondary">State / UT</span>
              <select
                value={stateFilter}
                onChange={(e) => setStateFilter(e.target.value)}
                className="min-w-48 rounded-md border border-gray-300 px-3 py-2"
              >
                <option value="All">All states</option>
                {states.map((state) => (
                  <option key={state} value={state}>
                    {state}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-secondary">City</span>
              <select
                value={selectedKey}
                onChange={(e) => {
                  setSelectedKey(e.target.value);
                  const [state, city] = e.target.value.split("||");
                  loadDetail(city, state);
                }}
                className="min-w-64 rounded-md border border-gray-300 px-3 py-2"
              >
                {visibleCities.map((row) => {
                  const key = `${row.state}||${row.city}`;
                  return (
                    <option key={key} value={key}>
                      {row.city} — {row.state} ({row.n_stations} stations)
                    </option>
                  );
                })}
              </select>
            </label>
            <p className="text-sm text-muted">
              {visibleCities.length} of {cities.length} cities
            </p>
          </div>
        </Card>

        {detailLoading && <Loading label="Loading city data..." />}

        {!detailLoading && detail && (
          <>
            <div className="mb-6 grid grid-cols-2 gap-4">
              <Card className="p-4 text-center">
                <div className="text-2xl font-bold text-primary">{detail.n_stations}</div>
                <div className="text-sm text-muted">Monitoring stations</div>
              </Card>
              <Card className="p-4 text-center">
                <div className="text-2xl font-bold text-primary">
                  {detail.n_records.toLocaleString("en-IN")}
                </div>
                <div className="text-sm text-muted">Observations</div>
              </Card>
            </div>

            <Card className="mb-8 overflow-x-auto">
              <h3 className="mb-3 font-semibold">
                {detail.city} — pollutant summary
              </h3>
              <table className="w-full min-w-[640px] text-sm">
                <thead>
                  <tr className="border-b border-gray-200 text-left text-muted">
                    <th className="py-2 pr-4">Pollutant</th>
                    <th className="py-2 pr-4">Unit</th>
                    <th className="py-2 pr-4">Mean</th>
                    <th className="py-2 pr-4">Median</th>
                    <th className="py-2 pr-4">Min</th>
                    <th className="py-2 pr-4">Max</th>
                    <th className="py-2 pr-4">Valid / Total</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.pollutants.map((p) => (
                    <tr key={p.pollutant} className="border-b border-gray-100">
                      <td className="py-2 pr-4 font-medium">{p.pollutant}</td>
                      <td className="py-2 pr-4 text-muted">{p.unit}</td>
                      <td className="py-2 pr-4">{formatNumber(p.mean)}</td>
                      <td className="py-2 pr-4">{formatNumber(p.median)}</td>
                      <td className="py-2 pr-4">{formatNumber(p.min)}</td>
                      <td className="py-2 pr-4">{formatNumber(p.max)}</td>
                      <td className="py-2 pr-4 text-muted">
                        {p.n_valid} / {p.n_records}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>

            <Card>
              <h3 className="mb-3 font-semibold">Monitoring stations</h3>
              <ul className="space-y-2 text-sm text-muted">
                {detail.stations.map((s) => (
                  <li key={s.station_name}>
                    {s.station_name}
                    {s.latitude != null && s.longitude != null && (
                      <span className="ml-2 text-xs">
                        ({s.latitude.toFixed(4)}, {s.longitude.toFixed(4)})
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </Card>
          </>
        )}

        <div className="border-t border-gray-200 pt-8">
          <h3 className="mb-3 font-semibold">Data Freshness</h3>
          <p className="text-muted">
            City values are station-level CPCB measurements aggregated to city level.
          </p>
        </div>
      </div>
    </section>
  );
}
