import { Alert, Box, Button, CircularProgress, TextField, Typography } from '@mui/material';
import type { FormEvent } from 'react';

import { PlaceField } from './PlaceField';

/** The values the form edits. Numbers stay as strings until they are sent. */
export interface FormValues {
  start: string;
  finish: string;
  tank: string;
  mpg: string;
}

interface Props {
  values: FormValues;
  onChange: (field: keyof FormValues, value: string) => void;
  onSubmit: () => void;
  loading: boolean;
  timing: string | null;
  error: string | null;
}

/** Start and finish places, the truck's tank and MPG, and the Plan trip button with its status. */
export function PlannerForm({ values, onChange, onSubmit, loading, timing, error }: Props) {
  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSubmit();
  };

  return (
    <Box component="form" onSubmit={handleSubmit} sx={{ p: 2.5, display: 'grid', gap: 1.5 }}>
      <PlaceField label="Start" value={values.start} onChange={(v) => onChange('start', v)} />
      <PlaceField label="Finish" value={values.finish} onChange={(v) => onChange('finish', v)} />

      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1.25 }}>
        <TextField
          size="small"
          label="Tank (gal)"
          type="number"
          value={values.tank}
          onChange={(e) => onChange('tank', e.target.value)}
          slotProps={{ htmlInput: { min: 1, max: 500, step: 'any', inputMode: 'decimal' } }}
        />
        <TextField
          size="small"
          label="Fuel economy (MPG)"
          type="number"
          value={values.mpg}
          onChange={(e) => onChange('mpg', e.target.value)}
          slotProps={{ htmlInput: { min: 1, max: 100, step: 'any', inputMode: 'decimal' } }}
        />
      </Box>

      <Button
        type="submit"
        variant="contained"
        fullWidth
        disabled={loading}
        startIcon={loading ? <CircularProgress size={14} color="inherit" /> : undefined}
      >
        {loading ? 'Planning…' : 'Plan trip'}
      </Button>

      {timing && (
        <Typography variant="caption" color="text.secondary" sx={{ fontVariantNumeric: 'tabular-nums' }}>
          API response time: {timing}
        </Typography>
      )}
      {loading && (
        <Typography variant="caption" color="text.secondary">
          Planning route. This can take a few seconds.
        </Typography>
      )}
      {error && <Alert severity="error">{error}</Alert>}
    </Box>
  );
}
