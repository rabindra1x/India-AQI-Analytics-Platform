"use client";

import { useEffect, useMemo, useState } from "react";
import {
  apiGet,
  formatDateTime,
  formatNumber,
  LiveHistory,
  LiveHistorySeries,
} from "@/lib/api";

const HOUR_OPTIONS = [
  { value: 24, label: "24 h" },
  { value: 72, label: "3 d" },
  { value: 168, label: "7 d" },
  { value: 720, label: "30 d" },
];

interface LiveTrendChartProps {
  stationId: string;
  stationName: string;
}

const WIDTH = 640;
const HEIGHT = 220;
const PADDING = { top: 16, right: 16, bottom: 30, left: 46 };

function buildGeometry(series: LiveHistorySeries) {
  const points = series.points
    .filter((point) => point.value != null)
    .map((point) => ({ ...point, value: point.value as number }));

  if (points.length === 0) return null;

  // Downsample very dense series for a responsive SVG; the table/list below
  // still reflects the real stored count.
  const maxPoints = 240;
  const step = Math.max(1, Math.ceil(points.length / maxPoints));
  const sampled = points.filter(
    (_point, index) => index % step === 0 || index === points.length - 1
  );

  const values = sampled.map((point) => point.value);
  let min = Math.min(...values);
  let max = Math.max(...values);
  if (min === max) {
    min = Math.max(0, min - 1);
    max = max + 1;
  }
  const innerWidth = WIDTH - PADDING.left - PADDING.right;
  const innerHeight = HEIGHT - PADDING.top - PADDING.bottom;

  const coords = sampled.map((point, index) => {
    const x =
      PADDING.left +
      (sampled.length === 1 ? innerWidth / 2 : (index / (sampled.length - 1)) * innerWidth);
    const y =
      PADDING.top + (1 - (point.value - min) / (max - min)) * innerHeight;
    return { x, y, point };
  });

  return { coords, sampled, min, max };
}

export function LiveTrendChart({ stationId, stationName }: LiveTrendChartProps) {
  const [history, setHistory] = useState<LiveHistory | null>(null);
  const [pollutant, setPollutant] = useState<string | null>(null);
  const [hours, setHours] = useState(168);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    apiGet<LiveHistory>(
      `/live/history?station_id=${encodeURIComponent(stationId)}&hours=${hours}`
    )
      .then((data) => {
        if (cancelled) return;
        setHistory(data);
        const available = data.series.filter((series) => series.points.length > 0);
        setPollutant((current) => {
          if (current && available.some((series) => series.pollutant === current)) {
            return current;
          }
          return available[0]?.pollutant ?? null;
        });
      })
      .catch((exc) => {
        if (!cancelled) setError(exc instanceof Error ? exc.message : String(exc));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [stationId, hours]);

  const series = useMemo(
    () => history?.series.find((item) => item.pollutant === pollutant) ?? null,
    [history, pollutant]
  );
  const geometry = useMemo(() => (series ? buildGeometry(series) : null), [series]);

  return (
    <section className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-secondary">
            Stored observation history
          </h3>
          <p className="text-xs text-muted">
            {stationName} · built only from periodically ingested readings
          </p>
        </div>
        <div className="flex gap-1 rounded-md bg-slate-100 p-1">
          {HOUR_OPTIONS.map((option) => (
            <button
              key={option.value}
              type="button"
              onClick={() => setHours(option.value)}
              className={
                "rounded px-2.5 py-1 text-xs font-medium " +
                (hours === option.value
                  ? "bg-white text-primary shadow-sm"
                  : "text-muted hover:text-secondary")
              }
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {loading && <p className="mt-4 text-sm text-muted">Loading stored history…</p>}

      {!loading && error && (
        <p className="mt-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          Could not load history: {error}
        </p>
      )}

      {!loading && !error && history && (
        <>
          {history.available_pollutants.length > 0 ? (
            <div className="mt-4 flex flex-wrap gap-2">
              {history.available_pollutants.map((name) => {
                const option = history.series.find((item) => item.pollutant === name);
                if (!option || option.points.length === 0) return null;
                return (
                  <button
                    key={name}
                    type="button"
                    onClick={() => setPollutant(name)}
                    className={
                      "rounded-full border px-3 py-1 text-xs font-medium " +
                      (pollutant === name
                        ? "border-primary bg-primary text-white"
                        : "border-gray-300 text-gray-700 hover:border-primary hover:text-primary")
                    }
                  >
                    {name}
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="mt-4 rounded-md border border-dashed border-gray-300 p-4 text-sm text-muted">
              No stored observations in the selected window. A single provider
              snapshot cannot create a trend; history accumulates as periodic
              ingestion runs.
            </div>
          )}

          {series && geometry && (
            <>
              <div className="mt-4 overflow-x-auto">
                <svg
                  viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
                  className="h-auto w-full min-w-[480px]"
                  role="img"
                  aria-label={`${series.pollutant} history for ${stationName}`}
                >
                  {[0, 0.25, 0.5, 0.75, 1].map((fraction) => {
                    const y =
                      PADDING.top +
                      fraction * (HEIGHT - PADDING.top - PADDING.bottom);
                    const value =
                      geometry.max - fraction * (geometry.max - geometry.min);
                    return (
                      <g key={fraction}>
                        <line
                          x1={PADDING.left}
                          x2={WIDTH - PADDING.right}
                          y1={y}
                          y2={y}
                          stroke="#e2e8f0"
                          strokeWidth="1"
                        />
                        <text
                          x={PADDING.left - 8}
                          y={y + 4}
                          textAnchor="end"
                          fontSize="10"
                          fill="#64748b"
                        >
                          {formatNumber(value, 0)}
                        </text>
                      </g>
                    );
                  })}

                  <polyline
                    fill="none"
                    stroke="#1e40af"
                    strokeWidth="2.5"
                    strokeLinejoin="round"
                    strokeLinecap="round"
                    points={geometry.coords
                      .map((coord) => `${coord.x},${coord.y}`)
                      .join(" ")}
                  />

                  {geometry.coords.length <= 40 &&
                    geometry.coords.map((coord, index) => (
                      <circle
                        key={index}
                        cx={coord.x}
                        cy={coord.y}
                        r="3"
                        fill="#1e40af"
                      />
                    ))}

                  <text
                    x={PADDING.left}
                    y={HEIGHT - 8}
                    fontSize="10"
                    fill="#64748b"
                  >
                    {formatDateTime(geometry.sampled[0].timestamp)}
                  </text>
                  <text
                    x={WIDTH - PADDING.right}
                    y={HEIGHT - 8}
                    textAnchor="end"
                    fontSize="10"
                    fill="#64748b"
                  >
                    {formatDateTime(
                      geometry.sampled[geometry.sampled.length - 1].timestamp
                    )}
                  </text>
                </svg>
              </div>

              <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-xs text-muted">
                <span>
                  Latest:{" "}
                  <span className="font-medium text-secondary">
                    {formatNumber(series.latest?.value, 2)} {series.unit}
                  </span>
                </span>
                <span>Min: {formatNumber(series.min, 2)}</span>
                <span>Max: {formatNumber(series.max, 2)}</span>
                <span>
                  Stored points: <span className="font-medium">{series.n_points}</span>
                </span>
              </div>
            </>
          )}
        </>
      )}

      <p className="mt-3 text-xs text-muted">
        The chart shows stored observations only. No interpolation or synthetic
        points are added, and refreshing the page does not create new readings.
      </p>
    </section>
  );
}
