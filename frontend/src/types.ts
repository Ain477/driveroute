/** Shapes of the JSON the Django API returns. Field names match `fuel/services/route_planner.py`. */

/** One suggestion from /api/places/. */
export interface Place {
  label: string;
  lat: number;
  lng: number;
}

/** A cheaper station further along the route, shown as a hint on a station. */
export interface CheaperAhead {
  miles_ahead: number;
  name: string;
  city: string;
  state: string;
  price_per_gallon: number;
}

/** One driving segment of a trip plan, from `legs`. */
export interface Leg {
  from: string;
  to: string;
  route_miles: number;
  detour_miles: number;
}

/** A station near the route, from `all_stations`. `chosen` marks a planned stop. */
export interface Station {
  name: string;
  address: string;
  city: string;
  state: string;
  lat: number;
  lng: number;
  mile_marker: number;
  price_per_gallon: number;
  detour_miles: number;
  chosen: boolean;
  cheaper_ahead: CheaperAhead | null;
}

/** A planned fuel stop, from `fuel_stops`, in route order. */
export interface FuelStop {
  name: string;
  address: string;
  city: string;
  state: string;
  lat: number;
  lng: number;
  mile_marker: number;
  miles_from_previous_stop: number;
  detour_miles: number;
  price_per_gallon: number;
  gallons: number;
  cost: number;
  cheaper_ahead: CheaperAhead | null;
}

/** What the trip burns and what it would cost, shown when no stop is needed. */
export interface FuelEstimate {
  assumes_full_tank_at_start: boolean;
  tank_gallons: number;
  gallons_used: number;
  cheapest_price_per_gallon: number | null;
  estimated_cost: number | null;
}

/** A successful /api/route/ response. `route.coordinates` are [lng, lat] pairs (GeoJSON order). */
export interface TripPlan {
  route: {
    type: 'LineString';
    coordinates: [number, number][];
    distance_miles: number;
    duration_minutes: number;
  };
  fuel_stops: FuelStop[];
  all_stations: Station[];
  legs: Leg[];
  total_gallons: number;
  total_fuel_cost: number;
  total_distance_miles: number;
  mpg: number;
  tank_gallons: number;
  range_miles: number;
  fuel_estimate: FuelEstimate;
}

/** Error body from the API: `message` is written for people, `detail` is the technical cause. */
export interface ApiErrorBody {
  error?: string;
  message?: string;
  detail?: string;
}
