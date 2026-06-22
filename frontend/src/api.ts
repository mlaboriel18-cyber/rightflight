import type { IntentOption, PlaceSelection, SearchFormState, SearchResponse } from './types';

function toPlaceSelection(raw: Record<string, unknown>): PlaceSelection {
  return {
    iataCode: String(raw.iata_code),
    placeType: raw.place_type as PlaceSelection['placeType'],
    label: String(raw.label),
    display: String(raw.display),
    cityName: String(raw.city_name),
    state: raw.state ? String(raw.state) : null,
    country: String(raw.country),
    countryCode: String(raw.country_code),
    airportName: raw.airport_name ? String(raw.airport_name) : null,
  };
}

export async function fetchIntents(): Promise<IntentOption[]> {
  const res = await fetch('/api/intents');
  if (!res.ok) throw new Error('Could not load traveler profiles.');
  return res.json();
}

export async function fetchPlaces(query: string): Promise<PlaceSelection[]> {
  const res = await fetch(`/api/places?q=${encodeURIComponent(query)}`);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail ?? 'Could not load place suggestions.');
  }
  return (data as Record<string, unknown>[]).map(toPlaceSelection);
}

export async function searchFlights(form: SearchFormState): Promise<SearchResponse> {
  if (!form.origin || !form.destination) {
    throw new Error('Select origin and destination from the suggestions list.');
  }

  const body: Record<string, string> = {
    origin: form.origin.iataCode.toUpperCase(),
    destination: form.destination.iataCode.toUpperCase(),
    origin_label: form.origin.label,
    destination_label: form.destination.label,
    depart_date: form.departDate,
    intent: form.intent,
  };

  if (form.loyaltyProgram.trim()) {
    body.loyalty_program = form.loyaltyProgram.trim();
  }
  if (form.roundTrip && form.returnDate) {
    body.return_date = form.returnDate;
  }

  const res = await fetch('/api/search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail ?? 'Search failed. Please try again.');
  }
  return data;
}

export function defaultDepartDate(): string {
  const d = new Date();
  d.setDate(d.getDate() + 14);
  return d.toISOString().slice(0, 10);
}

export function defaultReturnDate(depart: string): string {
  const d = new Date(depart);
  d.setDate(d.getDate() + 7);
  return d.toISOString().slice(0, 10);
}

export const defaultOrigin: PlaceSelection = {
  iataCode: 'JFK',
  placeType: 'airport',
  label: 'New York, NY, United States',
  display: 'John F. Kennedy International Airport — New York, NY, United States · JFK',
  cityName: 'New York',
  state: 'NY',
  country: 'United States',
  countryCode: 'US',
  airportName: 'John F. Kennedy International Airport',
};

export const defaultDestination: PlaceSelection = {
  iataCode: 'LAX',
  placeType: 'airport',
  label: 'Los Angeles, CA, United States',
  display: 'Los Angeles International Airport — Los Angeles, CA, United States · LAX',
  cityName: 'Los Angeles',
  state: 'CA',
  country: 'United States',
  countryCode: 'US',
  airportName: 'Los Angeles International Airport',
};
