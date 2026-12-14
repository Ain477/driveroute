/** Display helpers. Pure functions, so they are unit-tested in `format.test.ts`. */

/** Minimum characters before place search runs. Shorter input is usually a typo or a partial word. */
const MIN_SEARCH_LENGTH = 3;

/** Format a number as US dollars with two decimals. */
export function money(value: number): string {
  return `$${value.toFixed(2)}`;
}

/** Format an elapsed time in milliseconds as ms below one second, otherwise seconds. */
export function formatResponseTime(ms: number): string {
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(2)} s`;
}

/** The panel subtitle: the truck's tank and MPG, so it matches the plan being requested. */
export function truckSummary(tankGallons: string, mpg: string): string {
  return `Cheapest fuel stops for a ${tankGallons}-gallon truck, ${mpg} MPG. Assumes the truck starts with a full tank.`;
}

/**
 * Whether a place query is worth sending to search. Coordinates (starting with a digit or minus sign)
 * and short text are skipped.
 */
export function isSearchable(query: string): boolean {
  const trimmed = query.trim();
  return trimmed.length >= MIN_SEARCH_LENGTH && !/^-?\d/.test(trimmed);
}
