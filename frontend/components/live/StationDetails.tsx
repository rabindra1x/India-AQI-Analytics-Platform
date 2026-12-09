"use client";

import {
  formatDateTime,
  formatNumber,
  freshnessStyle,
  LiveStation,
} from "@/lib/api";

interface StationDetailsProps {
  station: LiveStation;
  onSelectStation?: (station: LiveStation) => void;
}

export function StationDetails({ station, onSelectStation }: StationDetailsProps) {
  const nearby = station.nearby ?? [];

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <section className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
        <h3 className="text-base font-semibold text-secondary">
          Station details
        </h3>
        <dl className="mt-3 grid gap-2 text-sm">
          <div className="flex justify-between gap-4">
            <dt className="text-muted">Station name</dt>
            <dd className="text-right font-medium text-secondary">
              {station.station_name}
            </dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-muted">City / State</dt>
            <dd className="text-right text-secondary">
              {station.city}, {station.state}
            </dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-muted">Agency</dt>
            <dd className="text-right text-secondary">
              {station.agency ?? "Not declared"}
            </dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-muted">Coordinates</dt>
            <dd className="text-right text-secondary">
              {station.latitude != null && station.longitude != null
                ? `${formatNumber(station.latitude, 4)}, ${formatNumber(
                    station.longitude,
                    4
                  )}`
                : "Not available"}
            </dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-muted">Observation timestamp</dt>
            <dd className="text-right text-secondary">
              {formatDateTime(station.observation_time)}
            </dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-muted">Retrieval timestamp</dt>
            <dd className="text-right text-secondary">
              {formatDateTime(station.freshness?.retrieval_time ?? station.retrieval_time)}
            </dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-muted">Readings reported</dt>
            <dd className="text-right text-secondary">
              {station.n_valid_pollutants}/{station.n_pollutants} valid
            </dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-muted">Data quality status</dt>
            <dd className="text-right text-secondary">
              {station.data_quality_status ?? "Not reported"}
            </dd>
          </div>
        </dl>

        <div className="mt-4 rounded-md bg-slate-50 p-3 text-xs text-muted">
          <p className="font-medium text-secondary">Source</p>
          <p>
            CPCB real-time station data via the data.gov.in resource
            {station.source && typeof station.source.name === "string"
              ? ` · ${station.source.name}`
              : ""}
            . Values are stored exactly as retrieved and are never synthesised.
          </p>
          <p className="mt-2">
            A station measures at its own location. It is not a measurement at
            any user&apos;s exact location, and a single station does not
            represent a whole city.
          </p>
        </div>
      </section>

      <section className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
        <h3 className="text-base font-semibold text-secondary">
          Other reporting stations nearby
        </h3>
        <p className="mt-1 text-xs text-muted">
          Shown separately. These are not averaged with the selected station.
        </p>
        {nearby.length === 0 ? (
          <p className="mt-4 text-sm text-muted">
            No other station with coordinates was found nearby in the stored
            data.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-gray-100">
            {nearby.map((item) => {
              const style = freshnessStyle(item.freshness?.status);
              return (
                <li
                  key={item.station_id}
                  className="flex items-center justify-between gap-3 py-2.5"
                >
                  <button
                    type="button"
                    onClick={() => onSelectStation?.(item)}
                    className="min-w-0 text-left hover:underline"
                  >
                    <span className="block truncate text-sm font-medium text-secondary">
                      {item.station_name}
                    </span>
                    <span className="block truncate text-xs text-muted">
                      {item.city}, {item.state}
                      {item.distance_km != null
                        ? ` · ${formatNumber(item.distance_km, 1)} km`
                        : ""}
                    </span>
                  </button>
                  <span
                    className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium ${style.bg} ${style.text}`}
                  >
                    {item.freshness?.label ?? item.display_aqi_category ?? "No status"}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
