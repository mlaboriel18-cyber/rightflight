import type { SearchFormState } from '../types';

export function buildGoogleFlightsPreviewUrl(form: SearchFormState): string | null {
  if (!form.origin || !form.destination) return null;

  const origin = form.origin.iataCode.toUpperCase();
  const destination = form.destination.iataCode.toUpperCase();
  const depart = form.departDate;

  let query = `Flights from ${origin} to ${destination} on ${depart}`;
  if (form.roundTrip && form.returnDate) {
    query += ` through ${form.returnDate}`;
  }

  return `https://www.google.com/travel/flights?q=${encodeURIComponent(query)}`;
}
