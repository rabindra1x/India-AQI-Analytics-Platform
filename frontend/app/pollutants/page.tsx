"use client";

import { useCallback, useEffect, useState } from "react";
import { Card } from "@/components/card";
import { ErrorBanner, Loading } from "@/components/feedback";
import { apiGet, formatNumber, PollutantStat } from "@/lib/api";

const POLLUTANT_NOTES: Record<string, string> = {
  "PM2.5": "Fine particulate matter smaller than 2.5 µm. Primary driver of health risk.",
  PM10: "Coarse particulate matter smaller than 10 µm (dust, smoke).",
  NO2: "Nitrogen dioxide, mainly from vehicle and industrial combustion.",
  SO2: "Sulphur dioxide, mainly from coal and fuel-oil combustion.",
  CO: "Carbon monoxide from incomplete combustion. The source does not declare its unit, so CO is shown but excluded from the AQI.",
  O3: "Ground-level ozone, formed photochemically from NOx and VOCs.",
  NH3: "Ammonia, mainly from agriculture and waste.",
  Pb: "Lead, a toxic heavy metal from industrial sources.",
};

export default function PollutantsPage() {
  const [pollutants, setPollutants] = useState<string[]>([]);
  const [selected, setSelected] = useState("");
  const [stats, setStats] = useState<PollutantStat | null>(null);
  const [loading, setLoading] = useState(true);
  const [statsLoading, setStatsLoading] = useState(false);
  const [error, setError] = useState("");

  const loadStats = useCallback(async (pollutant: string) => {
    if (!pollutant) return;
    setStatsLoading(true);
    setError("");
    try {
      setStats(
        await apiGet<PollutantStat>(
          `/pollutants/${encodeURIComponent(pollutant)}/stats`
        )
      );
    } catch (exc) {
      setStats(null);
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setStatsLoading(false);
    }
  }, []);

  const loadPollutants = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const rows = await apiGet<string[]>("/pollutants");
      setPollutants(rows);
      const first = rows[0] ?? "";
      setSelected(first);
      if (first) await loadStats(first);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }, [loadStats]);

  useEffect(() => {
    loadPollutants();
  }, [loadPollutants]);

  if (loading) return <Loading label="Loading pollutants..." />;

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        <h1 className="mb-6 text-4xl font-bold text-primary">Pollutant Analysis</h1>

        {error && <ErrorBanner message={error} onRetry={loadPollutants} />}

        <Card className="mb-8">
          <h3 className="mb-3 font-semibold">Select Pollutant</h3>
          <div className="flex flex-wrap gap-2">
            {pollutants.map((pollutant) => (
              <button
                key={pollutant}
                type="button"
                onClick={() => {
                  setSelected(pollutant);
                  loadStats(pollutant);
                }}
                className={
                  selected === pollutant
                    ? "rounded-md bg-primary px-3 py-1 text-sm text-white"
                    : "rounded-md border border-gray-300 px-3 py-1 text-sm hover:bg-gray-50"
                }
              >
                {pollutant}
              </button>
            ))}
          </div>
        </Card>

        {statsLoading && <Loading label="Loading pollutant statistics..." />}

        {!statsLoading && stats && (
          <>
            <Card className="mb-6">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="text-xl font-semibold">
                  {stats.pollutant} — national statistics
                </h3>
                <span className="text-sm text-muted">{stats.unit}</span>
              </div>
              <p className="mt-2 text-sm text-muted">
                {POLLUTANT_NOTES[stats.pollutant] ?? "Air pollutant measured by CPCB."}
              </p>
            </Card>

            <div className="mb-8 grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-6">
              {[
                ["Mean", stats.mean],
                ["Median", stats.median],
                ["Minimum", stats.min],
                ["Maximum", stats.max],
                ["Std. deviation", stats.std],
                ["Valid readings", stats.n_valid],
              ].map(([label, value]) => (
                <Card key={String(label)} className="p-4 text-center">
                  <div className="text-2xl font-bold text-primary">
                    {typeof value === "number" ? formatNumber(value) : value}
                  </div>
                  <div className="mt-1 text-sm text-muted">{label}</div>
                </Card>
              ))}
            </div>

            <Card className="mb-8">
              <h3 className="mb-3 font-semibold">Record coverage</h3>
              <p className="text-sm text-muted">
                {stats.n_valid} of {stats.n_records} records have a valid concentration
                ({formatNumber((stats.n_valid / Math.max(stats.n_records, 1)) * 100, 1)}
                %). Missing or non-numeric readings are retained in the dataset and
                flagged by the validation pipeline rather than silently dropped.
              </p>
            </Card>
          </>
        )}

        <div className="border-t border-gray-200 pt-8">
          <h3 className="mb-3 font-semibold">Methodology</h3>
          <p className="text-sm text-muted">
            CPCB National AQI methodology: sub-indices use linear interpolation within
            health breakpoints; the overall AQI is the worst valid sub-index. Official
            AQI requires at least three pollutants including PM2.5 or PM10, and at least
            16 hours of data. This live snapshot is labelled indicative for that reason.
          </p>
          <p className="mt-2 text-xs text-muted">
            Breakpoints: airquality.cpcb.gov.in/ccr_docs/How_AQI_Calculated.pdf
          </p>
        </div>
      </div>
    </section>
  );
}
