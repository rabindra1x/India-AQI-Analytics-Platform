"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Card } from "@/components/card";
import { EmptyState, ErrorBanner, Loading } from "@/components/feedback";
import { CitySearch, CitySelection } from "@/components/live/CitySearch";
import { IndiaAQIMap } from "@/components/live/IndiaAQIMap";
import { LiveAQICard } from "@/components/live/LiveAQICard";
import { LiveTrendChart } from "@/components/live/LiveTrendChart";
import { PollutantCards } from "@/components/live/PollutantCards";
import { StationDetails } from "@/components/live/StationDetails";
import {
  apiGet,
  apiPost,
  formatDateTime,
  formatNumber,
  freshnessStyle,
  LiveArea,
  LiveCity,
  LiveCityList,
  LiveNearestResponse,
  LiveRefreshResponse,
  LiveStation,
  LiveStationPage,
  LiveStatus,
} from "@/lib/api";

type Scope =
  | { kind: "all"; label: string }
  | { kind: "area"; state?: string; city?: string; label: string }
  | { kind: "query"; query: string; label: string }
  | { kind: "nearest"; lat: number; lon: number; label: string };

function pickDefaultStation(stations: LiveStation[]): LiveStation | null {
  if (stations.length === 0) return null;
  return (
    stations.find((station) => station.is_current && station.display_aqi != null) ??
    stations.find((station) => station.is_current) ??
    stations[0]
  );
}

function coverageMessage(stations: LiveStation[], label: string): string {
  if (stations.length === 0) {
    return `No current monitoring data available for ${label}. No monitoring station in this selection has reported in the stored dataset. No value has been estimated or filled in.`;
  }
  const current = stations.filter((station) => station.is_current);
  if (current.length === 0) {
    const latest = stations
      .map((station) => station.observation_time)
      .filter(Boolean)
      .sort()
      .pop();
    return `No current monitoring data available for ${label}. The ${
      stations.length
    } station${stations.length === 1 ? "" : "s"} below last reported at ${formatDateTime(
      latest ?? null
    )}; they are shown with their real observation times and must not be read as live.`;
  }
  return "";
}

function ingestionBadge(status: string | undefined) {
  switch (status) {
    case "ok":
      return { label: "Source retrieval OK", className: "bg-emerald-50 text-emerald-700" };
    case "refreshing":
      return { label: "Source retrieval running", className: "bg-sky-50 text-sky-700" };
    case "not_configured":
      return { label: "Source not configured", className: "bg-amber-50 text-amber-800" };
    case "disabled":
      return { label: "Source retrieval disabled", className: "bg-gray-100 text-gray-600" };
    case "error":
      return { label: "Source retrieval error", className: "bg-red-50 text-red-700" };
    default:
      return { label: "Source pending", className: "bg-gray-100 text-gray-600" };
  }
}

