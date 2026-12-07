"use client";

import { useCallback, useEffect, useState } from "react";
import { Card } from "@/components/card";
import { ErrorBanner, EmptyState, Loading } from "@/components/feedback";
import {
  apiGet,
  formatDateTime,
  formatNumber,
  Observation,
  ObservationPage,
  TrendPoint,
} from "@/lib/api";

export default function HistoricalPage() {
  const [pollutants, setPollutants] = useState<string[]>([]);
  const [pollutant, setPollutant] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [records, setRecords] = useState<Observation[]>([]);
  const [total, setTotal] = useState(0);
  const [trend, setTrend] = useState<TrendPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ limit: "100" });
      if (pollutant) params.set("pollutant", pollutant);
      if (fromDate) params.set("from_date", fromDate);
      if (toDate) params.set("to_date", `${toDate}T23:59:59`);
      const query = params.toString();

      const trendParams = new URLSearchParams();
      if (pollutant) trendParams.set("pollutant", pollutant);

      const [page, points] = await Promise.all([
        apiGet<ObservationPage>(`/air-quality/historical?${query}`),
        apiGet<TrendPoint[]>(`/analytics/trends?${trendParams.toString()}`),
      ]);
      setRecords(page.records);
      setTotal(page.total);
      setTrend(points);
    } catch (exc) {
      setRecords([]);
      setTotal(0);
      setTrend([]);
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }, [pollutant, fromDate, toDate]);

  useEffect(() => {
    apiGet<string[]>("/pollutants")
      .then(setPollutants)
      .catch(() => setPollutants([]));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        <h1 className="mb-6 text-4xl font-bold text-primary">Historical Data</h1>

        {error && <ErrorBanner message={error} onRetry={load} />}

        <Card className="mb-6">
          <div className="flex flex-wrap items-end gap-4">
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-secondary">Pollutant</span>
              <select
                value={pollutant}
                onChange={(e) => setPollutant(e.target.value)}
                className="min-w-40 rounded-md border border-gray-300 px-3 py-2"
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
              <span className="font-medium text-secondary">From (UTC date)</span>
              <input
                type="date"
                value={fromDate}
                onChange={(e) => setFromDate(e.target.value)}
                className="rounded-md border border-gray-300 px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-secondary">To (UTC date)</span>
              <input
                type="date"
                value={toDate}
                onChange={(e) => setToDate(e.target.value)}
                className="rounded-md border border-gray-300 px-3 py-2"
              />
            </label>
            <button
              type="button"
              onClick={() => {
                setPollutant("");
                setFromDate("");
                setToDate("");
              }}
              className="rounded-md border border-gray-300 px-3 py-2 text-sm hover:bg-gray-50"
            >
              Reset
            </button>
          </div>
        </Card>

        {loading ? (
          <Loading label="Loading observations..." />
        ) : (
          <>
            <Card className="mb-6">
              <h3 className="mb-2 font-semibold">Snapshot overview</h3>
              <p className="text-sm text-muted">
                {total.toLocaleString("en-IN")} matching observations. This dataset is
                a live CPCB snapshot, so a full historical time series requires repeated
                ingestion over time. No values are fabricated for missing periods.
              </p>
              {trend.length > 0 && (
                <ul className="mt-3 space-y-1 text-sm text-muted">
                  {trend.map((point) => (
                    <li key={point.timestamp}>
                      {formatDateTime(point.timestamp)} — average{" "}
                      {formatNumber(point.avg_value)} (all selected pollutants)
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            {records.length === 0 ? (
              <EmptyState title="No observations match these filters.">
                Try clearing the date range or selecting a different pollutant.
              </EmptyState>
            ) : (
              <Card className="overflow-x-auto">
                <table className="w-full min-w-[900px] text-sm">
                  <thead>
                    <tr className="border-b border-gray-200 text-left text-muted">
                      <th className="py-2 pr-4">Timestamp (IST)</th>
                      <th className="py-2 pr-4">State</th>
                      <th className="py-2 pr-4">City</th>
                      <th className="py-2 pr-4">Station</th>
                      <th className="py-2 pr-4">Pollutant</th>
                      <th className="py-2 pr-4">Value</th>
                      <th className="py-2 pr-4">Unit</th>
                      <th className="py-2 pr-4">Quality</th>
                    </tr>
                  </thead>
                  <tbody>
                    {records.map((r) => (
                      <tr
                        key={r.observation_id}
                        className="border-b border-gray-100"
                      >
                        <td className="py-2 pr-4 whitespace-nowrap">
                          {formatDateTime(r.timestamp)}
                        </td>
                        <td className="py-2 pr-4">{r.state}</td>
                        <td className="py-2 pr-4">{r.city}</td>
                        <td className="py-2 pr-4">{r.station_name}</td>
                        <td className="py-2 pr-4 font-medium">{r.pollutant}</td>
                        <td className="py-2 pr-4">
                          {formatNumber(r.pollutant_value)}
                        </td>
                        <td className="py-2 pr-4 text-muted">{r.unit ?? "—"}</td>
                        <td className="py-2 pr-4 text-muted">
                          {r.data_quality_status ?? "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            )}
          </>
        )}

        <div className="border-t border-gray-200 pt-8">
          <h3 className="mb-3 font-semibold">Historical Coverage</h3>
          <p className="text-muted">
            The source resource is a real-time snapshot. Persisted data grows as the
            ingestion job runs on a schedule; the freshness report in{" "}
            <code className="rounded bg-gray-100 px-1">
              data/metadata/freshness_report.json
            </code>{" "}
            tracks its currency.
          </p>
        </div>
      </div>
    </section>
  );
}
