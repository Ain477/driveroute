import { Box, Typography } from '@mui/material';

import { money } from '../format';
import type { FuelStop, Station } from '../types';

interface Props {
  station: Station;
  /** The matching planned stop, or null when the station is not part of the plan. */
  stop: FuelStop | null;
  /** The 1-based stop number shown in the title, or null for unplanned stations. */
  number: number | null;
}

/**
 * Popup content for one station: its price, the fill-up if planned, and whether cheaper fuel is ahead.
 * Text uses `component="div"`: Leaflet's popup CSS adds large margins to `<p>` elements.
 */
export function StationCard({ station, stop, number }: Props) {
  const fillUp = stop ? `${stop.gallons} gal = ${money(stop.cost)}` : 'Not a planned stop';
  const ahead = station.cheaper_ahead;

  return (
    <Box sx={{ minWidth: 230, fontSize: 13, lineHeight: 1.45 }}>
      <Typography component="div" sx={{ fontWeight: 650, fontSize: 14 }}>
        {stop && number !== null ? `${number}. ` : ''}
        {station.name}
      </Typography>
      <Typography component="div" variant="body2" color="text.secondary" sx={{ mb: 1 }}>
        {station.address}
        <br />
        {station.city}, {station.state}
      </Typography>

      <Box sx={{ display: 'grid', gridTemplateColumns: 'auto 1fr', columnGap: 1.5, rowGap: 0.5 }}>
        <Typography component="div" color="text.secondary">Price</Typography>
        <Typography component="div">{money(station.price_per_gallon)}/gal</Typography>
        <Typography component="div" color="text.secondary">Fill-up</Typography>
        <Typography component="div">{fillUp}</Typography>
        <Typography component="div" color="text.secondary">Route mile</Typography>
        <Typography component="div">{station.mile_marker}</Typography>
        <Typography component="div" color="text.secondary">Detour</Typography>
        <Typography component="div">{station.detour_miles} mi round trip</Typography>
      </Box>

      <Box
        sx={{
          mt: 1,
          px: 1,
          py: 0.875,
          borderRadius: 1,
          fontWeight: 600,
          fontSize: 12,
          bgcolor: ahead ? '#fff4e0' : '#e8f5e9',
          color: ahead ? '#b26a00' : '#2e7d32',
        }}
      >
        {ahead
          ? `Cheaper fuel ${ahead.miles_ahead} mi ahead: ${ahead.name}, ${money(ahead.price_per_gallon)}/gal`
          : 'No cheaper fuel ahead on this route'}
      </Box>
    </Box>
  );
}
