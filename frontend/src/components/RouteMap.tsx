import { Box, CircularProgress, Paper, Typography } from '@mui/material';
import L, { type LatLngBoundsExpression, type LatLngTuple, type Marker as LeafletMarker } from 'leaflet';
import { type RefObject, useEffect, useMemo, useRef } from 'react';
import { MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from 'react-leaflet';

import type { FuelStop, Station, TripPlan } from '../types';
import { StationCard } from './StationCard';

const DEFAULT_CENTER: LatLngTuple = [39.5, -98.35];
const TILE_URL = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}';
const TILE_ATTRIBUTION = 'Tiles &copy; Esri &mdash; Esri, HERE, Garmin, OpenStreetMap contributors';
const ROUTE_STYLE = { color: '#1565c0', weight: 4, opacity: 0.85 };
const STOP_ZOOM = 9;

/** Blue pin with a white fuel pump in the middle, used for planned fuel stops. */
const FUEL_PIN_SVG = `<svg width="25" height="41" viewBox="0 0 25 41">
    <path d="M12.5 0C5.6 0 0 5.6 0 12.5 0 21.9 12.5 41 12.5 41S25 21.9 25 12.5C25 5.6 19.4 0 12.5 0z"
          fill="#2a81cb" stroke="#1e6cb0" stroke-width="1"/>
    <circle cx="12.5" cy="12.5" r="8" fill="#fff"/>
    <g fill="#2a81cb">
      <rect x="8" y="8" width="6" height="8.5" rx="0.8"/>
      <rect x="9" y="9.2" width="4" height="2.2" fill="#fff"/>
      <rect x="7" y="16.5" width="8" height="1.2"/>
      <path d="M14 10.5h0.8a1 1 0 0 1 1 1V15a0.9 0.9 0 0 0 1.8 0V10.2l-1.4-1.4"
            stroke="#2a81cb" stroke-width="0.9" fill="none"/>
    </g></svg>`;

const fuelIcon = L.divIcon({
  className: 'fuel-icon',
  html: FUEL_PIN_SVG,
  iconSize: [25, 41],
  iconAnchor: [12.5, 41],
  popupAnchor: [0, -34],
});

/** Small red fuel pump, used for stations that are not part of the plan. */
const PUMP_SVG = `<svg width="18" height="18" viewBox="0 0 24 24">
    <rect x="3" y="3" width="11" height="18" rx="2" fill="#d32f2f" stroke="#fff" stroke-width="1"/>
    <rect x="6" y="6" width="5" height="4" rx="0.5" fill="#fff"/>
    <path d="M14 9h2a2 2 0 0 1 2 2v6a1.5 1.5 0 0 0 3 0V8l-2-2" fill="none" stroke="#d32f2f" stroke-width="1.6" stroke-linecap="round"/>
    <rect x="2" y="20" width="13" height="2" rx="1" fill="#b71c1c"/>
  </svg>`;

/** Unplanned pumps are drawn at 70% so they sit behind the planned blue pins. */
const PUMP_OPACITY = 0.5;

const pumpIcon = L.divIcon({
  className: 'pump-icon',
  html: PUMP_SVG,
  iconSize: [18, 18],
  iconAnchor: [9, 9],
  popupAnchor: [0, -9],
});

/** A request to fly to one planned stop. `nonce` changes on every click, so clicking the same stop again still moves the map. */
export interface StopFocus {
  index: number;
  nonce: number;
}

interface Props {
  plan: TripPlan | null;
  focus: StopFocus | null;
  loading: boolean;
}

/** Fits the map to the route whenever a new route arrives. */
function FitRoute({ bounds }: { bounds: LatLngBoundsExpression | null }) {
  const map = useMap();
  useEffect(() => {
    if (bounds) map.fitBounds(bounds, { padding: [40, 40] });
  }, [bounds, map]);
  return null;
}

