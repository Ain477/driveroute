import { ThemeProvider } from '@mui/material';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { theme } from '../theme';
import { makePlan, makeStop } from '../test/fixtures';
import { ResultsPanel } from './ResultsPanel';

function renderPanel(ui: React.ReactElement) {
  return render(<ThemeProvider theme={theme}>{ui}</ThemeProvider>);
}

describe('ResultsPanel', () => {
  it('renders nothing before a plan exists', () => {
    const { container } = renderPanel(<ResultsPanel plan={null} onSelectStop={() => {}} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('shows totals and the stop list, and reports clicks by index', () => {
    const onSelectStop = vi.fn();
    const plan = makePlan({
      fuel_stops: [makeStop(), makeStop({ name: 'HUCKS FOOD & FUEL #379', city: 'Anna', mile_marker: 649.7, gallons: 30.7, cost: 89.92 })],
    });
    renderPanel(<ResultsPanel plan={plan} onSelectStop={onSelectStop} />);

    expect(screen.getByText('Total fuel cost')).toBeInTheDocument();
    expect(screen.getByText('$135.84')).toBeInTheDocument();
    expect(screen.getByText('967.5 mi')).toBeInTheDocument();
    expect(screen.getByText('HUCKS FOOD & FUEL #379')).toBeInTheDocument();

    fireEvent.click(screen.getByText('HUCKS FOOD & FUEL #379'));
    expect(onSelectStop).toHaveBeenCalledWith(1);
  });

  it('shows the no-stop estimate card when the trip needs no purchase', () => {
    renderPanel(<ResultsPanel plan={makePlan({ fuel_stops: [], total_fuel_cost: 0 })} onSelectStop={() => {}} />);

    expect(screen.getByText('No fuel stop needed')).toBeInTheDocument();
    expect(screen.getByText('Est. fuel cost')).toBeInTheDocument();
    expect(screen.getAllByText('$272.85').length).toBeGreaterThan(0);
    expect(document.body.textContent).toContain('full 50-gallon tank');
  });

  it('shows n/a when no station near the route can price the estimate', () => {
    const plan = makePlan({
      fuel_stops: [],
      fuel_estimate: {
        assumes_full_tank_at_start: true,
        tank_gallons: 50,
        gallons_used: 2,
        cheapest_price_per_gallon: null,
        estimated_cost: null,
      },
    });
    renderPanel(<ResultsPanel plan={plan} onSelectStop={() => {}} />);

    expect(screen.getAllByText('n/a').length).toBeGreaterThan(0);
    expect(screen.getByText('No station on route')).toBeInTheDocument();
  });
});
