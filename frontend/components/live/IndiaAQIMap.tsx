"use client";

import {
  AQI_COLORS,
  aqiColor,
  formatDateTime,
  formatNumber,
  LiveStation,
} from "@/lib/api";

const LON_MIN = 67;
const LON_MAX = 98;
const LAT_MIN = 6;
const LAT_MAX = 38;

const CATEGORY_LEGEND = [
  { label: "Good", color: AQI_COLORS.Good },
  { label: "Satisfactory", color: AQI_COLORS.Satisfactory },
  { label: "Moderate", color: AQI_COLORS.Moderate },
  { label: "Poor", color: AQI_COLORS.Poor },
  { label: "Very Poor", color: AQI_COLORS["Very Poor"] },
  { label: "Severe", color: AQI_COLORS.Severe },
];

interface IndiaAQIMapProps {
  stations: LiveStation[];
  selectedId?: string | null;
  onSelect: (station: LiveStation) => void;
  userLocation?: { lat: number; lon: number } | null;
}

function project(lat: number, lon: number) {
  const left = ((lon - LON_MIN) / (LON_MAX - LON_MIN)) * 100;
  const top = (1 - (lat - LAT_MIN) / (LAT_MAX - LAT_MIN)) * 100;
  return {
    left: `${Math.min(100, Math.max(0, left))}%`,
    top: `${Math.min(100, Math.max(0, top))}%`,
  };
}

export function IndiaAQIMap({
  stations,
  selectedId,
  onSelect,
  userLocation,
}: IndiaAQIMapProps) {
  const mapped = stations.filter(
    (station) => station.latitude != null && station.longitude != null
  );
  const latestObservation = mapped.reduce<string | null>((latest, station) => {
    if (!station.observation_time) return latest;
    if (!latest) return station.observation_time;
    return station.observation_time > latest ? station.observation_time : latest;
  }, null);

  return (
    <div>
      <div className="relative aspect-[4/3] w-full overflow-hidden rounded-lg border border-gray-200 bg-slate-50">
        {/* Illustrative India outline (not a precise basemap). */}
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          className="pointer-events-none absolute inset-0 h-full w-full"
          aria-hidden="true"
        >
          <polygon
            points="31,8 43,5 52,10 60,8 70,14 76,22 82,31 78,40 84,48 78,58 70,66 62,75 56,88 48,96 41,88 35,76 28,66 22,54 18,42 23,31 26,20"
            fill="#ffffff"
            stroke="#cbd5e1"
            strokeWidth="0.6"
          />
        </svg>

        {mapped.map((station) => {
          const position = project(station.latitude!, station.longitude!);
          const selected = station.station_id === selectedId;
          return (
            <button
              key={`${station.station_id}-${station.latitude}-${station.longitude}`}
              type="button"
              onClick={() => onSelect(station)}
              aria-label={`Select ${station.station_name}`}
              className="group absolute -translate-x-1/2 -translate-y-1/2 rounded-full ring-1 ring-white transition-transform hover:z-20 hover:scale-150 focus:z-20 focus:outline-none focus:ring-2 focus:ring-primary"
              style={{
                ...position,
                width: selected ? 16 : 10,
                height: selected ? 16 : 10,
                backgroundColor: aqiColor(station.display_aqi),
                boxShadow: selected ? "0 0 0 3px rgba(30,64,175,0.45)" : undefined,
              }}
            >
              <span className="pointer-events-none absolute bottom-4 left-1/2 z-30 hidden w-56 -translate-x-1/2 rounded-md bg-secondary p-2 text-left text-xs text-white shadow-lg group-hover:block">
                <span className="block font-medium">{station.station_name}</span>
                <span className="block text-gray-200">
                  {station.city}, {station.state}
                  {station.distance_km != null
                    ? ` · ${formatNumber(station.distance_km, 1)} km away`
                    : ""}
                </span>
                <span className="block">
                  AQI {formatNumber(station.display_aqi, 0)} ·{" "}
                  {station.display_aqi_category ?? "unavailable"}
                </span>
                <span className="block text-gray-300">
                  {station.freshness?.label ?? "No status"}
                </span>
              </span>
            </button>
          );
        })}

        {userLocation && (
          <div
            className="absolute z-10 -translate-x-1/2 -translate-y-1/2"
            style={project(userLocation.lat, userLocation.lon)}
            title="Your approximate browser location"
          >
            <span className="block h-3 w-3 rotate-45 border-2 border-white bg-blue-600 shadow" />
            <span className="absolute left-1/2 top-4 -translate-x-1/2 whitespace-nowrap rounded bg-blue-600 px-1.5 py-0.5 text-[10px] font-medium text-white">
              You (approx.)
            </span>
          </div>
        )}

        {mapped.length === 0 && (
          <div className="absolute inset-0 flex items-center justify-center p-6 text-center text-sm text-muted">
            No stations with coordinates are available for this selection.
          </div>
        )}
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted">
        {CATEGORY_LEGEND.map((item) => (
          <span key={item.label} className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: item.color }}
            />
            {item.label}
          </span>
        ))}
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rotate-45 bg-blue-600" />
          Your location
        </span>
      </div>

      <p className="mt-2 text-xs text-muted">
        Dot colour reflects each station&apos;s latest available AQI or
        indicative sub-index. Stations with insufficient data are grey. This
        positional map is illustrative and is not a geographic basemap.
      </p>
      {mapped.length > 0 && (
        <p className="mt-1 text-xs text-muted">
          Showing {mapped.length} station{mapped.length === 1 ? "" : "s"} with
          coordinates.
          {mapped[0]?.observation_time
            ? ` Latest observation in this view: ${formatDateTime(latestObservation)}.`
            : ""}
        </p>
      )}
    </div>
  );
}