/** Flies to the focused stop and opens its popup once the move finishes. */
function FocusStop({ focus, markers }: { focus: StopFocus | null; markers: RefObject<Map<number, LeafletMarker>> }) {
  const map = useMap();
  useEffect(() => {
    const marker = focus ? markers.current?.get(focus.index) : undefined;
    if (!marker) return;
    const openPopup = () => marker.openPopup();
    map.once('moveend', openPopup);
    map.flyTo(marker.getLatLng(), Math.max(map.getZoom(), STOP_ZOOM), { duration: 1.2, easeLinearity: 0.25 });
    return () => {
      map.off('moveend', openPopup);
    };
  }, [focus, map, markers]);
  return null;
}

/**
 * Leaflet map showing the route, every candidate station and the planned stops.
 * Stations open a popup with their details; planned stops use the fuel-pump pin.
 */
export function RouteMap({ plan, focus, loading }: Props) {
  // Marker instances keyed by planned-stop index, so the stop list can open a popup.
  const markers = useRef(new Map<number, LeafletMarker>());

  const routeLatLngs = useMemo<LatLngTuple[]>(
    () => (plan ? plan.route.coordinates.map(([lng, lat]) => [lat, lng]) : []),
    [plan],
  );
  const bounds = useMemo(() => (routeLatLngs.length ? L.latLngBounds(routeLatLngs) : null), [routeLatLngs]);

  return (
    <Box sx={{ position: 'absolute', inset: 0, opacity: loading ? 0.55 : 1, transition: 'opacity 0.2s' }}>
      <MapContainer center={DEFAULT_CENTER} zoom={4} style={{ height: '100%', width: '100%' }}>
        <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} maxZoom={19} />
        {plan && (
          <>
            <Polyline positions={routeLatLngs} pathOptions={ROUTE_STYLE} />
            {plan.all_stations.map((station, i) => {
              const stopIndex = plan.fuel_stops.findIndex(
                (f) => f.name === station.name && f.mile_marker === station.mile_marker,
              );
              const stop = stopIndex >= 0 ? plan.fuel_stops[stopIndex] : null;
              return (
                <StationMarker
                  key={`${station.name}-${station.mile_marker}-${i}`}
                  station={station}
                  stop={stop}
                  stopIndex={stopIndex}
                  markers={markers}
                />
              );
            })}
          </>
        )}
        <FitRoute bounds={bounds} />
        <FocusStop focus={focus} markers={markers} />
      </MapContainer>

      {loading && (
        <Paper
          elevation={3}
          sx={{
            position: 'absolute',
            top: 12,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 800,
            px: 2,
            py: 1,
            borderRadius: 999,
            display: 'flex',
            alignItems: 'center',
            gap: 1,
          }}
        >
          <CircularProgress size={16} />
          <Typography variant="body2">Planning route</Typography>
        </Paper>
      )}
    </Box>
  );
}

interface StationMarkerProps {
  station: Station;
  stop: FuelStop | null;
  stopIndex: number;
  markers: RefObject<Map<number, LeafletMarker>>;
}

/** One station on the map: the blue fuel pin for a planned stop, a small red pump otherwise. */
function StationMarker({ station, stop, stopIndex, markers }: StationMarkerProps) {
  const popup = (
    <Popup minWidth={240}>
      <StationCard station={station} stop={stop} number={stop ? stopIndex + 1 : null} />
    </Popup>
  );

  if (station.chosen && stopIndex >= 0) {
    return (
      <Marker
        position={[station.lat, station.lng]}
        icon={fuelIcon}
        ref={(marker) => {
          if (marker) markers.current?.set(stopIndex, marker);
          else markers.current?.delete(stopIndex);
        }}
      >
        {popup}
      </Marker>
    );
  }

  return (
    <Marker position={[station.lat, station.lng]} icon={pumpIcon} opacity={PUMP_OPACITY}>
      {popup}
    </Marker>
  );
}
