import { Avatar, Box, List, ListItemButton, ListItemText, Paper, Typography } from '@mui/material';

import { money } from '../format';
import type { FuelEstimate, TripPlan } from '../types';

interface Props {
  plan: TripPlan | null;
  onSelectStop: (index: number) => void;
}

/** Totals and fuel stops for a plan. Shows the no-stop estimate when the trip needs no purchase. */
export function ResultsPanel({ plan, onSelectStop }: Props) {
  if (!plan) return null;

  const estimate = plan.fuel_estimate;
  const noStop = plan.fuel_stops.length === 0;

  return (
    <Box>
      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1.25, mb: 2 }}>
        <Tile
          wide
          label={noStop ? 'Est. fuel cost' : 'Total fuel cost'}
          value={noStop ? formatEstimate(estimate) : money(plan.total_fuel_cost)}
        />
        <Tile label="Distance" value={`${plan.total_distance_miles} mi`} />
        <Tile
          label={noStop ? 'Fuel used' : 'Fuel bought'}
          value={noStop ? `${estimate.gallons_used} gal` : `${plan.total_gallons} gal`}
        />
      </Box>

      {noStop ? (
        <NoStopCard miles={plan.total_distance_miles} estimate={estimate} />
      ) : (
        <>
          <Typography
            variant="overline"
            color="text.secondary"
            sx={{ display: 'block', lineHeight: 1.5, mb: 0.5 }}
          >
            Fuel stops
          </Typography>
          <List disablePadding>
            {plan.fuel_stops.map((stop, i) => (
              <ListItemButton
                key={`${stop.name}-${stop.mile_marker}`}
                divider={i < plan.fuel_stops.length - 1}
                onClick={() => onSelectStop(i)}
                sx={{ alignItems: 'flex-start', gap: 1.5, py: 1.5, px: 1.5, mx: -1.5, borderRadius: 1 }}
              >
                <Avatar sx={{ width: 24, height: 24, fontSize: 12, fontWeight: 650, bgcolor: 'primary.main' }}>
                  {i + 1}
                </Avatar>
                <ListItemText
                  primary={stop.name}
                  secondary={
                    <>
                      {stop.city}, {stop.state} · mile {stop.mile_marker}
                      <br />
                      {stop.gallons} gal @ {money(stop.price_per_gallon)}
                    </>
                  }
                  slotProps={{ primary: { sx: { fontWeight: 600 } }, secondary: { variant: 'body2' } }}
                />
                <Typography sx={{ fontWeight: 600, whiteSpace: 'nowrap', pl: 1, pt: 0.25 }}>{money(stop.cost)}</Typography>
              </ListItemButton>
            ))}
          </List>
        </>
      )}
    </Box>
  );
}

/** The estimated cost in dollars, or "n/a" when no station is near the route to price the fuel. */
function formatEstimate(estimate: FuelEstimate): string {
  return estimate.estimated_cost === null ? 'n/a' : money(estimate.estimated_cost);
}

interface TileProps {
  label: string;
  value: string;
  wide?: boolean;
}

/** A labelled summary figure. The wide tile spans both columns and is highlighted. */
function Tile({ label, value, wide = false }: TileProps) {
  return (
    <Paper
      variant="outlined"
      sx={{
        p: 1.5,
        gridColumn: wide ? 'span 2' : undefined,
        bgcolor: wide ? '#eaf2fc' : '#f6f8fb',
        borderColor: wide ? '#cfe0f5' : 'divider',
      }}
    >
      <Typography variant="overline" color="text.secondary" sx={{ display: 'block', lineHeight: 1.4 }}>
        {label}
      </Typography>
      <Typography sx={{ fontSize: 18, fontWeight: 650, color: wide ? 'primary.dark' : 'text.primary' }}>
        {value}
      </Typography>
    </Paper>
  );
}

interface NoStopCardProps {
  miles: number;
  estimate: FuelEstimate;
}

/** Shown when the full tank covers the trip. Lists the fuel used and what it would cost. */
function NoStopCard({ miles, estimate }: NoStopCardProps) {
  const priced = estimate.estimated_cost !== null;
  const rows: [string, string][] = [
    ['Trip distance', `${miles} mi`],
    ['Fuel used', `${estimate.gallons_used} gal`],
    ['Cheapest nearby', priced ? `${money(estimate.cheapest_price_per_gallon ?? 0)}/gal` : 'No station on route'],
    ['Estimated cost', priced ? money(estimate.estimated_cost ?? 0) : 'n/a'],
  ];

  return (
    <Paper variant="outlined" sx={{ p: 2, bgcolor: '#fbfcfe' }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, fontWeight: 600, mb: 1.25 }}>
        <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: 'success.main' }} />
        No fuel stop needed
      </Box>
      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr auto', gap: '7px 12px', fontSize: 13 }}>
        {rows.map(([label, value]) => (
          <Box key={label} sx={{ display: 'contents' }}>
            <Typography color="text.secondary" variant="body2">
              {label}
            </Typography>
            <Typography variant="body2" sx={{ fontWeight: 600, textAlign: 'right', fontVariantNumeric: 'tabular-nums' }}>
              {value}
            </Typography>
          </Box>
        ))}
      </Box>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5, pt: 1.5, borderTop: 1, borderColor: 'divider' }}>
        Based on a full {estimate.tank_gallons}-gallon tank at the start.
      </Typography>
    </Paper>
  );
}
