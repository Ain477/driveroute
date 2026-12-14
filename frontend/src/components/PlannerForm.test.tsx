import { ThemeProvider } from '@mui/material';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { theme } from '../theme';
import { PlannerForm, type FormValues } from './PlannerForm';

const VALUES: FormValues = { start: 'Dallas, TX', finish: 'Chicago, IL', tank: '50', mpg: '10' };

function renderForm(overrides: Partial<Parameters<typeof PlannerForm>[0]> = {}) {
  const props = {
    values: VALUES,
    onChange: vi.fn(),
    onSubmit: vi.fn(),
    loading: false,
    timing: null,
    error: null,
    ...overrides,
  };
  render(
    <ThemeProvider theme={theme}>
      <PlannerForm {...props} />
    </ThemeProvider>,
  );
  return props;
}

describe('PlannerForm', () => {
  it('renders the current values and calls onSubmit on submit', () => {
    const props = renderForm();

    expect(screen.getByLabelText('Start')).toHaveValue('Dallas, TX');
    expect(screen.getByLabelText('Tank (gal)')).toHaveValue(50);
    fireEvent.click(screen.getByRole('button', { name: 'Plan trip' }));
    expect(props.onSubmit).toHaveBeenCalledTimes(1);
  });

  it('reports typed changes for the tank field', () => {
    const props = renderForm();
    fireEvent.change(screen.getByLabelText('Tank (gal)'), { target: { value: '80' } });
    expect(props.onChange).toHaveBeenCalledWith('tank', '80');
  });

  it('shows the error alert and response timing when present', () => {
    renderForm({ error: 'No driving route was found.', timing: '850 ms' });

    expect(screen.getByRole('alert')).toHaveTextContent('No driving route was found.');
    expect(screen.getByText('API response time: 850 ms')).toBeInTheDocument();
  });

  it('disables the button and shows progress while loading', () => {
    renderForm({ loading: true });

    expect(screen.getByRole('button', { name: /Planning/ })).toBeDisabled();
    expect(screen.getByText('Planning route. This can take a few seconds.')).toBeInTheDocument();
  });
});
