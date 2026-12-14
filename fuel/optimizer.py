"""Cost-optimal fuel stop selection for one trip (exact dynamic program).

Model
- The truck starts with a full tank of `range_miles` (tank gallons x mpg).
- Stations sit off the route. Stopping at one costs a round-trip detour of
  `detour_miles`, burned from the tank, and fuel is bought at that station's price.
- Driving past a station without stopping costs nothing.
- Cost = gallons bought x price at each stop. Fuel left at the finish is free.

Method
- Positions and detours are measured on a 0.1-mile grid (integer units).
- Sweep stations in route order. For each, keep the cheapest cost for every
  possible fuel level when leaving it. Passing keeps the level; stopping
  buys up to the tank limit with a running minimum (vectorised with numpy).
- Backtrack from the finish to recover the stops.
"""

from dataclasses import dataclass, field

import numpy as np

UNITS_PER_MILE = 10
INF = np.inf


@dataclass(frozen=True)
class Candidate:
    """A fuel station that could be used as a stop on this trip.

    Attributes:
        name: Truckstop name, for display.
        address: Street address, for display.
        city: City name, for display.
        state: Two-letter US state code.
        lat: Station latitude in decimal degrees.
        lng: Station longitude in decimal degrees.
        price: Retail diesel price in dollars per gallon.
        mile: Route mile marker of the point nearest the station (where the
            truck would turn off), measured from the trip start.
        detour_miles: Extra miles burned by driving to the station and back
            to the route. The optimizer subtracts this from the tank when
            the truck stops here. Defaults to 0.
    """

    name: str
    address: str
    city: str
    state: str
    lat: float
    lng: float
    price: float
    mile: float
    detour_miles: float = 0.0


@dataclass(frozen=True)
class Stop:
    """One purchase in a fuel plan.

    Attributes:
        candidate: The station where the fuel is bought.
        gallons: Gallons bought at this stop.
        cost: Money spent at this stop (``gallons * candidate.price``).
    """

    candidate: Candidate
    gallons: float
    cost: float


@dataclass
class Plan:
    """Result of fuel planning: the stops to make and their totals.

    Attributes:
        stops: ``Stop`` objects in route order (start to finish). Empty if no
            stop is needed.
        total_gallons: Sum of gallons bought across all stops.
        total_cost: Sum of money spent across all stops, in dollars.
    """

    stops: list = field(default_factory=list)
    total_gallons: float = 0.0
    total_cost: float = 0.0


class UnreachableRoute(Exception):
    """Raised when no combination of stations keeps the truck fuelled along the route.

    This happens when two consecutive usable points (the start, a station, or
    the finish) are further apart than a full tank can cover, so the trip
    cannot be completed with the available stations.

    Attributes:
        gap_start_mile: Route mile where the uncovered stretch begins.
        gap_miles: Length of the uncovered stretch, in miles.
    """

    def __init__(self, gap_start_mile, gap_miles):
        """Build the exception with a readable message and the gap details.

        Args:
            gap_start_mile: Route mile where the uncovered stretch begins.
            gap_miles: Length of the uncovered stretch, in miles.
        """
        super().__init__(f'no fuel stop within range: {gap_miles:.1f} miles uncovered from mile {gap_start_mile:.1f}')
        self.gap_start_mile = gap_start_mile
        self.gap_miles = gap_miles


