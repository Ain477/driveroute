import { afterEach, describe, expect, it, vi } from 'vitest';

import { fetchPlaces, planRoute, RouteError } from './api';
import { makePlan } from './test/fixtures';

const REQUEST = { start: 'Dallas, TX', finish: 'Chicago, IL', tankGallons: '50', mpg: '10' };

function stubFetch(impl: (url: string, init?: RequestInit) => Promise<Response>) {
  const fn = vi.fn(impl);
  vi.stubGlobal('fetch', fn);
  return fn;
}

function jsonResponse(body: unknown, ok = true, status = 200): Response {
  return {
    ok,
    status,
    json: () => Promise.resolve(body),
  } as Response;
}

afterEach(() => vi.unstubAllGlobals());

describe('planRoute', () => {
  it('returns the plan and builds the query from the request fields', async () => {
    const plan = makePlan();
    const fetchFn = stubFetch(async () => jsonResponse(plan));

    const result = await planRoute(REQUEST, new AbortController().signal);

    expect(result.plan).toEqual(plan);
    expect(result.elapsedMs).toBeGreaterThanOrEqual(0);
    const url = String(fetchFn.mock.calls[0]?.[0]);
    expect(url).toContain('/api/route/?');
    expect(url).toContain('start=Dallas%2C+TX');
    expect(url).toContain('tank_gallons=50');
    expect(url).toContain('mpg=10');
  });

  it('maps an error body to a RouteError with readable message and detail', async () => {
    stubFetch(async () =>
      jsonResponse({ error: 'routing service unavailable', message: 'Try again later', detail: 'HTTP 403' }, false, 502),
    );

    await expect(planRoute(REQUEST, new AbortController().signal)).rejects.toMatchObject({
      name: 'RouteError',
      message: 'Try again later',
      detail: 'HTTP 403',
    });
  });

  it('falls back to the error code and status when no message is present', async () => {
    stubFetch(async () => jsonResponse({ error: 'boom' }, false, 500));

    await expect(planRoute(REQUEST, new AbortController().signal)).rejects.toMatchObject({ message: 'boom' });
  });

  it('reports a network failure as a reachable-server RouteError', async () => {
    stubFetch(async () => {
      throw new TypeError('fetch failed');
    });

    const err = await planRoute(REQUEST, new AbortController().signal).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(RouteError);
    expect((err as RouteError).message).toContain('Could not reach the server');
  });

  it('rethrows the abort error unchanged when the signal is aborted', async () => {
    const controller = new AbortController();
    const abortError = new DOMException('aborted', 'AbortError');
    controller.abort(abortError);
    stubFetch(async (_url, init) => {
      if (init?.signal?.aborted) throw abortError;
      throw new Error('unreachable');
    });

    await expect(planRoute(REQUEST, controller.signal)).rejects.toBe(abortError);
  });
});

describe('fetchPlaces', () => {
  it('returns suggestion labels from a successful response', async () => {
    stubFetch(async () =>
      jsonResponse({
        results: [
          { label: 'Dallas, Texas', lat: 32.78, lng: -96.8 },
          { label: 'Dallas, Georgia', lat: 33.92, lng: -84.84 },
        ],
      }),
    );

    await expect(fetchPlaces('Dal', new AbortController().signal)).resolves.toEqual(['Dallas, Texas', 'Dallas, Georgia']);
  });

  it('returns an empty list when the search request fails', async () => {
    stubFetch(async () => jsonResponse({}, false, 502));

    await expect(fetchPlaces('Dal', new AbortController().signal)).resolves.toEqual([]);
  });
});
