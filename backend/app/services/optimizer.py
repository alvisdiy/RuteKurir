from dataclasses import dataclass

from ortools.constraint_solver import pywrapcp, routing_enums_pb2


@dataclass(frozen=True)
class OptimizedRoutePlan:
    ordered_stop_indices: list[int]
    leg_durations_seconds: list[int]
    total_duration_seconds: int
    returns_to_depot: bool


def solve_tsp_with_ortools(
    durations_seconds: list[list[int]],
    return_to_depot: bool,
) -> OptimizedRoutePlan:
    """Solve single-vehicle route ordering using Google OR-Tools.

    Matrix index `0` is the depot. Indices `1..N` are pending delivery stops.
    When `return_to_depot` is False, a dummy zero-cost end node is used so the
    vehicle starts at depot (0) and finishes at the last stop without paying
    the return leg to the depot.
    """
    n = len(durations_seconds)
    if n <= 1:
        return OptimizedRoutePlan(
            ordered_stop_indices=[],
            leg_durations_seconds=[],
            total_duration_seconds=0,
            returns_to_depot=False,
        )

    if return_to_depot:
        matrix = durations_seconds
        starts = [0]
        ends = [0]
    else:
        # Append a virtual end node (index n) with 0 cost from every node
        matrix = [row + [0] for row in durations_seconds] + [[0] * (n + 1)]
        starts = [0]
        ends = [n]

    manager = pywrapcp.RoutingIndexManager(len(matrix), 1, starts, ends)
    routing = pywrapcp.RoutingModel(manager)

    def duration_callback(from_index: int, to_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return matrix[from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(duration_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_params.time_limit.seconds = 5

    solution = routing.SolveWithParameters(search_params)
    if solution is None:
        raise RuntimeError("OR-Tools could not find a route solution")

    ordered_stop_indices: list[int] = []
    leg_durations_seconds: list[int] = []
    total_duration = 0

    index = routing.Start(0)
    while not routing.IsEnd(index):
        next_index = solution.Value(routing.NextVar(index))
        from_node = manager.IndexToNode(index)
        to_node = manager.IndexToNode(next_index)
        leg_cost = matrix[from_node][to_node]

        if 1 <= to_node < n:
            ordered_stop_indices.append(to_node)
            leg_durations_seconds.append(leg_cost)
            total_duration += leg_cost
        elif return_to_depot and to_node == 0 and from_node != 0:
            leg_durations_seconds.append(leg_cost)
            total_duration += leg_cost

        index = next_index

    return OptimizedRoutePlan(
        ordered_stop_indices=ordered_stop_indices,
        leg_durations_seconds=leg_durations_seconds,
        total_duration_seconds=total_duration,
        returns_to_depot=return_to_depot,
    )
