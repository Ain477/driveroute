import { Box, Paper, Typography } from '@mui/material';
import { useEffect, useRef, useState } from 'react';

import { planRoute, RouteError } from './api';
import { PlannerForm, type FormValues } from './components/PlannerForm';
import { ResultsPanel } from './components/ResultsPanel';
import { RouteMap, type StopFocus } from './components/RouteMap';
import { formatResponseTime, truckSummary } from './format';
import type { TripPlan } from './types';

const INITIAL_FORM: FormValues = { start: 'Dallas, TX', finish: 'Chicago, IL', tank: '50', mpg: '10' };

/** The map page: a side panel with the form and results, and the map beside it. */
export default function App() {
  const [form, setForm] = useState<FormValues>(INITIAL_FORM);
  const [plan, setPlan] = useState<TripPlan | null>(null);
  const [focus, setFocus] = useState<StopFocus | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [timing, setTiming] = useState<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);

  // Cancel any request still in flight when the page goes away.
  useEffect(() => () => controllerRef.current?.abort(), []);

  const handleChange = (field: keyof FormValues, value: string) => {
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const handlePlan = async () => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;

    setLoading(true);
    setError(null);
    setTiming(null);
    try {
      const { plan: nextPlan, elapsedMs } = await planRoute(
        { start: form.start, finish: form.finish, tankGallons: form.tank, mpg: form.mpg },
        controller.signal,
      );
      setPlan(nextPlan);
      setFocus(null);
      setTiming(formatResponseTime(elapsedMs));
    } catch (err) {
      if (controller.signal.aborted) return;
      if (err instanceof RouteError) {
        // Keep the technical cause in the console; show the readable message in the panel.
        if (err.detail) console.error('Route request failed:', err.detail);
        if (err.elapsedMs !== undefined) setTiming(formatResponseTime(err.elapsedMs));
        setError(err.message);
      } else {
        setError('Something went wrong. Please try again.');
      }
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: { xs: 'column', md: 'row' }, height: '100vh', bgcolor: 'background.default' }}>
      <Paper
        component="aside"
        square
        elevation={3}
        sx={{
          width: { xs: '100%', md: 380 },
          height: { xs: '55%', md: '100%' },
          flexShrink: 0,
          overflowY: 'auto',
          zIndex: 1,
        }}
      >
        <Box sx={{ px: 2.5, pt: 2.5, pb: 2, borderBottom: 1, borderColor: 'divider' }}>
          <Typography variant="h6" component="h1" sx={{ fontWeight: 650, letterSpacing: '-0.01em' }}>
            Fuel route planner
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
            {truckSummary(form.tank, form.mpg)}
          </Typography>
        </Box>

        <Box sx={{ borderBottom: 1, borderColor: 'divider' }}>
          <PlannerForm
            values={form}
            onChange={handleChange}
            onSubmit={handlePlan}
            loading={loading}
            timing={timing}
            error={error}
          />
        </Box>

        <Box sx={{ p: 2.5 }}>
          <ResultsPanel plan={plan} onSelectStop={(index) => setFocus({ index, nonce: Date.now() })} />
        </Box>
      </Paper>

      <Box component="main" sx={{ flex: 1, position: 'relative', minHeight: 0 }}>
        <RouteMap plan={plan} focus={focus} loading={loading} />
      </Box>
    </Box>
  );
}
