import { useEffect, useId, useRef, useState } from 'react';
import { fetchPlaces } from '../api';
import type { PlaceSelection } from '../types';

interface PlacePickerProps {
  label: string;
  value: PlaceSelection | null;
  onChange: (place: PlaceSelection | null) => void;
}

export function PlacePicker({ label, value, onChange }: PlacePickerProps) {
  const listboxId = useId();
  const rootRef = useRef<HTMLDivElement>(null);
  const [query, setQuery] = useState(value?.display ?? '');
  const [suggestions, setSuggestions] = useState<PlaceSelection[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (value) {
      setQuery(value.display);
    }
  }, [value]);

  useEffect(() => {
    if (!open) return;

    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      return;
    }

    if (value && trimmed === value.display) {
      setSuggestions([]);
      return;
    }

    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const places = await fetchPlaces(trimmed);
        setSuggestions(places);
      } catch (err) {
        setSuggestions([]);
        setError(err instanceof Error ? err.message : 'Could not load places.');
      } finally {
        setLoading(false);
      }
    }, 280);

    return () => window.clearTimeout(timer);
  }, [query, open, value]);

  useEffect(() => {
    const handleClick = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  const handleInputChange = (next: string) => {
    setQuery(next);
    setOpen(true);
    if (value && next !== value.display) {
      onChange(null);
    }
  };

  const handleSelect = (place: PlaceSelection) => {
    onChange(place);
    setQuery(place.display);
    setOpen(false);
    setSuggestions([]);
    setError(null);
  };

  return (
    <label className="block">
      <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
        {label}
      </span>
      <div ref={rootRef} className="relative">
        <input
          className="field-input"
          value={query}
          placeholder="City or airport"
          autoComplete="off"
          role="combobox"
          aria-expanded={open}
          aria-controls={listboxId}
          onFocus={() => setOpen(true)}
          onChange={(e) => handleInputChange(e.target.value)}
        />

        {value && (
          <p className="mt-1 text-[11px] font-medium text-sky-700">
            Selected: {value.iataCode}
            {value.placeType === 'city' ? ' (all airports)' : ''}
          </p>
        )}

        {open && (loading || suggestions.length > 0 || error) && (
          <ul
            id={listboxId}
            className="place-suggestions absolute z-20 mt-1 max-h-64 w-full overflow-y-auto rounded-2xl border border-slate-200 bg-white/95 p-1 shadow-xl backdrop-blur"
          >
            {loading && (
              <li className="px-3 py-2 text-xs text-slate-500">Searching places…</li>
            )}
            {error && !loading && (
              <li className="px-3 py-2 text-xs text-rose-600">{error}</li>
            )}
            {!loading &&
              suggestions.map((place) => (
                <li key={`${place.placeType}-${place.iataCode}`}>
                  <button
                    type="button"
                    className="place-suggestion-btn w-full rounded-xl px-3 py-2.5 text-left"
                    onMouseDown={(e) => e.preventDefault()}
                    onClick={() => handleSelect(place)}
                  >
                    <span className="block text-sm font-medium text-slate-800">
                      {place.placeType === 'city' ? place.label : place.airportName}
                    </span>
                    <span className="mt-0.5 block text-xs text-slate-500">
                      {place.placeType === 'city'
                        ? `${place.iataCode} · all airports`
                        : `${place.label} · ${place.iataCode}`}
                    </span>
                  </button>
                </li>
              ))}
          </ul>
        )}
      </div>
    </label>
  );
}
