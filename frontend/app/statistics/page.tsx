"use client";

import { useCallback, useEffect, useState } from "react";
import { Card } from "@/components/card";
import { ErrorBanner, Loading } from "@/components/feedback";
import {
  apiGet,
  formatNumber,
  NationalStats,
  PollutantStat,
  ValidationReport,
} from "@/lib/api";

export default function StatisticsPage() {
  const [national, setNational] = useState<NationalStats | null>(null);
  const [pollutants, setPollutants] = useState<PollutantStat[]>([]);
  const [quality, setQuality] = useState<ValidationReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [stats, pollutantRows, qualityReport] = await Promise.all([
        apiGet<NationalStats>("/analytics/national"),
        apiGet<PollutantStat[]>("/analytics/pollutants"),
        apiGet<ValidationReport>("/data/quality").catch(() => null),
      ]);
      setNational(stats);
      setPollutants(pollutantRows);
      setQuality(qualityReport);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <Loading label="Loading statistics..." />;

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        <h1 className="mb-6 text-4xl font-bold text-primary">Statistical Analysis</h1>

        {error && <ErrorBanner message={error} onRetry={load} />}

        <div className="mb-8 grid grid-cols-2 gap-4 md:grid-cols-5">
          {[
            ["Observations", national?.n_records],
            ["States/UTs", national?.n_states],
            ["Cities", national?.n_cities],
            ["Stations", national?.n_stations],
            ["Pollutants", national?.pollutants.length],
          ].map(([label, value]) => (
            <Card key={String(label)} className="p-4 text-center">
              <div className="text-2xl font-bold text-primary">
                {typeof value === "number" ? value.toLocaleString("en-IN") : "—"}
              </div>
              <div className="mt-1 text-sm text-muted">{label}</div>
            </Card>
          ))}
        </div>

        <Card className="mb-6 overflow-x-auto">
          <h3 className="mb-3 font-semibold">Pollutant Statistics (National)</h3>
          <table className="w-full min-w-[760px] text-sm">
            <thead>
              <tr className="border-b border-gray-200 text-left text-muted">
                <th className="py-2 pr-4">Pollutant</th>
                <th className="py-2 pr-4">Unit</th>
                <th className="py-2 pr-4">Mean</th>
                <th className="py-2 pr-4">Median</th>
                <th className="py-2 pr-4">Min</th>
                <th className="py-2 pr-4">Max</th>
                <th className="py-2 pr-4">Std. dev</th>
                <th className="py-2 pr-4">Valid / Total</th>
              </tr>
            </thead>
            <tbody>
              {pollutants.map((p) => (
                <tr key={p.pollutant} className="border-b border-gray-100">
                  <td className="py-2 pr-4 font-medium">{p.pollutant}</td>
                  <td className="py-2 pr-4 text-muted">{p.unit}</td>
                  <td className="py-2 pr-4">{formatNumber(p.mean)}</td>
                  <td className="py-2 pr-4">{formatNumber(p.median)}</td>
                  <td className="py-2 pr-4">{formatNumber(p.min)}</td>
                  <td className="py-2 pr-4">{formatNumber(p.max)}</td>
                  <td className="py-2 pr-4">{formatNumber(p.std)}</td>
                  <td className="py-2 pr-4 text-muted">
                    {p.n_valid} / {p.n_records}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <Card className="mb-6">
          <h3 className="mb-3 font-semibold">Data Quality</h3>
          {quality ? (
            <>
              <div className="mb-3 grid grid-cols-2 gap-4 md:grid-cols-4">
                <div>
                  <div className="text-xl font-bold text-primary">
                    {quality.total_rows.toLocaleString("en-IN")}
                  </div>
                  <div className="text-sm text-muted">Total rows</div>
                </div>
                <div>
                  <div className="text-xl font-bold text-green-700">
                    {quality.valid_rows.toLocaleString("en-IN")}
                  </div>
                  <div className="text-sm text-muted">Valid</div>
                </div>
                <div>
                  <div className="text-xl font-bold text-amber-700">
                    {quality.flagged_rows.toLocaleString("en-IN")}
                  </div>
                  <div className="text-sm text-muted">Flagged (retained)</div>
                </div>
                <div>
                  <div className="text-xl font-bold text-primary">
                    {formatNumber(
                      (quality.flagged_rows / Math.max(quality.total_rows, 1)) * 100,
                      1
                    )}
                    %
                  </div>
                  <div className="text-sm text-muted">Flag rate</div>
                </div>
              </div>
              <ul className="space-y-1 text-sm text-muted">
                {Object.entries(quality.flag_breakdown).map(([name, count]) => (
                  <li key={name}>
                    {name.replace(/^qc_/, "").replace(/_/g, " ")}: {count}
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-muted">{quality.rules}</p>
            </>
          ) : (
            <p className="text-sm text-muted">
              Validation report is not available. Run{" "}
              <code className="rounded bg-gray-100 px-1">
                scripts/validate_dataset.py
              </code>
              .
            </p>
          )}
        </Card>

        <Card>
          <h3 className="mb-3 font-semibold">Statistical Methods</h3>
          <ul className="space-y-2 text-sm text-muted">
            <li>Mean: arithmetic average of valid observations per pollutant.</li>
            <li>Median: middle value of sorted observations; robust to outliers.</li>
            <li>Standard deviation: square root of population variance.</li>
            <li>Min/Max: observed minimum and maximum values per pollutant.</li>
            <li>Valid count: records where pollutant_value is not null.</li>
          </ul>
        </Card>
      </div>
    </section>
  );
}
