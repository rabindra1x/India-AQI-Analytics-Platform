"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { apiGet, LiveCity, LiveCityList } from "@/lib/api";

export interface CitySelection {
  state?: string;
  city?: string;
  query?: string;
  label: string;
}

interface CitySearchProps {
  onSelect: (selection: CitySelection) => void;
  disabled?: boolean;
}

export function CitySearch({ onSelect, disabled }: CitySearchProps) {
  const [cities, setCities] = useState<LiveCity[]>([]);
  const [input, setInput] = useState("");
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    apiGet<LiveCityList>("/live/cities")
      .then((data) => {
        if (!cancelled) setCities(data.cities ?? []);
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
  }, []);

  useEffect(() => {
    const handler = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const results = useMemo(() => {
    const query = input.trim().toLowerCase();
    const list = query
      ? cities.filter((city) =>
          `${city.city} ${city.state}`.toLowerCase().includes(query)
        )
      : cities;
    return list.slice(0, 12);
  }, [cities, input]);

  const choose = (city: LiveCity) => {
    setInput(`${city.city}, ${city.state}`);
    setOpen(false);
    onSelect({
      state: city.state,
      city: city.city,
      label: `${city.city}, ${city.state}`,
    });
  };

  const submit = () => {
    const query = input.trim();
    if (!query) return;
    const exact = cities.find(
      (city) => city.city.toLowerCase() === query.toLowerCase()
    );
    if (exact) {
      choose(exact);
      return;
    }
    const prefix = cities.find(
      (city) =>
        city.city.toLowerCase().startsWith(query.toLowerCase()) ||
        `${city.city}, ${city.state}`.toLowerCase() === query.toLowerCase()
    );
    if (prefix) {
      choose(prefix);
      return;
    }
    setOpen(false);
    onSelect({ query, label: query });
  };

  return (
    <div ref={containerRef} className="relative w-full sm:max-w-md">
      <label className="mb-1 block text-sm font-medium text-secondary" htmlFor="live-city-search">
        Search city or state
      </label>
      <div className="flex gap-2">
        <input
          id="live-city-search"
          type="text"
          value={input}
          disabled={disabled}
          onChange={(event) => {
            setInput(event.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              submit();
            }
            if (event.key === "Escape") setOpen(false);
          }}
          placeholder="e.g. Delhi, Mumbai, Bengaluru"
          autoComplete="off"
          className="min-w-0 flex-1 rounded-md border border-gray-300 bg-white px-3 py-2 text-sm outline-none focus:border-primary focus:ring-1 focus:ring-primary disabled:bg-gray-100"
        />
        <button
          type="button"
          onClick={submit}
          disabled={disabled || !input.trim()}
          className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Search
        </button>
      </div>

      {open && (
        <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-md border border-gray-200 bg-white shadow-lg">
          {loading && (
            <p className="px-3 py-2 text-sm text-muted">Loading covered cities…</p>
          )}
          {!loading && error && (
            <p className="px-3 py-2 text-sm text-red-700">
              Could not load city list: {error}
            </p>
          )}
          {!loading && !error && results.length === 0 && (
            <p className="px-3 py-2 text-sm text-muted">
              No monitored city matches “{input}”. Press Search to check coverage.
            </p>
          )}
          {!loading &&
            !error &&
            results.map((city) => (
              <button
                key={`${city.state}-${city.city}`}
                type="button"
                onClick={() => choose(city)}
                className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-gray-50"
              >
                <span>
                  <span className="font-medium text-secondary">{city.city}</span>
                  <span className="text-muted"> · {city.state}</span>
                </span>
                <span
                  className={
                    "shrink-0 rounded-full px-2 py-0.5 text-xs " +
                    (city.has_current_data
                      ? "bg-emerald-50 text-emerald-700"
                      : "bg-amber-50 text-amber-700")
                  }
                >
                  {city.has_current_data
                    ? `${city.n_current_stations}/${city.n_stations} current`
                    : `${city.n_stations} station${city.n_stations === 1 ? "" : "s"}, none current`}
                </span>
              </button>
            ))}
        </div>
      )}
      <p className="mt-2 text-xs text-muted">
        Only locations with a reporting CPCB monitoring station appear in the
        list. You can still search for any city to check coverage.
      </p>
    </div>
  );
}
