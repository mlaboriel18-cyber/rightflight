export interface IntentOption {
  label: string;
  value: string;
}

export interface PlaceSelection {
  iataCode: string;
  placeType: 'airport' | 'city';
  label: string;
  display: string;
  cityName: string;
  state?: string | null;
  country: string;
  countryCode: string;
  airportName?: string | null;
}

export interface FlightResult {
  flight_id: string;
  carrier: string;
  price: number;
  duration_hours: number;
  friction_index: number;
  on_time_performance: number;
  alliance_affinity: number;
  convenience_score: number;
  stops?: number;
  depart_time?: string;
  via?: string;
  segment_flight_ids?: string[];
  u_price?: number;
  u_duration?: number;
  u_friction?: number;
  u_reliability?: number;
  u_affinity?: number;
}

export interface SearchResponse {
  route: string;
  google_flights_url: string;
  weights: Record<string, number>;
  flights: FlightResult[];
  top_pick: FlightResult | null;
  source: string;
  notes: string | null;
}

export interface SearchFormState {
  origin: PlaceSelection | null;
  destination: PlaceSelection | null;
  departDate: string;
  returnDate: string;
  roundTrip: boolean;
  loyaltyProgram: string;
  intent: string;
}
