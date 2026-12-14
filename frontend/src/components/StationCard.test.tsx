import { ThemeProvider } from '@mui/material';
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { theme } from '../theme';
import { makeStation, makeStop } from '../test/fixtures';
import { StationCard } from './StationCard';

function renderCard(ui: React.ReactElement) {
  return render(<ThemeProvider theme={theme}>{ui}</ThemeProvider>);
}

describe('StationCard', () => {
  it('shows the stop number, fill-up, and cheaper-fuel hint for a planned stop', () => {
    renderCard(<StationCard station={makeStation()} stop={makeStop()} number={1} />);

    expect(screen.getByText('1. EXTRA MILE TRUCK STOP')).toBeInTheDocument();
    expect(document.body.textContent).toContain('Hooks, TX');
    expect(screen.getByText('16.3 gal = $45.92')).toBeInTheDocument();
    expect(screen.getByText(/Cheaper fuel 88 mi ahead/)).toBeInTheDocument();
  });

  it('labels unplanned stations and says when no cheaper fuel is ahead', () => {
    renderCard(
      <StationCard station={makeStation({ name: 'Pass By Fuels', chosen: false, cheaper_ahead: null })} stop={null} number={null} />,
    );

    expect(screen.getByText('Pass By Fuels')).toBeInTheDocument();
    expect(screen.getByText('Not a planned stop')).toBeInTheDocument();
    expect(screen.getByText('No cheaper fuel ahead on this route')).toBeInTheDocument();
  });
});
