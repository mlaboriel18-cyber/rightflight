import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  defaultDepartDate,
  defaultDestination,
  defaultOrigin,
  defaultReturnDate,
  fetchIntents,
  searchFlights,
} from './api';
import { Header } from './components/Header';
import { InteractiveBackground } from './components/InteractiveBackground';
import { ResultsPanel } from './components/ResultsPanel';
import { SearchPanel } from './components/SearchPanel';
import type { IntentOption, SearchFormState, SearchResponse } from './types';
import { buildGoogleFlightsPreviewUrl } from './utils/googleFlights';

const initialDepart = defaultDepartDate();

function App() {
  const [intents, setIntents] = useState<IntentOption[]>([]);
  const [form, setForm] = useState<SearchFormState>({
    origin: defaultOrigin,
    destination: defaultDestination,
    departDate: initialDepart,
    returnDate: defaultReturnDate(initialDepart),
    roundTrip: false,
    loyaltyProgram: '',
    intent: 'default',
  });
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchIntents()
      .then(setIntents)
      .catch(() =>
        setIntents([
          { label: 'Balanced', value: 'default' },
          { label: 'Business — urgent', value: 'business_urgent' },
          { label: 'Budget', value: 'budget_backpacker' },
          { label: 'Family leisure', value: 'family_leisure' },
        ]),
      );
  }, []);

  const previewGoogleUrl = useMemo(() => buildGoogleFlightsPreviewUrl(form), [form]);

  const patchForm = useCallback((patch: Partial<SearchFormState>) => {
    setForm((prev) => {
      const next = { ...prev, ...patch };
      if (patch.departDate && next.returnDate < patch.departDate) {
        next.returnDate = defaultReturnDate(patch.departDate);
      }
      return next;
    });
  }, []);

  const handleSearch = async () => {
    setError(null);
    if (!form.origin || !form.destination) {
      setError('Select origin and destination from the suggestions list.');
      return;
    }
    if (form.origin.iataCode === form.destination.iataCode) {
      setError('Origin and destination must differ.');
      return;
    }

    setLoading(true);
    try {
      const data = await searchFlights(form);
      setResults(data);
    } catch (err) {
      setResults(null);
      setError(err instanceof Error ? err.message : 'Search failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <InteractiveBackground />
      <div className="relative mx-auto min-h-screen max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
        <Header />

        <main className="mt-7 grid gap-7 lg:grid-cols-[minmax(0,360px)_1fr]">
          <SearchPanel
            form={form}
            intents={intents}
            loading={loading}
            googleFlightsUrl={previewGoogleUrl}
            onChange={patchForm}
            onSubmit={handleSearch}
          />

          <div className="space-y-5">
            {error && (
              <div className="rounded-2xl border border-rose-200 bg-rose-50/90 px-4 py-3 text-sm text-rose-700">
                {error}
              </div>
            )}

            {loading && (
              <div className="glass-panel flex flex-col items-center justify-center rounded-3xl py-24">
                <div className="h-10 w-10 animate-spin rounded-full border-2 border-sky-200 border-t-sky-500" />
              </div>
            )}

            {!loading && results && <ResultsPanel data={results} />}

            {!loading && !results && !error && (
              <div className="glass-panel flex min-h-[280px] items-center justify-center rounded-3xl px-8">
                <p className="font-[family-name:var(--font-display)] text-2xl text-slate-400">
                  Your ranked flights appear here
                </p>
              </div>
            )}
          </div>
        </main>
      </div>
    </>
  );
}

export default App;