export default function LiveAQIPage() {
  const [status, setStatus] = useState<LiveStatus | null>(null);
  const [stations, setStations] = useState<LiveStation[]>([]);
  const [scope, setScope] = useState<Scope | null>(null);
  const [selected, setSelected] = useState<LiveStation | null>(null);

  const [loadingStations, setLoadingStations] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [viewBusy, setViewBusy] = useState(false);
  const [sourceBusy, setSourceBusy] = useState(false);

  const [error, setError] = useState("");
  const [detailError, setDetailError] = useState("");
  const [coverage, setCoverage] = useState("");
  const [suggestions, setSuggestions] = useState<LiveCity[]>([]);
  const [sourceMessage, setSourceMessage] = useState("");

  const [geo, setGeo] = useState<{ lat: number; lon: number; accuracy: number } | null>(
    null
  );
  const [geoMessage, setGeoMessage] = useState("");
  const [geoBusy, setGeoBusy] = useState(false);
  const [lastFetchedAt, setLastFetchedAt] = useState<Date | null>(null);

  const loadStatus = useCallback(async () => {
    const data = await apiGet<LiveStatus>("/live/status");
    setStatus(data);
    return data;
  }, []);

  const selectStation = useCallback(async (station: LiveStation) => {
    setSelected(station);
    setDetailError("");
    setLoadingDetail(true);
    try {
      const detail = await apiGet<LiveStation>(
        `/live/station/${encodeURIComponent(station.station_id)}`
      );
      setSelected(detail);
    } catch (exc) {
      setDetailError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  const fetchScope = useCallback(
    async (current: Scope): Promise<{ stations: LiveStation[]; message?: string }> => {
      if (current.kind === "all") {
        const page = await apiGet<LiveStationPage>(
          "/live/stations?compact=true&limit=1000"
        );
        return { stations: page.stations };
      }
      if (current.kind === "area") {
        const params = new URLSearchParams({ limit: "500" });
        if (current.state) params.set("state", current.state);
        if (current.city) params.set("city", current.city);
        const area = await apiGet<LiveArea>(`/live/aqi?${params.toString()}`);
        return { stations: area.stations };
      }
      if (current.kind === "query") {
        const area = await apiGet<LiveArea>(
          `/live/aqi?query=${encodeURIComponent(current.query)}&limit=500`
        );
        return { stations: area.stations };
      }
      const nearest = await apiGet<LiveNearestResponse>(
        `/live/nearest-station?lat=${current.lat}&lon=${current.lon}&radius_km=200&limit=12`
      );
      return { stations: nearest.stations, message: nearest.message };
    },
    []
  );

  const loadScope = useCallback(
    async (
      current: Scope,
      options: { selectDefault?: boolean; silent?: boolean } = {}
    ) => {
      const { selectDefault = true, silent = false } = options;
      if (!silent) setLoadingStations(true);
      setError("");
      setSuggestions([]);
      try {
        const result = await fetchScope(current);
        setStations(result.stations);
        setScope(current);
        setCoverage(coverageMessage(result.stations, current.label));
        if (result.message) setGeoMessage(result.message);

        if (
          current.kind === "query" &&
          result.stations.length === 0 &&
          current.query
        ) {
          try {
            const cityList = await apiGet<LiveCityList>(
              `/live/cities?query=${encodeURIComponent(current.query)}`
            );
            setSuggestions(cityList.cities.slice(0, 8));
          } catch {
            /* suggestions are optional */
          }
        }

        if (selectDefault) {
          const target = pickDefaultStation(result.stations);
          if (target) await selectStation(target);
          else setSelected(null);
        } else if (selected) {
          const match = result.stations.find(
            (station) => station.station_id === selected.station_id
          );
          if (match) await selectStation(match);
          else {
            const target = pickDefaultStation(result.stations);
            if (target) await selectStation(target);
            else setSelected(null);
          }
        }
        setLastFetchedAt(new Date());
      } catch (exc) {
        setError(exc instanceof Error ? exc.message : String(exc));
      } finally {
        if (!silent) setLoadingStations(false);
      }
    },
    [fetchScope, selectStation, selected]
  );

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await loadStatus();
      } catch (exc) {
        if (!cancelled) {
          setError(exc instanceof Error ? exc.message : String(exc));
          setLoadingStations(false);
        }
        return;
      }
      if (!cancelled) await loadScope({ kind: "all", label: "All India" }, { selectDefault: true });
    })();
    return () => {
      cancelled = true;
    };
    // Initial load only. Later refreshes use the explicit handlers below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const refreshView = useCallback(async () => {
    setViewBusy(true);
    try {
      await loadStatus();
      if (scope) await loadScope(scope, { selectDefault: false, silent: true });
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setViewBusy(false);
    }
  }, [loadScope, loadStatus, scope]);

  const checkSource = useCallback(async () => {
    setSourceBusy(true);
    setSourceMessage("");
    try {
      const result = await apiPost<LiveRefreshResponse>("/live/refresh");
      setSourceMessage(result.message);
      if (result.refreshed) {
        await loadStatus();
        if (scope) await loadScope(scope, { selectDefault: false, silent: true });
      }
    } catch (exc) {
      setSourceMessage(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setSourceBusy(false);
    }
  }, [loadScope, loadStatus, scope]);

  const handleCitySelect = useCallback(
    async (selection: CitySelection) => {
      if (selection.query) {
        await loadScope({
          kind: "query",
          query: selection.query,
          label: `“${selection.query}”`,
        });
      } else {
        await loadScope({
          kind: "area",
          state: selection.state,
          city: selection.city,
          label: selection.label,
        });
      }
    },
    [loadScope]
  );

  const useMyLocation = useCallback(() => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGeoMessage(
        "This browser does not support geolocation. Use the city search instead."
      );
      return;
    }
    setGeoBusy(true);
    setGeoMessage("Requesting your browser location…");
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const { latitude, longitude, accuracy } = position.coords;
        setGeo({ lat: latitude, lon: longitude, accuracy });
        setGeoMessage(
          "Location received. Finding the nearest reporting monitoring station…"
        );
        try {
          await loadScope({
            kind: "nearest",
            lat: latitude,
            lon: longitude,
            label: "Near my location",
          });
        } finally {
          setGeoBusy(false);
        }
      },
      (geoError) => {
        setGeoBusy(false);
        if (geoError.code === 1) {
          setGeoMessage(
            "Location permission was denied. You can still search by city without granting permission."
          );
        } else if (geoError.code === 2) {
          setGeoMessage(
            "Your location is currently unavailable. Use the city search instead."
          );
        } else if (geoError.code === 3) {
          setGeoMessage("Location request timed out. Try again or use city search.");
        } else {
          setGeoMessage("Could not determine your location. Use the city search.");
        }
      },
      { enableHighAccuracy: false, timeout: 12000, maximumAge: 300000 }
    );
  }, [loadScope]);

  const refreshSeconds = Math.max(
    60,
    status?.refresh.recommended_frontend_refresh_seconds ?? 300
  );

  useEffect(() => {
    if (!status || !scope) return;
    const id = setInterval(() => {
      loadStatus().catch(() => undefined);
      loadScope(scope, { selectDefault: false, silent: true }).catch(() => undefined);
    }, refreshSeconds * 1000);
    return () => clearInterval(id);
  }, [loadScope, loadStatus, refreshSeconds, scope, status]);

  const currentCount = useMemo(
    () => stations.filter((station) => station.is_current).length,
    [stations]
  );
  const badge = ingestionBadge(status?.ingestion.status);
  const freshness = status?.data.freshness;
  const statusStyle = freshnessStyle(freshness?.status);
  const warnings = status?.warnings ?? [];

  if (loadingStations && !status && stations.length === 0) {
    return <Loading label="Loading live AQI coverage…" />;
  }

  return (
    <section className="pt-8">
      <div className="mx-auto max-w-7xl space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-4xl font-bold text-primary">Live AQI Tracker</h1>
            <p className="mt-2 max-w-2xl text-sm text-muted">
              Near-real-time CPCB station data retrieved through the documented
              data.gov.in resource. Data is shown at the station&apos;s actual
              observation time — this page never turns an old reading into a live
              one.
            </p>
          </div>
          <div className="flex flex-col items-end gap-2">
            <span className={`rounded-full px-3 py-1 text-xs font-medium ${badge.className}`}>
              {badge.label}
            </span>
            <span className="text-xs text-muted">
              {lastFetchedAt
                ? `Backend view read at ${lastFetchedAt.toLocaleTimeString("en-IN")}`
                : "Not read yet"}
            </span>
          </div>
        </div>

        {error && (
          <ErrorBanner
            message={error}
            onRetry={() => {
              loadStatus().catch(() => undefined);
              loadScope(scope ?? { kind: "all", label: "All India" });
            }}
          />
        )}

        <Card>
          <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <CitySearch onSelect={handleCitySelect} disabled={loadingStations} />
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={useMyLocation}
                disabled={geoBusy}
                className="rounded-md border border-primary bg-white px-4 py-2 text-sm font-medium text-primary hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {geoBusy ? "Finding location…" : "Use My Location"}
              </button>
              <button
                type="button"
                onClick={refreshView}
                disabled={viewBusy}
                className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {viewBusy ? "Refreshing…" : "Refresh view"}
              </button>
              <button
                type="button"
                onClick={checkSource}
                disabled={sourceBusy}
                className="rounded-md border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:border-primary hover:text-primary disabled:cursor-not-allowed disabled:opacity-50"
                title="Ask the backend to re-read the data.gov.in snapshot now (subject to provider cooldown)"
              >
                {sourceBusy ? "Checking source…" : "Check source now"}
              </button>
            </div>
          </div>
          {geoMessage && (
            <p className="mt-3 rounded-md bg-slate-50 p-3 text-sm text-muted">
              {geoMessage}
            </p>
          )}
          {sourceMessage && (
            <p className="mt-3 rounded-md bg-slate-50 p-3 text-sm text-muted">
              {sourceMessage}
            </p>
          )}
          <p className="mt-3 text-xs text-muted">
            “Refresh view” re-reads the backend&apos;s stored snapshot.
            “Check source now” asks the backend to re-read the provider, but the
            provider publishes roughly hourly. Neither action creates a new
            monitoring-station measurement.
          </p>
        </Card>

        {warnings.length > 0 && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
            <p className="font-medium">Data availability notice</p>
            <ul className="mt-1 list-inside list-disc space-y-1">
              {warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        )}

        {status && (
          <Card>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <div>
                <p className="text-xs uppercase tracking-wide text-muted">Data status</p>
                <p className={`mt-1 inline-flex rounded-full px-2.5 py-0.5 text-sm font-medium ${statusStyle.bg} ${statusStyle.text}`}>
                  {status.data.data_status_label}
                </p>
                <p className="mt-1 text-xs text-muted">
                  Latest observation: {formatDateTime(status.data.latest_observation)}
                </p>
              </div>
              <div>
                <p className="text-xs uppercase tracking-wide text-muted">Coverage</p>
                <p className="mt-1 text-sm text-secondary">
                  {status.data.n_current_stations}/{status.data.n_stations} stations current
                </p>
                <p className="text-xs text-muted">
                  {status.data.n_states} states · {status.data.n_cities} cities ·{" "}
                  {formatNumber(status.data.n_observations, 0)} stored readings
                </p>
              </div>
              <div>
                <p className="text-xs uppercase tracking-wide text-muted">Backend retrieval</p>
                <p className="mt-1 text-sm text-secondary">
                  {formatDateTime(status.data.latest_retrieval)}
                </p>
                <p className="text-xs text-muted">
                  {status.ingestion.status === "not_configured"
                    ? "Scheduled provider retrieval is not configured."
                    : status.ingestion.last_error
                    ? `Last error: ${status.ingestion.last_error}`
                    : `Interval: every ${status.ingestion.interval_minutes} min`}
                </p>
              </div>
              <div>
                <p className="text-xs uppercase tracking-wide text-muted">This view</p>
                <p className="mt-1 text-sm text-secondary">
                  {scope?.label ?? "All India"}
                </p>
                <p className="text-xs text-muted">
                  {currentCount}/{stations.length} listed stations current · auto-refresh{" "}
                  {Math.round(refreshSeconds / 60)} min
                </p>
              </div>
            </div>
          </Card>
        )}

        {coverage && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
            {coverage}
          </div>
        )}

        {suggestions.length > 0 && (
          <div className="rounded-lg border border-gray-200 bg-white p-4 text-sm">
            <p className="font-medium text-secondary">
              Monitored locations matching your search
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {suggestions.map((city) => (
                <button
                  key={`${city.state}-${city.city}`}
                  type="button"
                  onClick={() =>
                    loadScope({
                      kind: "area",
                      state: city.state,
                      city: city.city,
                      label: `${city.city}, ${city.state}`,
                    })
                  }
                  className="rounded-full border border-gray-300 px-3 py-1 text-xs hover:border-primary hover:text-primary"
                >
                  {city.city}, {city.state} ({city.n_stations})
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="grid gap-5 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <Card>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-semibold text-secondary">
                  Station map
                </h2>
                <span className="text-xs text-muted">
                  {stations.length} station{stations.length === 1 ? "" : "s"} ·{" "}
                  {currentCount} current
                </span>
              </div>
              {loadingStations ? (
                <Loading label="Loading station map…" />
              ) : (
                <IndiaAQIMap
                  stations={stations}
                  selectedId={selected?.station_id}
                  onSelect={selectStation}
                  userLocation={geo ? { lat: geo.lat, lon: geo.lon } : null}
                />
              )}
            </Card>
          </div>

          <Card className="lg:col-span-1">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="text-lg font-semibold text-secondary">Stations</h2>
              {loadingStations && <span className="text-xs text-muted">Updating…</span>}
            </div>
            {stations.length === 0 ? (
              <EmptyState title="No monitoring stations in this selection">
                No current monitoring data is available here. Try a monitored city
                from the search suggestions, or use your location to find the
                nearest reporting station.
              </EmptyState>
            ) : (
              <ul className="max-h-[430px] divide-y divide-gray-100 overflow-y-auto pr-1">
                {stations.map((station) => {
                  const style = freshnessStyle(station.freshness?.status);
                  const active = selected?.station_id === station.station_id;
                  return (
                    <li key={station.station_id}>
                      <button
                        type="button"
                        onClick={() => selectStation(station)}
                        className={
                          "flex w-full items-center justify-between gap-3 rounded-md px-2 py-2.5 text-left transition-colors " +
                          (active ? "bg-blue-50" : "hover:bg-gray-50")
                        }
                      >
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-medium text-secondary">
                            {station.station_name}
                          </span>
                          <span className="block truncate text-xs text-muted">
                            {station.city}, {station.state}
                            {station.distance_km != null
                              ? ` · ${formatNumber(station.distance_km, 1)} km`
                              : ""}
                          </span>
                          <span
                            className={`mt-1 inline-block rounded-full px-2 py-0.5 text-[10px] font-medium ${style.bg} ${style.text}`}
                          >
                            {station.freshness?.label ?? "No status"}
                          </span>
                        </span>
                        <span
                          className="shrink-0 text-right"
                          style={{ color: style.dot }}
                        >
                          <span className="block text-lg font-bold">
                            {formatNumber(station.display_aqi, 0)}
                          </span>
                          <span className="block text-[10px] text-muted">
                            {station.display_aqi_category ?? "no AQI"}
                          </span>
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </div>

        {selected ? (
          <div className="space-y-5">
            {loadingDetail && (
              <p className="text-sm text-muted">Loading full station details…</p>
            )}
            {detailError && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                Could not load full station details: {detailError}. Basic
                information and the stored snapshot are shown below.
              </div>
            )}

            <LiveAQICard station={selected} />

            <StationDetails station={selected} onSelectStation={selectStation} />

            <section>
              <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-lg font-semibold text-secondary">
                  Pollutant readings
                </h2>
                <p className="text-xs text-muted">
                  Observed {formatDateTime(selected.observation_time)} · unit as
                  reported by the source
                </p>
              </div>
              <PollutantCards readings={selected.pollutants ?? []} />
            </section>

            <LiveTrendChart
              stationId={selected.station_id}
              stationName={selected.station_name}
            />
          </div>
        ) : (
          <EmptyState title="Select a monitoring station">
            Pick a station from the map or list to see its latest available AQI,
            pollutant readings, observation timestamp and stored history. No city
            or national value is fabricated from station averages.
          </EmptyState>
        )}

        <Card>
          <h2 className="text-lg font-semibold text-secondary">
            Data source and methodology notes
          </h2>
          <div className="mt-3 grid gap-4 text-sm text-muted md:grid-cols-2">
            <div>
              <p className="font-medium text-secondary">Official source</p>
              <p className="mt-1">
                CPCB real-time station data via the data.gov.in resource
                <span className="mx-1 font-mono text-xs">
                  {status?.source.resource_id ?? ""}
                </span>
                . The backend stores its own retrieval timestamp separately from the
                station observation timestamp.
              </p>
              {status?.source.resource_page_url && (
                <a
                  href={status.source.resource_page_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-2 inline-block text-primary underline underline-offset-4"
                >
                  View the data.gov.in resource
                </a>
              )}
            </div>
            <div>
              <p className="font-medium text-secondary">CPCB AQI rules applied</p>
              <ul className="mt-1 list-inside list-disc space-y-1">
                <li>
                  A full AQI requires at least three pollutants with satisfied
                  averaging periods, including PM2.5 or PM10.
                </li>
                <li>
                  Sub-indices use CPCB breakpoints; the overall AQI is the worst
                  valid sub-index.
                </li>
                <li>
                  The provider feed does not contain an official AQI field. Values
                  are labelled official, calculated or indicative accordingly.
                </li>
                <li>
                  CO is visible but excluded from the AQI until its source unit is
                  confirmed.
                </li>
              </ul>
            </div>
          </div>
          {status?.limitations && status.limitations.length > 0 && (
            <ul className="mt-4 list-inside list-disc space-y-1 text-xs text-muted">
              {status.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </section>
  );
}