def plan_fuel_stops(candidates, total_miles, range_miles, mpg):
    """Pick the fuel stops that minimise total fuel cost for one trip.

    Works on an integer grid of 0.1-mile units. Stations are swept in route
    order, and for each one the cheapest cost is kept for every fuel level
    the truck could arrive with. The best path is then traced back from the
    finish to recover the stops. Fuel left at the finish is free, so the
    search does not pay for surplus.

    Args:
        candidates: Iterable of ``Candidate`` stations near the route. Order
            does not matter; they are sorted by ``mile`` internally.
        total_miles: Total route length in miles.
        range_miles: Distance a full tank covers (tank gallons x mpg). This
            is also the starting fuel level.
        mpg: Truck fuel economy in miles per gallon, used to convert miles
            into gallons.

    Returns:
        Plan: Stops in route order, plus total gallons and total cost. An
        empty plan means the trip can be finished without buying fuel.

    Raises:
        UnreachableRoute: If some stretch of the route is further than a full
            tank can cover between usable points, so no plan exists.
    """
    # Setup: sort stations by route position and convert everything to integer
    # 0.1-mile units so the grid arithmetic is exact.
    # Setup: sort stations by route position and convert everything to integer
    # 0.1-mile units so the grid arithmetic is exact.
    stations = sorted(candidates, key=lambda station: station.mile)
    station_count = len(stations)  # candidate stations are nodes 1..station_count
    tank_units = round(range_miles * UNITS_PER_MILE)  # tank capacity in grid units (max fuel level)
    # Node positions along the route: node 0 = start, nodes 1..station_count = stations,
    # node station_count + 1 = finish.
    node_positions = (
        [0]
        + [round(station.mile * UNITS_PER_MILE) for station in stations]
        + [round(total_miles * UNITS_PER_MILE)]
    )
    # Price per gallon at each node. Start and finish have no fuel for sale.
    node_prices = [0.0] + [station.price for station in stations] + [0.0]
    # Round-trip detour (in grid units) burned when stopping at each node.
    node_detours = [0] + [round(station.detour_miles * UNITS_PER_MILE) for station in stations] + [0]

    # Sweep: cost_leaving[level] = cheapest cost to be leaving the previous node
    # with `level` units of fuel in the tank.
    # Start with a full tank at the start node: cost_leaving[tank_units] = 0
    # means "tank_units of fuel, cost 0"; every other fuel level is unreachable (INF).
    cost_leaving = np.full(tank_units + 1, INF)
    cost_leaving[tank_units] = 0.0
    stop_history = []  # per station node: (stop_is_cheaper mask, best arrival level for each departure level)
    for node_index in range(1, station_count + 2):
        # Drive from node node_index-1 to node node_index. Fuel drops by `leg_units`, so the
        # arrival level is cost_leaving shifted down by `leg_units`. Levels that would go
        # below zero are dropped (left as INF).
        leg_units = node_positions[node_index] - node_positions[node_index - 1]
        cost_arriving = np.full(tank_units + 1, INF)
        if leg_units <= tank_units:
            cost_arriving[: tank_units + 1 - leg_units] = cost_leaving[leg_units:]
        # If no fuel level survives the drive, the stretch is longer than a
        # full tank can cover and no plan exists.
        if not np.isfinite(cost_arriving).any():
            raise UnreachableRoute(
                node_positions[node_index - 1] / UNITS_PER_MILE, leg_units / UNITS_PER_MILE
            )
        # This node is the finish: nothing more to decide, so stop the sweep.
        if node_index == station_count + 1:
            cost_leaving = cost_arriving
            break
        # Cost per unit of fuel range bought here (price per gallon spread over
        # the miles one gallon covers).
        cost_per_unit = node_prices[node_index] / (UNITS_PER_MILE * mpg)
        detour_units = node_detours[node_index]  # detour cost in grid units
        fuel_levels = np.arange(tank_units + 1)  # every possible fuel level 0..tank_units
        # For each departure level, the cheapest cost of stopping here, and
        # which arrival level achieves it (for backtracking).
        cost_if_stopped = np.full(tank_units + 1, INF)
        best_arrival_level = np.zeros(tank_units + 1, dtype=np.int64)
        if detour_units <= tank_units:
            # Stopping here: the truck arrives with level `arrival_fuel`, buys fuel up to
            # level `fuel_after_buying`, then burns the detour `detour_units` on the way out.
            # So leaving with level s means buying up to fuel_after_buying = s + detour_units,
            # and the purchase is fuel_after_buying - arrival_fuel units, costing
            # cost_per_unit * (fuel_after_buying - arrival_fuel) + cost_arriving[arrival_fuel].
            # adjusted_cost[a] = cost_arriving[a] - cost_per_unit*a, so the cheapest arrival for a
            # given fuel_after_buying is running_min_cost[fuel_after_buying] = min over a <= that level
            # of adjusted_cost[a] (running minimum). running_min_level remembers which arrival
            # level a gave that minimum, so the backtrack can recover it.
            adjusted_cost = cost_arriving - (cost_per_unit * fuel_levels)
            running_min_cost = np.minimum.accumulate(adjusted_cost)
            running_min_level = np.maximum.accumulate(
                np.where(adjusted_cost == running_min_cost, fuel_levels, 0)
            )
            # fuel_after_buying ranges over detour_units..tank_units (levels that still leave
            # detour_units for the detour). Entry s of cost_if_stopped is the cheapest cost of
            # departing the station with level s = fuel_after_buying - detour_units.
            fuel_after_buying = np.arange(detour_units, tank_units + 1)
            cost_if_stopped[: tank_units + 1 - detour_units] = (
                cost_per_unit * fuel_after_buying + running_min_cost[fuel_after_buying]
            )
            best_arrival_level[: tank_units + 1 - detour_units] = running_min_level[fuel_after_buying]
        # Keep the stop only where it is strictly cheaper than just passing
        # through; otherwise carry the arrival level forward unchanged.
        stop_is_cheaper = cost_if_stopped < cost_arriving
        cost_leaving = np.where(stop_is_cheaper, cost_if_stopped, cost_arriving)
        stop_history.append((stop_is_cheaper, best_arrival_level))  # saved for backtracking
    # After the loop, cost_leaving holds the cost of arriving at the finish with each fuel
    # level. Surplus fuel is free, so any level is acceptable; argmin picks the cheapest one.
    finish_fuel = int(np.argmin(cost_leaving))
    if not np.isfinite(cost_leaving[finish_fuel]):
        raise UnreachableRoute(0.0, total_miles)

    # Backtrack from the finish to the start, rebuilding the chosen stops.
    stops = []
    # Fuel leaving the last station: fuel at the finish plus the distance from the last
    # station to the finish (added back, since the forward sweep subtracted it).
    departure_fuel = finish_fuel + (node_positions[station_count + 1] - node_positions[station_count])
    for node_index in range(station_count, 0, -1):
        stop_is_cheaper, best_arrival_level = stop_history[node_index - 1]
        if stop_is_cheaper[departure_fuel]:
            # The optimal plan stopped at this station. Recover the arrival fuel
            # level and the gallons bought: units bought = leave level + detour - arrive level.
            arrival_fuel = int(best_arrival_level[departure_fuel])
            units_bought = departure_fuel + node_detours[node_index] - arrival_fuel
            if units_bought > 0:
                gallons = units_bought / UNITS_PER_MILE / mpg
                stops.append(
                    Stop(
                        candidate=stations[node_index - 1],
                        gallons=gallons,
                        cost=gallons * node_prices[node_index],
                    )
                )
        else:
            # The optimal plan drove past this station without buying: the fuel
            # level is unchanged on arrival.
            arrival_fuel = departure_fuel
        # Step back to fuel leaving the previous node by adding the drive distance.
        departure_fuel = arrival_fuel + (node_positions[node_index] - node_positions[node_index - 1])
    # Backtracking walked from the finish, so put the stops back in route order.
    stops.reverse()
    # Totals: sum the gallons and cost of each stop.
    plan = Plan(stops=stops)
    plan.total_gallons = sum(stop.gallons for stop in stops)
    plan.total_cost = sum(stop.cost for stop in stops)
    return plan
