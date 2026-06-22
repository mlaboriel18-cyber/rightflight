import type { FormEvent } from 'react';
import type { IntentOption, SearchFormState } from '../types';
import { GlowButton } from './GlowButton';
import { PlacePicker } from './PlacePicker';

interface SearchPanelProps {
  form: SearchFormState;
  intents: IntentOption[];
  loading: boolean;
  googleFlightsUrl: string | null;
  onChange: (patch: Partial<SearchFormState>) => void;
  onSubmit: () => void;
}

export function SearchPanel({
  form,
  intents,
  loading,
  googleFlightsUrl,
  onChange,
  onSubmit,
}: SearchPanelProps) {
  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    onSubmit();
  };

  return (
    <section className="glass-panel rounded-3xl p-6 sm:p-7">
      <h2 className="font-[family-name:var(--font-display)] text-2xl font-semibold text-slate-800">
        Search
      </h2>

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <PlacePicker
            label="From"
            value={form.origin}
            onChange={(origin) => onChange({ origin })}
          />
          <PlacePicker
            label="To"
            value={form.destination}
            onChange={(destination) => onChange({ destination })}
          />
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:gap-4">
          <label className="block min-w-0 flex-1 sm:min-w-[11rem]">
            <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Depart
            </span>
            <input
              type="date"
              className="field-input field-input-date"
              value={form.departDate}
              onChange={(e) => onChange({ departDate: e.target.value })}
            />
          </label>

          <label className="flex shrink-0 items-center gap-2 pb-2 sm:pb-3">
            <input
              type="checkbox"
              checked={form.roundTrip}
              className="h-4 w-4 rounded accent-sky-500"
              onChange={(e) => onChange({ roundTrip: e.target.checked })}
            />
            <span className="text-sm text-slate-600">Round trip</span>
          </label>
        </div>

        {form.roundTrip && (
          <label className="block">
            <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Return
            </span>
            <input
              type="date"
              className="field-input field-input-date"
              value={form.returnDate}
              min={form.departDate}
              onChange={(e) => onChange({ returnDate: e.target.value })}
            />
          </label>
        )}

        <label className="block">
          <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Loyalty (optional)
          </span>
          <input
            className="field-input"
            value={form.loyaltyProgram}
            placeholder="SkyMiles, Star Alliance…"
            onChange={(e) => onChange({ loyaltyProgram: e.target.value })}
          />
        </label>

        <label className="block">
          <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Profile
          </span>
          <select
            className="field-input"
            value={form.intent}
            onChange={(e) => onChange({ intent: e.target.value })}
          >
            {intents.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>

        <div className="flex flex-col gap-3 pt-1">
          <GlowButton type="submit" variant="sky" fullWidth disabled={loading}>
            {loading ? 'Searching…' : 'Find best flights'}
          </GlowButton>

          {googleFlightsUrl && (
            <a href={googleFlightsUrl} target="_blank" rel="noopener noreferrer">
              <GlowButton variant="emerald" fullWidth type="button" className="w-full">
                Google Flights
              </GlowButton>
            </a>
          )}
        </div>
      </form>
    </section>
  );
}
