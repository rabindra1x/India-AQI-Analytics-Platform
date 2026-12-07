"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/card";
import { apiGet, Coverage, formatDateTime } from "@/lib/api";

export default function AboutPage() {
  const [coverage, setCoverage] = useState<Coverage | null>(null);

  useEffect(() => {
    apiGet<Coverage>("/coverage")
      .then(setCoverage)
      .catch(() => setCoverage(null));
  }, []);

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl">
        <h1 className="mb-6 text-4xl font-bold text-primary">
          About &amp; Methodology
        </h1>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <h3 className="mb-3 font-semibold">Project: India Air Quality Analytics</h3>
            <p className="text-muted">
              Full-stack web platform for nationwide air pollution analysis using real
              CPCB data. Capstone-II project, IIT Patna.
            </p>
          </Card>

          <Card>
            <h3 className="mb-3 font-semibold">Data Source</h3>
            <p className="text-muted">
              Real-time Air Quality Index from various locations · CPCB · data.gov.in ·
              Resource ID: 3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69 · GODL license
            </p>
            {coverage && (
              <p className="mt-2 text-xs text-muted">
                Latest observation: {formatDateTime(coverage.latest_timestamp)}
              </p>
            )}
          </Card>

          <Card>
            <h3 className="mb-3 font-semibold">AQI Methodology</h3>
            <p className="text-muted">
              CPCB National AQI: each pollutant is mapped to a sub-index using the
              official health breakpoints; the overall AQI is the worst valid
              sub-index. The official calculation requires at least three pollutants
              including PM2.5 or PM10, and at least 16 hours of data.
            </p>
            <p className="mt-2 text-sm text-muted">
              Because this resource is a live snapshot rather than a 24-hour series,
              the 16-hour rule cannot be satisfied. The platform therefore reports an{" "}
              <strong>indicative</strong> AQI (worst sub-index) and keeps the
              data-sufficiency flag available in the API.
            </p>
          </Card>

          <Card>
            <h3 className="mb-3 font-semibold">Data Quality</h3>
            <p className="text-muted">
              Questionable readings are never silently deleted. The validation pipeline
              flags missing values, duplicates, invalid coordinates, negative values,
              outliers and inconsistent metadata; all rows remain in the dataset with
              their quality flags.
            </p>
          </Card>

          <Card className="lg:col-span-2">
            <h3 className="mb-3 font-semibold">Key Stats</h3>
            <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
              {[
                ["Observations", coverage?.n_records],
                ["Stations", coverage?.n_stations],
                ["Cities", coverage?.n_cities],
                ["States/UTs", coverage?.n_states],
              ].map(([label, value]) => (
                <div key={String(label)} className="rounded-md border border-gray-200 p-3 text-center">
                  <div className="text-2xl font-bold text-primary">
                    {typeof value === "number"
                      ? value.toLocaleString("en-IN")
                      : "—"}
                  </div>
                  <div className="text-xs text-muted">{label}</div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </section>
  );
}
