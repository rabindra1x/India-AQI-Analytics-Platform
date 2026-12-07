"use client";

import { useCallback, useEffect, useState } from "react";
import { Card } from "@/components/card";
import { ErrorBanner, Loading } from "@/components/feedback";
import { apiGet, formatNumber, StateDetail } from "@/lib/api";

export default function StateAnalysisPage() {
  const [states, setStates] = useState<string[]>([]);
  const [selectedState, setSelectedState] = useState("");
  const [detail, setDetail] = useState<StateDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");

  const loadDetail = useCallback(async (state: string) => {
    if (!state) return;
    setDetailLoading(true);
    setError("");
    try {
      setDetail(
        await apiGet<StateDetail>(
          `/analytics/state/${encodeURIComponent(state)}`
        )
      );
    } catch (exc) {
      setDetail(null);
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const loadStates = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const rows = await apiGet<string[]>("/states");
      setStates(rows);
      const first = rows[0] ?? "";
      setSelectedState(first);
      if (first) await loadDetail(first);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }, [loadDetail]);

  useEffect(() => {
    loadStates();
  }, [loadStates]);

  if (loading) return <Loading label="Loading states..." />;

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        <h1 className="mb-6 text-4xl font-bold text-primary">State-wise Analysis</h1>

        {error && <ErrorBanner message={error} onRetry={loadStates} />}

        <Card className="mb-8">
          <h3 className="mb-3 font-semibold">Select State / UT</h3>
          <div className="flex flex-wrap gap-2">
            {states.map((state) => (
              <button
                key={state}
                type="button"
                onClick={() => {
                  setSelectedState(state);
                  loadDetail(state);
                }}
                className={
                  selectedState === state
                    ? "rounded-md bg-primary px-3 py-1 text-sm text-white"
                    : "rounded-md border border-gray-300 px-3 py-1 text-sm hover:bg-gray-50"
                }
              >
                {state}
              </button>
            ))}
          </div>
        </Card>

        {detailLoading && <Loading label="Loading state data..." />}

        {!detailLoading && detail && (
          <>
            <div className="mb-6 grid grid-cols-3 gap-4">
              <Card className="p-4 text-center">
                <div className="text-2xl font-bold text-primary">{detail.n_stations}</div>
                <div className="text-sm text-muted">Stations</div>
              </Card>
              <Card className="p-4 text-center">
                <div className="text-2xl font-bold text-primary">{detail.n_cities}</div>
                <div className="text-sm text-muted">Cities</div>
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
                Pollutant summary — {detail.state}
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
          </>
        )}

        <div className="border-t border-gray-200 pt-8">
          <h3 className="mb-3 font-semibold">Data Coverage</h3>
          <p className="text-muted">
            {states.length} states/UTs available · Real-time data from CPCB
          </p>
        </div>
      </div>
    </section>
  );
}
