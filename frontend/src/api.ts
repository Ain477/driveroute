/** Calls to the Django API. Requests are relative, so the app works behind the Worker and under the Vite dev proxy. */
import type { ApiErrorBody, Place, TripPlan } from './types';

/** A failed plan request. `message` is shown to the user; `detail` is logged for debugging. */
export class RouteError extends Error {
  readonly detail: string | undefined;
  readonly elapsedMs: number | undefined;

  constructor(message: string, detail?: string, elapsedMs?: number) {
    super(message);
    this.name = 'RouteError';
    this.detail = detail;
    this.elapsedMs = elapsedMs;
  }
}

/** The fields of a plan request. Values are kept as typed so the API does the validation. */
export interface PlanRequest {
  start: string;
  finish: string;
  tankGallons: string;
  mpg: string;
}

/**
 * Search for place names. Resolves to the suggestion labels, or an empty list if the search fails.
 * @param query - the text the user typed.
 * @param signal - aborts the request when a newer keystroke supersedes it.
 */
export async function fetchPlaces(query: string, signal: AbortSignal): Promise<string[]> {
  const resp = await fetch(`/api/places/?${new URLSearchParams({ q: query })}`, { signal });
  if (!resp.ok) return [];
  const body = (await resp.json()) as { results: Place[] };
  return body.results.map((place) => place.label);
}

/**
 * Plan a trip. Resolves to the plan and the time the API took, measured from sending the request
 * until the body was read.
 * @throws {RouteError} with a readable message when the server is unreachable or returns an error.
 */
export async function planRoute(
  request: PlanRequest,
  signal: AbortSignal,
): Promise<{ plan: TripPlan; elapsedMs: number }> {
  const params = new URLSearchParams({
    start: request.start,
    finish: request.finish,
    tank_gallons: request.tankGallons,
    mpg: request.mpg,
  });
  const started = performance.now();
  let resp: Response;
  let body: unknown;
  try {
    resp = await fetch(`/api/route/?${params}`, { signal });
    body = await resp.json();
  } catch (err) {
    if (signal.aborted) throw err;
    throw new RouteError('Could not reach the server. Check that it is running.');
  }
  const elapsedMs = performance.now() - started;
  if (!resp.ok) {
    const error = body as ApiErrorBody;
    throw new RouteError(error.message || error.error || `Request failed: ${resp.status}`, error.detail, elapsedMs);
  }
  return { plan: body as TripPlan, elapsedMs };
}
