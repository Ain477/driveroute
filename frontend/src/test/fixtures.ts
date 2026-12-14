import type { FuelStop, Station, TripPlan } from '../types';

export const CHEAPER_AHEAD = {
  name: 'Cheap Stop',
  city: 'Texarkana',
  state: 'TX',
  price_per_gallon: 2.79,
  miles_ahead: 88,
};

export function makeStation(overrides: Partial<Station> = {}): Station {
  return {
    name: 'EXTRA MILE TRUCK STOP',
    address: '1 Highway 82',
    city: 'Hooks',
    state: 'TX',
    lat: 33.47,
    lng: -94.28,
    mile_marker: 163,
    price_per_gallon: 2.8173,
    detour_miles: 0.6,
    chosen: true,
    cheaper_ahead: CHEAPER_AHEAD,
    ...overrides,
  };
}

export function makeStop(overrides: Partial<FuelStop> = {}): FuelStop {
  return {
    name: 'EXTRA MILE TRUCK STOP',
    address: '1 Highway 82',
    city: 'Hooks',
    state: 'TX',
    lat: 33.47,
    lng: -94.28,
    mile_marker: 163,
    miles_from_previous_stop: 163,
    detour_miles: 0.6,
    price_per_gallon: 2.8173,
    gallons: 16.3,
    cost: 45.92,
    cheaper_ahead: CHEAPER_AHEAD,
    ...overrides,
  };
}

export function makePlan(overrides: Partial<TripPlan> = {}): TripPlan {
  return {
    route: {
      type: 'LineString',
      coordinates: [
        [-96.797, 32.7767],
        [-87.6298, 41.8781],
      ],
      distance_miles: 967.5,
      duration_minutes: 908.2,
    },
    fuel_stops: [makeStop()],
    all_stations: [makeStation()],
    legs: [{ from: 'start', to: 'EXTRA MILE TRUCK STOP', route_miles: 163, detour_miles: 0.6 }],
    total_gallons: 47,
    total_fuel_cost: 135.84,
    total_distance_miles: 967.5,
    mpg: 10,
    tank_gallons: 50,
    range_miles: 500,
    fuel_estimate: {
      assumes_full_tank_at_start: true,
      tank_gallons: 50,
      gallons_used: 96.75,
      cheapest_price_per_gallon: 2.82,
      estimated_cost: 272.85,
    },
    ...overrides,
  };
}
