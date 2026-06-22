import { useState } from 'react';
import type { FlightResult, SearchResponse } from '../types';
import { GlowButton } from './GlowButton';

interface ResultsPanelProps {
  data: SearchResponse;
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="glass-panel rounded-2xl p-4 transition hover:shadow-[0_8px_32px_rgba(14,165,233,0.1)]">
      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{label}</p>
      <p className="mt-1 font-[family-name:var(--font-display)] text-xl font-semibold text-slate-800">
        {value}
      </p>
    </div>
  );
}

function ScoreBadge({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-14 overflow-hidden rounded-full bg-slate-200">
        <div className="score-bar h-full rounded-full" style={{ width: `${pct}%` }} />
      </div>
      <span className="font-mono text-xs font-semibold text-sky-700">{score.toFixed(2)}</span>
    </div>
  );
}

function FlightIdCell({ flight }: { flight: FlightResult }) {
  const segments =
    flight.segment_flight_ids && flight.segment_flight_ids.length > 1
      ? flight.segment_flight_ids
      : flight.flight_id.split('·').map((s) => s.trim()).filter(Boolean);

  if (segments.length <= 1) {
    return <span className="font-medium text-slate-800">{flight.flight_id}</span>;
  }

  return (
    <div className="flex flex-col gap-0.5">
      {segments.map((seg) => (
        <span key={seg} className="font-medium leading-tight text-slate-800">
          {seg}
        </span>
      ))}
      {flight.via && (
        <span className="text-[10px] font-medium uppercase tracking-wide text-slate-400">
          via {flight.via}
        </span>
      )}
    </div>
  );
}

function VerifyLink({ href }: { href: string }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1 text-xs font-semibold text-amber-800 underline decoration-amber-300 underline-offset-2 hover:text-amber-950"
    >
      Verify →
    </a>
  );
}

function FlightRow({
  flight,
  rank,
  googleFlightsUrl,
}: {
  flight: FlightResult;
  rank: number;
  googleFlightsUrl: string;
}) {
  const isTop = rank === 1;
  return (
    <tr className={`border-b border-slate-200/80 transition hover:bg-sky-50/60 ${isTop ? 'bg-emerald-50/50' : ''}`}>
      <td className="px-3 py-3.5">
        <span
          className={`inline-flex h-6 w-6 items-center justify-center rounded-lg text-[11px] font-bold ${
            isTop
              ? 'bg-gradient-to-br from-amber-300 to-orange-400 text-white shadow-md shadow-amber-200/50'
              : 'bg-slate-100 text-slate-500'
          }`}
        >
          {rank}
        </span>
      </td>
      <td className="px-3 py-3.5">
        <FlightIdCell flight={flight} />
      </td>
      <td className="px-3 py-3.5 text-slate-600">{flight.carrier}</td>
      <td className="px-3 py-3.5 text-slate-500">{flight.depart_time ?? '—'}</td>
      <td className="px-3 py-3.5 text-slate-500">{flight.stops ?? '—'}</td>
      <td className="px-3 py-3.5 font-semibold text-emerald-700">${flight.price.toFixed(0)}</td>
      <td className="px-3 py-3.5">
        <VerifyLink href={googleFlightsUrl} />
      </td>
      <td className="px-3 py-3.5 text-slate-600">{flight.duration_hours.toFixed(1)}h</td>
      <td className="px-3 py-3.5">
        <ScoreBadge score={flight.convenience_score} />
      </td>
    </tr>
  );
}

export function ResultsPanel({ data }: ResultsPanelProps) {
  const [showWeights, setShowWeights] = useState(false);
  const top = data.top_pick;

  if (!top) return null;

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-[family-name:var(--font-display)] text-2xl font-semibold text-slate-800">
            {data.route}
          </h2>
          {data.notes && (
            <p className="mt-1 text-xs text-slate-500">{data.notes}</p>
          )}
        </div>
        <a href={data.google_flights_url} target="_blank" rel="noopener noreferrer">
          <GlowButton variant="amber">Verify on Google Flights →</GlowButton>
        </a>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Top pick" value={`${top.carrier}`} />
        <MetricCard label="Est. price" value={`$${top.price.toFixed(0)}`} />
        <MetricCard label="Duration" value={`${top.duration_hours.toFixed(1)}h`} />
        <MetricCard label="Score" value={top.convenience_score.toFixed(2)} />
      </div>

      <div className="glass-panel overflow-hidden rounded-3xl">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-white/50 text-[10px] uppercase tracking-wider text-slate-500">
                <th className="px-3 py-2.5">#</th>
                <th className="px-3 py-2.5">Flight</th>
                <th className="px-3 py-2.5">Carrier</th>
                <th className="px-3 py-2.5">Departs</th>
                <th className="px-3 py-2.5">Stops</th>
                <th className="px-3 py-2.5">Est. price</th>
                <th className="px-3 py-2.5">Verify fare</th>
                <th className="px-3 py-2.5">Time</th>
                <th className="px-3 py-2.5">Score</th>
              </tr>
            </thead>
            <tbody>
              {data.flights.map((flight, i) => (
                <FlightRow
                  key={`${flight.flight_id}-${i}`}
                  flight={flight}
                  rank={i + 1}
                  googleFlightsUrl={data.google_flights_url}
                />
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <button
        type="button"
        onClick={() => setShowWeights((v) => !v)}
        className="glow-btn glow-btn-ghost w-full rounded-2xl px-4 py-3 text-sm"
      >
        {showWeights ? 'Hide weights' : 'Scoring weights'}
      </button>

      {showWeights && (
        <div className="grid gap-2 sm:grid-cols-5">
          {Object.entries(data.weights).map(([key, weight]) => (
            <div
              key={key}
              className="glass-panel rounded-xl p-3 text-center transition hover:shadow-[0_4px_20px_rgba(14,165,233,0.08)]"
            >
              <p className="text-[10px] capitalize text-slate-500">{key.replace('_', ' ')}</p>
              <p className="mt-0.5 font-[family-name:var(--font-display)] text-lg font-semibold text-sky-700">
                {(weight * 100).toFixed(0)}%
              </p>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
