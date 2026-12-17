"""Find the largest mutually similar group among recent examples of a single action."""

from .path_learning import SpatialPath, pair_cost


CAPACITY = 12
MODEL_LIMIT = 8
MIN_SIMILAR = 3


def largest_group(neighbors, costs):
    """Require every pair to match. Rank by group size, total error, then sample order."""
    best = ()
    best_rank = (0, 0, 0)
    waiting = [((), tuple(range(len(neighbors))), 0, 0)]
    while waiting:
        group, candidates, error, mask = waiting.pop()
        if len(group) + len(candidates) < len(best):
            continue
        rank = (-len(group), error, mask)
        if rank < best_rank:
            best, best_rank = group, rank
        for offset in range(len(candidates)-1, -1, -1):
            if len(group) + len(candidates) - offset < len(best):
                continue
            current = candidates[offset]
            rest = tuple(other for other in candidates[offset+1:] if other in neighbors[current])
            extra = sum(costs[current][other] for other in group)
            waiting.append((group+(current,), rest, error+extra, mask | (1 << current)))
    return best


# Reuse pair scores for unchanged examples. Favor recent examples on equal cost.
class Selection:
    def __init__(self, traces, grid, previous=None):
        size = len(traces)
        self.pairs = {}
        cache = previous.pairs if previous else {}
        paths = {}
        costs = [[0]*size for index in range(size)]
        neighbors = [[] for index in range(size)]
        for right in range(size):
            for left in range(right):
                key = (traces[left], traces[right])
                if key in cache:
                    cost = cache[key]
                else:
                    for index in (left, right):
                        if index not in paths:
                            paths[index] = SpatialPath.from_trajectory(traces[index])
                    cost = pair_cost(paths[left], paths[right], grid)
                self.pairs[key] = cost
                if cost is not None:
                    costs[left][right] = costs[right][left] = cost
                    neighbors[left].append(right)
        self.group = largest_group(neighbors, costs)
        ranked = sorted(self.group, key=lambda index: (
            sum(costs[index][other] for other in self.group), -index))
        self.selected = tuple(sorted(ranked[:MODEL_LIMIT]))
        self.traces = tuple(traces[index] for index in self.selected)
        self.ready = len(self.selected) >= MIN_SIMILAR
