"use client";

import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Card } from "@/components/card";
import { ErrorBanner, Loading } from "@/components/feedback";
import { apiGet, Coverage, formatDateTime } from "@/lib/api";

function StatCard({ value, label }: { value: number | string; label: string }) {
  return (
    <Card className="p-6 text-center">
      <div className="text-3xl font-bold text-primary">{value}</div>
      <div className="mt-1 text-muted">{label}</div>
    </Card>
  );
}

export default function HomePage() {
  const [coverage, setCoverage] = useState<Coverage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setCoverage(await apiGet<Coverage>("/coverage"));
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <Loading label="Loading coverage..." />;

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        {error && <ErrorBanner message={error} onRetry={load} />}

        <header className="mb-12 grid grid-cols-1 items-center gap-8 md:grid-cols-2">
          <div>
            <h1 className="text-5xl font-bold text-primary md:text-6xl">
              India Air Quality Analytics
            </h1>
            <p className="mt-3 text-lg text-muted">
              Nationwide air pollution analysis through real-time CPCB data,
              interactive charts, and geographical visualization.
            </p>
            <div className="mt-5 flex flex-wrap gap-3">
              <Link href="/live-aqi" className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-blue-800">
                Live AQI Tracker
              </Link>
              <Link href="/dashboard" className="rounded-md border border-primary px-4 py-2 text-sm font-medium text-primary hover:bg-blue-50">
                Explore Dashboard
              </Link>
              <Link href="/map" className="rounded-md border border-primary px-4 py-2 text-sm font-medium text-primary hover:bg-blue-50">
                Explore India Map
              </Link>
            </div>
          </div>
          <div className="relative">
            <Image
              src="/hero-air-quality.svg"
              alt="Hazy sunrise over an Indian city skyline"
              width={500}
              height={400}
              unoptimized
              priority
              className="rounded-lg shadow-2xl"
            />
            {coverage && (
              <div className="absolute -bottom-2 -right-2 rounded-lg bg-white/95 p-3 text-sm shadow">
                <div className="font-semibold text-primary">
                  {coverage.n_stations} stations
                </div>
                <div className="text-muted">
                  {coverage.n_states} states · {coverage.n_cities} cities
                </div>
              </div>
            )}
          </div>
        </header>

        {coverage && (
          <>
            <div className="mb-12 grid grid-cols-2 gap-4 md:grid-cols-4">
              <StatCard value={coverage.n_states} label="Reporting States/UTs" />
              <StatCard value={coverage.n_cities} label="Reporting Cities" />
              <StatCard value={coverage.n_stations} label="Reporting Stations" />
              <StatCard value={coverage.n_records.toLocaleString("en-IN")} label="Observations" />
            </div>

            <div className="mb-12 grid grid-cols-1 gap-8 md:grid-cols-2">
              <Card>
                <h2 className="mb-4 text-xl font-semibold">Dataset Coverage</h2>
                <ul className="space-y-3 text-muted">
                  <li>{coverage.n_states} States &amp; Union Territories</li>
                  <li>{coverage.n_cities} cities with monitoring stations</li>
                  <li>{coverage.n_stations} reporting stations</li>
                  <li>
                    {coverage.pollutants.length} pollutants tracked:{" "}
                    {coverage.pollutants.join(", ")}
                  </li>
                  <li>Live hourly data from CPCB via data.gov.in</li>
                  <li>
                    Latest observation:{" "}
                    <span className="font-medium text-secondary">
                      {formatDateTime(coverage.latest_timestamp)}
                    </span>
                  </li>
                </ul>
              </Card>
              <Card>
                <h2 className="mb-4 text-xl font-semibold">Key Features</h2>
                <ul className="space-y-3 text-muted">
                  <li>Live AQI tracker with city search and browser geolocation</li>
                  <li>Interactive station map with AQI colour coding</li>
                  <li>State-wise and city-wise air quality analysis</li>
                  <li>CPCB-compliant AQI methodology</li>
                  <li>Observation history and data-quality flags</li>
                  <li>Pollutant distribution statistics</li>
                  <li>Filterable data explorer with CSV export</li>
                  <li>Mean, median and standard-deviation analysis</li>
                </ul>
              </Card>
            </div>
          </>
        )}

        <div className="border-t border-gray-200 pt-8">
          <h3 className="mb-3 font-semibold">Data Source</h3>
          <p className="text-muted">
            Real-time Air Quality Index from various locations · Central Pollution
            Control Board (CPCB) · Ministry of Environment, Forest and Climate Change
            · Open Government Data Platform India (data.gov.in) · Government Open Data
            License - India (GODL)
          </p>
          {coverage && (
            <p className="mt-2 text-xs text-muted">
              Last retrieved: {formatDateTime(coverage.latest_timestamp)} ·{" "}
              {coverage.n_records.toLocaleString("en-IN")} observations
              {coverage.stale && " · snapshot is older than 2 hours"}
            </p>
          )}
        </div>
      </div>
    </section>
  );
}
