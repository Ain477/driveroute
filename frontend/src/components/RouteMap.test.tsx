import { ThemeProvider } from '@mui/material';
import { render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { theme } from '../theme';
import { makePlan, makeStation } from '../test/fixtures';
import { RouteMap } from './RouteMap';

vi.mock('leaflet', () => ({
  default: {
    divIcon: () => ({}),
    latLngBounds: (points: unknown) => points,
  },
}));

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children?: ReactNode }) => <div data-testid="map">{children}</div>,
  TileLayer: () => null,
  Polyline: () => null,
  Popup: ({ children }: { children?: ReactNode }) => <div>{children}</div>,
  CircleMarker: ({ children }: { children?: ReactNode }) => <div data-testid="station-dot">{children}</div>,
  Marker: ({ children }: { children?: ReactNode }) => <div data-testid="planned-stop">{children}</div>,
  useMap: () => ({ fitBounds: vi.fn(), flyTo: vi.fn(), once: vi.fn(), off: vi.fn(), getZoom: () => 10 }),
}));

function renderMap(ui: React.ReactElement) {
  return render(<ThemeProvider theme={theme}>{ui}</ThemeProvider>);
}

describe('RouteMap', () => {
  it('renders the map shell without a plan', () => {
    renderMap(<RouteMap plan={null} focus={null} loading={false} />);
    expect(screen.getByTestId('map')).toBeInTheDocument();
    expect(screen.queryByTestId('planned-stop')).not.toBeInTheDocument();
  });

  it('shows a pin for the chosen station and a dot for the others', () => {
    const plan = makePlan({
      all_stations: [makeStation(), makeStation({ name: 'Pass By Fuels', chosen: false, mile_marker: 300 })],
    });
    renderMap(<RouteMap plan={plan} focus={null} loading={false} />);

    expect(screen.getByTestId('planned-stop')).toBeInTheDocument();
    expect(screen.getByTestId('station-dot')).toBeInTheDocument();
    expect(screen.getByText('1. EXTRA MILE TRUCK STOP')).toBeInTheDocument();
    expect(screen.getByText('Pass By Fuels')).toBeInTheDocument();
  });

  it('shows the planning pill while loading', () => {
    renderMap(<RouteMap plan={null} focus={null} loading />);
    expect(screen.getByText('Planning route')).toBeInTheDocument();
  });
});
