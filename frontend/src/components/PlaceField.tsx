import { Autocomplete, CircularProgress, TextField } from '@mui/material';
import { useEffect, useState } from 'react';

import { fetchPlaces } from '../api';
import { isSearchable } from '../format';
import { PRESET_PLACES } from '../presets';

/** Wait this long after the last keystroke. Nominatim allows about one request per second. */
const DEBOUNCE_MS = 400;

interface Props {
  label: string;
  value: string;
  onChange: (value: string) => void;
}

/**
 * Text field with place-name suggestions. Free text is always accepted, so
 * a lat,lng pair or an unlisted place still works. Before the user types a
 * searchable query, the dropdown offers common cities; while a search is in
 * flight, a spinner shows in the field and the list says "Searching…".
 */
export function PlaceField({ label, value, onChange }: Props) {
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [searching, setSearching] = useState(false);

  useEffect(() => {
    const query = value.trim();
    if (!isSearchable(query)) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setSearching(true);
      fetchPlaces(query, controller.signal)
        .then((results) => {
          setSuggestions(results);
          setSearching(false);
        })
        .catch(() => {
          // A superseded request is aborted; the newer request clears the spinner when it finishes.
          if (controller.signal.aborted) return;
          setSuggestions([]);
          setSearching(false);
        });
    }, DEBOUNCE_MS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [value]);

  const query = value.trim().toLowerCase();
  const searchable = isSearchable(value);
  // Server suggestions for searchable text; preset cities (filtered by what is typed) otherwise.
  const options = searchable
    ? suggestions
    : PRESET_PLACES.filter((place) => place.toLowerCase().includes(query));
  const showSpinner = searching && searchable;

  return (
    <Autocomplete
      freeSolo
      options={options}
      // The server already ranks and filters matches, and presets are filtered above, so no second filter.
      filterOptions={(items) => items}
      loading={showSpinner}
      loadingText="Searching…"
      inputValue={value}
      onInputChange={(_, next, reason) => {
        if (reason !== 'reset') onChange(next);
      }}
      onChange={(_, picked) => {
        if (typeof picked === 'string') onChange(picked);
      }}
      renderInput={(params) => (
        <TextField
          {...params}
          label={label}
          slotProps={{
            ...params.slotProps,
            input: {
              ...params.slotProps.input,
              endAdornment: (
                <>
                  {showSpinner && <CircularProgress aria-label="Searching places" size={16} sx={{ mr: 0.5 }} />}
                  {params.slotProps.input.endAdornment}
                </>
              ),
            },
          }}
        />
      )}
    />
  );
}
