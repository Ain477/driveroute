"""Tests for the fuel stop optimizer: fixed cases, brute-force comparison and physical feasibility."""

import random

import pytest

from fuel.optimizer import Candidate, UnreachableRoute, plan_fuel_stops


def _c(mile, price, name='s'):
    """Shorthand for a Candidate at a given mile and price, with no detour."""
    return Candidate(name=name, address='', city='', state='', lat=0.0, lng=0.0, price=price, mile=mile)


def test_full_tank_covers_to_cheap_station_then_buys_only_what_finish_needs():
    # range 500, mpg 10, start full. A at 100 costs 4.0, B at 400 costs 3.0, finish at 800.
    # Start covers 500 miles, so the only purchase is the 300 miles after B, at B's price.
    """A full tank reaches a cheap station, so the only purchase is for the final leg at its price."""
    plan = plan_fuel_stops([_c(100, 4.0, 'A'), _c(400, 3.0, 'B')], total_miles=800, range_miles=500, mpg=10)
    assert [s.candidate.name for s in plan.stops] == ['B']
    assert plan.stops[0].gallons == pytest.approx(30.0)  # 300 miles / 10 mpg
    assert plan.total_cost == pytest.approx(90.0)


def test_gap_longer_than_range_raises():
    """A gap longer than the range raises UnreachableRoute with the gap size."""
    with pytest.raises(UnreachableRoute) as err:
        plan_fuel_stops([_c(100, 3.0)], total_miles=800, range_miles=500, mpg=10)
    assert err.value.gap_miles == pytest.approx(700)


def test_no_stations_needed_for_short_trip():
    """A trip shorter than the range needs no stops and costs nothing."""
    plan = plan_fuel_stops([], total_miles=300, range_miles=500, mpg=10)
    assert plan.stops == []
    assert plan.total_cost == 0


def _brute_force(stations, total, rng, mpg):
    """Exact DP over integer fuel levels (miles of range), stepping station to station.

    stations: [(mile, price, detour_miles)] with integer values. Passing a station
    costs nothing; stopping costs the detour fuel plus the purchase.
    Returns the minimum cost, or inf if unreachable.
    """
    nodes = [(0, 0.0, 0), *sorted(stations), (total, 0.0, 0)]
    last = len(nodes) - 1
    best = [{} for _ in nodes]
    best[0][rng] = 0.0
    for i in range(last):
        gap = nodes[i + 1][0] - nodes[i][0]
        for fuel, cost in best[i].items():
            if fuel >= gap:
                nxt = best[i + 1]
                if cost < nxt.get(fuel - gap, float('inf')):
                    nxt[fuel - gap] = cost
            if 0 < i < last:
                _, price, det = nodes[i]
                for buy in range(1, rng - fuel + 1):
                    f = fuel + buy - det
                    if f < gap:
                        continue
                    c = cost + buy / mpg * price
                    nxt = best[i + 1]
                    if c < nxt.get(f - gap, float('inf')):
                        nxt[f - gap] = c
    return min(best[last].values(), default=float('inf'))


def test_brute_force_helper_matches_known_answer():
    """The brute-force reference returns known answers for two small cases."""
    assert _brute_force([(100, 4.0, 0), (400, 3.0, 0)], 800, 500, 10) == pytest.approx(90.0)
    assert _brute_force([(100, 4.0, 0)], 800, 500, 10) == float('inf')


def test_detour_costs_fuel_at_the_stop():
    # Without detour: cheap station at 400 costs 300 miles of fuel at $3 = $90.
    # With a 20-mile round-trip detour there, that is 320 miles of fuel at $3 = $96.
    """A detour adds its round-trip miles of fuel to the cost of the stop."""
    base = plan_fuel_stops([_c(400, 3.0, 'B')], total_miles=800, range_miles=500, mpg=10)
    detour = plan_fuel_stops(
        [Candidate('B', '', '', '', 0, 0, 3.0, 400, detour_miles=20)], total_miles=800, range_miles=500, mpg=10
    )
    assert base.total_cost == pytest.approx(90.0)
    assert detour.total_cost == pytest.approx(96.0)


@pytest.mark.parametrize('seed', range(200))
def test_greedy_matches_brute_force_on_random_instances(seed):
    """On 200 random instances the optimizer matches the exact brute-force cost."""
    rng = random.Random(seed)
    rng_range = rng.randint(40, 120)
    total = rng.randint(50, 400)
    n = rng.randint(0, 6)
    positions = sorted(rng.sample(range(1, total), n)) if n else []
    stations = [(p, round(rng.uniform(2.5, 4.5), 2), rng.randint(0, 8)) for p in positions]
    mpg = 10
    cands = [
        Candidate(f's{i}', '', '', '', 0.0, 0.0, price, float(p), float(det))
        for i, (p, price, det) in enumerate(stations)
    ]
    try:
        plan = plan_fuel_stops(cands, total_miles=float(total), range_miles=float(rng_range), mpg=mpg)
    except UnreachableRoute:
        plan = None
    expected = _brute_force(stations, total, rng_range, mpg)
    if plan is None:
        assert expected == float('inf')
    else:
        assert expected != float('inf')
        assert plan.total_cost == pytest.approx(expected, abs=1e-6)


@pytest.mark.parametrize('seed', range(100))
def test_plan_is_physically_feasible(seed):
    """Replay the plan: fuel never negative, never above the tank, and the finish is reached."""
    rng = random.Random(10_000 + seed)
    rng_range = rng.randint(40, 120)
    total = rng.randint(50, 400)
    n = rng.randint(0, 8)
    positions = sorted(rng.sample(range(1, total), n)) if n else []
    cands = [
        Candidate(f's{i}', '', '', '', 0.0, 0.0, round(rng.uniform(2.5, 4.5), 2), float(p), float(rng.randint(0, 8)))
        for i, p in enumerate(positions)
    ]
    try:
        plan = plan_fuel_stops(cands, float(total), float(rng_range), 10)
    except UnreachableRoute:
        return
    fuel = float(rng_range)
    pos = 0.0
    by_mile = sorted(plan.stops, key=lambda s: s.candidate.mile)
    for stop in [*by_mile, None]:
        target = total if stop is None else stop.candidate.mile
        fuel -= target - pos
        assert fuel >= -1e-6, 'ran out of fuel before reaching a stop'
        pos = target
        if stop is None:
            break
        fuel += stop.gallons * 10  # purchase at the station
        assert fuel <= rng_range + 1e-6, 'tank overfilled'
        fuel -= stop.candidate.detour_miles  # out-and-back detour burns range
        assert fuel >= -1e-6, 'ran out of fuel on the detour'
    assert plan.total_gallons == pytest.approx(sum(s.gallons for s in plan.stops))
