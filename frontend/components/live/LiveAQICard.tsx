"use client";

import {
  aqiColor,
  categoryColor,
  formatAge,
  formatDateTime,
  formatNumber,
  freshnessStyle,
  LiveStation,
} from "@/lib/api";

function kindLabel(kind: LiveStation["display_aqi_kind"]): string {
  if (kind === "official") return "Official AQI reported by the source";
  if (kind === "calculated") return "CPCB AQI calculated from sufficient data";
  if (kind === "indicative_sub_index")
    return "Indicative sub-index — not a full CPCB AQI";
  return "No AQI available";
}

export function LiveAQICard({ station }: { station: LiveStation }) {
  const freshness = station.freshness;
  const style = freshnessStyle(freshness.status);
  const aqi = station.display_aqi;
  const category = station.display_aqi_category;
  const sufficiency = station.aqi?.sufficiency;
  const reasons = sufficiency?.reasons ?? [];

  return (
    <article className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-secondary">
            {station.station_name}
          </h2>
          <p className="text-sm text-muted">
            {station.city}, {station.state}
            {station.agency ? ` · ${station.agency}` : ""}
          </p>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${style.bg} ${style.text}`}
          title={freshness.explanation}
        >
          <span
            className="inline-block h-2 w-2 rounded-full"
            style={{ backgroundColor: style.dot }}
          />
          {freshness.label}
        </span>
      </div>

      <div className="mt-5 grid gap-5 sm:grid-cols-[auto,1fr] sm:items-center">
        <div
          className="flex h-32 w-32 flex-col items-center justify-center rounded-full border-4"
          style={{
            borderColor: aqiColor(aqi),
            backgroundColor: `${aqiColor(aqi)}12`,
          }}
        >
          <span className="text-4xl font-bold" style={{ color: aqiColor(aqi) }}>
            {aqi != null ? formatNumber(aqi, 0) : "—"}
          </span>
          <span
            className="mt-1 text-sm font-medium"
            style={{ color: categoryColor(category) }}
          >
            {category ?? "Unavailable"}
          </span>
        </div>

        <div className="space-y-2 text-sm">
          <p className="font-medium text-secondary">
            {aqi != null
              ? kindLabel(station.display_aqi_kind)
              : station.aqi?.status === "no_data"
              ? "No monitoring data available"
              : "Insufficient data for CPCB AQI"}
          </p>
          {station.aqi?.dominant_pollutant && (
            <p className="text-muted">
              Dominant pollutant:{" "}
              <span className="font-medium text-secondary">
                {station.aqi.dominant_pollutant}
              </span>
            </p>
          )}
          <dl className="grid gap-1 text-muted">
            <div className="flex flex-wrap gap-x-2">
              <dt className="font-medium text-secondary">Observation time:</dt>
              <dd>
                {formatDateTime(station.observation_time)}{" "}
                {freshness.age_minutes != null && (
                  <span className="text-xs">
                    ({formatAge(freshness.age_minutes)})
                  </span>
                )}
              </dd>
            </div>
            <div className="flex flex-wrap gap-x-2">
              <dt className="font-medium text-secondary">Retrieved by backend:</dt>
              <dd>{formatDateTime(freshness.retrieval_time ?? station.retrieval_time)}</dd>
            </div>
          </dl>
        </div>
      </div>

      {reasons.length > 0 && aqi == null && (
        <div className="mt-4 rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
          <p className="font-medium">Why is there no full AQI?</p>
          <ul className="mt-1 list-inside list-disc space-y-0.5">
            {reasons.slice(0, 4).map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      )}

      <p className="mt-4 border-t border-gray-100 pt-3 text-xs text-muted">
        {freshness.explanation} This is a monitoring-station reading, not a
        measurement at your exact location. Refreshing the page does not create a
        new station observation.
      </p>
    </article>
  );
}
