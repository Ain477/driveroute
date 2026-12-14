import { ThemeProvider } from '@mui/material';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { theme } from '../theme';
import { PlaceField } from './PlaceField';

vi.mock('../api', () => ({ fetchPlaces: vi.fn() }));

import { fetchPlaces } from '../api';

const mockedFetchPlaces = vi.mocked(fetchPlaces);

afterEach(() => {
  vi.useRealTimers();
  mockedFetchPlaces.mockReset();
});

function renderField(value: string, onChange = vi.fn()) {
  render(
    <ThemeProvider theme={theme}>
      <PlaceField label="Start" value={value} onChange={onChange} />
    </ThemeProvider>,
  );
  return onChange;
}

describe('PlaceField', () => {
  it('searches after the debounce for a searchable query', async () => {
    vi.useFakeTimers();
    mockedFetchPlaces.mockResolvedValue(['Dallas, Texas']);
    renderField('Dal');

    await vi.advanceTimersByTimeAsync(400);

    expect(mockedFetchPlaces).toHaveBeenCalledWith('Dal', expect.any(AbortSignal));
  });

  it('does not search for short queries and offers presets instead', async () => {
    mockedFetchPlaces.mockResolvedValue([]);
    renderField('');

    fireEvent.keyDown(screen.getByLabelText('Start'), { key: 'ArrowDown' });

    expect(await screen.findByRole('option', { name: 'Dallas, TX' })).toBeInTheDocument();
    expect(mockedFetchPlaces).not.toHaveBeenCalled();
  });

  it('shows server suggestions for typed text', async () => {
    mockedFetchPlaces.mockResolvedValue(['Dallas, Texas', 'Dallas, Georgia']);
    const onChange = renderField('Dallas');

    await waitFor(() => expect(mockedFetchPlaces).toHaveBeenCalled());
    fireEvent.keyDown(screen.getByLabelText('Start'), { key: 'ArrowDown' });

    expect(await screen.findByRole('option', { name: 'Dallas, Georgia' })).toBeInTheDocument();
    expect(onChange).not.toHaveBeenCalled();
  });
});
