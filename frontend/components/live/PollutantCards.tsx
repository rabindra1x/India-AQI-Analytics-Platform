"use client";

import {
  categoryColor,
  formatDateTime,
  formatNumber,
  LiveReading,
} from "@/lib/api";

const ORDER = ["PM2.5", "PM10", "NO2", "SO2", "CO", "O3", "NH3", "Pb"];

function sortReadings(readings: LiveReading[]): LiveReading[] {
  return [...readings].sort((a, b) => {
    const ai = ORDER.indexOf(a.pollutant);
    const bi = ORDER.indexOf(b.pollutant);
    return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi);
  });
}

export function PollutantCards({ readings }: { readings: LiveReading[] }) {
  const sorted = sortReadings(readings);

  if (sorted.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-gray-300 bg-white p-5 text-sm text-muted">
        No pollutant readings were reported for this station in the latest
        provider snapshot.
      </div>
    );
  }

  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {sorted.map((reading) => {
        const hasValue = reading.value != null && reading.valid;
        const subIndex = reading.sub_index;
        return (
          <div
            key={reading.pollutant}
            className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm"
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="font-semibold text-secondary">
                  {reading.display_name}
                </p>
                <p className="text-xs text-muted">
                  {reading.unit || "unit not declared"}
                </p>
              </div>
              {subIndex != null ? (
                <span
                  className="rounded-full px-2 py-0.5 text-xs font-medium text-white"
                  style={{ backgroundColor: categoryColor(reading.sub_index_category) }}
                >
                  SI {formatNumber(subIndex, 0)}
                </span>
              ) : (
                <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600">
                  no sub-index
                </span>
              )}
            </div>

            <p className="mt-3 text-2xl font-bold text-secondary">
              {hasValue ? formatNumber(reading.value, 2) : "—"}
              <span className="ml-1 text-sm font-normal text-muted">
                {hasValue ? reading.unit : ""}
              </span>
            </p>

            {(reading.min_value != null || reading.max_value != null) && (
              <p className="text-xs text-muted">
                Reported range: {formatNumber(reading.min_value, 1)} –{" "}
                {formatNumber(reading.max_value, 1)}
              </p>
            )}

            <div className="mt-2 text-xs text-muted">
              {reading.averaging_period_hours}h average:{" "}
              <span
                className={
                  reading.averaging_period_satisfied
                    ? "font-medium text-emerald-700"
                    : "font-medium text-amber-700"
                }
              >
                {reading.averaging_hours_available}/
                {reading.averaging_minimum_hours} hours available
              </span>
            </div>

            {!reading.included_in_aqi && (
              <p className="mt-2 rounded bg-amber-50 px-2 py-1 text-xs text-amber-800">
                Not included in AQI
                {reading.pollutant === "CO"
                  ? " — source unit is unconfirmed."
                  : "."}
              </p>
            )}

            {reading.quality_note && (
              <p className="mt-2 text-xs text-gray-500">{reading.quality_note}</p>
            )}

            <p className="mt-2 text-[11px] text-gray-400">
              Observed {formatDateTime(reading.observed_at)}
            </p>
          </div>
        );
      })}
    </div>
  );
}
