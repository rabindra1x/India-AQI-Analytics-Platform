"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Card } from "@/components/card";
import { ErrorBanner, EmptyState, Loading } from "@/components/feedback";
import {
  apiGet,
  apiUrl,
  formatDateTime,
  formatNumber,
  ObservationPage,
} from "@/lib/api";

const PAGE_SIZE = 50;

export default function DataExplorerPage() {
  const [states, setStates] = useState<string[]>([]);
  const [cities, setCities] = useState<string[]>([]);
  const [pollutants, setPollutants] = useState<string[]>([]);

  const [state, setState] = useState("");
  const [city, setCity] = useState("");
  const [pollutant, setPollutant] = useState("");
  const [station, setStation] = useState("");
  const [offset, setOffset] = useState(0);

  const [page, setPage] = useState<ObservationPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      apiGet<string[]>("/states"),
      apiGet<string[]>("/pollutants"),
    ])
      .then(([stateRows, pollutantRows]) => {
        setStates(stateRows);
        setPollutants(pollutantRows);
      })
      .catch((exc) =>
        setError(exc instanceof Error ? exc.message : String(exc))
      );
  }, []);

  useEffect(() => {
    setCity("");
    if (!state) {
      setCities([]);
      return;
    }
    apiGet<string[]>(`/cities?state=${encodeURIComponent(state)}`)
      .then(setCities)
      .catch(() => setCities([]));
  }, [state]);

  const query = useMemo(() => {
    const params = new URLSearchParams({
      offset: String(offset),
      limit: String(PAGE_SIZE),
    });
    if (state) params.set("state", state);
    if (city) params.set("city", city);
    if (pollutant) params.set("pollutant", pollutant);
    if (station) params.set("station", station);
    return params.toString();
  }, [state, city, pollutant, station, offset]);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setPage(await apiGet<ObservationPage>(`/air-quality/latest?${query}`));
    } catch (exc) {
      setPage(null);
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }, [query]);

  useEffect(() => {
    load();
  }, [load]);

  const exportParams = useMemo(() => {
    const params = new URLSearchParams({ format: "csv" });
    if (state) params.set("state", state);
    if (city) params.set("city", city);
    if (pollutant) params.set("pollutant", pollutant);
    return params.toString();
  }, [state, city, pollutant]);

  const total = page?.total ?? 0;
  const records = page?.records ?? [];
  const pageNumber = Math.floor(offset / PAGE_SIZE) + 1;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-4xl font-bold text-primary">Data Explorer</h1>
          <a
            href={apiUrl(`/data/export?${exportParams}`)}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-blue-800"
          >
            Export CSV
          </a>
        </div>

        {error && <ErrorBanner message={error} onRetry={load} />}

        <Card className="mb-6">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-secondary">State</span>
              <select
                value={state}
                onChange={(e) => {
                  setState(e.target.value);
                  setOffset(0);
                }}
                className="rounded-md border border-gray-300 px-3 py-2"
              >
                <option value="">All states</option>
                {states.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-secondary">City</span>
              <select
                value={city}
                onChange={(e) => {
                  setCity(e.target.value);
                  setOffset(0);
                }}
                disabled={!state}
                className="rounded-md border border-gray-300 px-3 py-2 disabled:bg-gray-100"
              >
                <option value="">{state ? "All cities" : "Select a state first"}</option>
                {cities.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-secondary">Pollutant</span>
              <select
                value={pollutant}
                onChange={(e) => {
                  setPollutant(e.target.value);
                  setOffset(0);
                }}
                className="rounded-md border border-gray-300 px-3 py-2"
              >
                <option value="">All pollutants</option>
                {pollutants.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-secondary">Station contains</span>
              <input
                value={station}
                onChange={(e) => {
                  setStation(e.target.value);
                  setOffset(0);
                }}
                placeholder="e.g. Buxar"
                className="rounded-md border border-gray-300 px-3 py-2"
              />
            </label>
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
            <span>
              {total.toLocaleString("en-IN")} matching records
            </span>
            <button
              type="button"
              onClick={() => {
                setState("");
                setCity("");
                setPollutant("");
                setStation("");
                setOffset(0);
              }}
              className="rounded-md border border-gray-300 px-3 py-1 hover:bg-gray-50"
            >
              Clear filters
            </button>
          </div>
        </Card>

        {loading ? (
          <Loading label="Loading records..." />
        ) : records.length === 0 ? (
          <EmptyState title="No records match these filters.">
            Try a different state, pollutant or station name.
          </EmptyState>
        ) : (
          <Card className="overflow-x-auto">
            <table className="w-full min-w-[1000px] text-sm">
              <thead>
                <tr className="border-b border-gray-200 text-left text-muted">
                  <th className="py-2 pr-4">Timestamp (IST)</th>
                  <th className="py-2 pr-4">State</th>
                  <th className="py-2 pr-4">City</th>
                  <th className="py-2 pr-4">Station</th>
                  <th className="py-2 pr-4">Pollutant</th>
                  <th className="py-2 pr-4">Value</th>
                  <th className="py-2 pr-4">Unit</th>
                  <th className="py-2 pr-4">Indicative station AQI</th>
                  <th className="py-2 pr-4">Quality</th>
                </tr>
              </thead>
              <tbody>
                {records.map((r) => (
                  <tr key={r.observation_id} className="border-b border-gray-100">
                    <td className="whitespace-nowrap py-2 pr-4">
                      {formatDateTime(r.timestamp)}
                    </td>
                    <td className="py-2 pr-4">{r.state}</td>
                    <td className="py-2 pr-4">{r.city}</td>
                    <td className="py-2 pr-4">{r.station_name}</td>
                    <td className="py-2 pr-4 font-medium">{r.pollutant}</td>
                    <td className="py-2 pr-4">{formatNumber(r.pollutant_value)}</td>
                    <td className="py-2 pr-4 text-muted">{r.unit ?? "—"}</td>
                    <td className="py-2 pr-4">
                      {formatNumber(r.calculated_aqi, 0)}
                      {r.aqi_category ? ` · ${r.aqi_category}` : ""}
                    </td>
                    <td className="py-2 pr-4 text-muted">
                      {r.data_quality_status ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-sm">
              <span className="text-muted">
                Page {pageNumber} of {pageCount}
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                  className="rounded-md border border-gray-300 px-3 py-1 disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={offset + PAGE_SIZE >= total}
                  onClick={() => setOffset(offset + PAGE_SIZE)}
                  className="rounded-md border border-gray-300 px-3 py-1 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </Card>
        )}
      </div>
    </section>
  );
}
