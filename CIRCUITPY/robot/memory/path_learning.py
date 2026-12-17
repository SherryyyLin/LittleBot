"""Resample by distance, align with constrained DTW, and fuse paths without using time."""

from math import ceil, sqrt


_POINT_SPACING = 0.75
_MAX_POINTS = 96
_FUSION_PASSES = 3
_INFINITY = float("inf")


def _distance_squared(left, right):
    dx = left[0] - right[0]
    dy = left[1] - right[1]
    return dx * dx + dy * dy


def _point_count(length):
    return max(2, min(_MAX_POINTS, ceil(length / _POINT_SPACING) + 1))


def _interpolate(start, end, fraction):
    return (
        start[0] + fraction * (end[0] - start[0]),
        start[1] + fraction * (end[1] - start[1]),
    )


def _resample_progress(points, count):
    if len(points) == count:
        return points
    last = len(points) - 1
    positions = [points[0]]
    for index in range(1, count - 1):
        before, extra = divmod(index * last, count - 1)
        positions.append(_interpolate(points[before], points[before + 1], extra / (count - 1)))
    positions.append(points[-1])
    return tuple(positions)


class SpatialPath:
    def __init__(self, positions):
        points = []
        distances = []
        length = 0.0
        for position in positions:
            if points:
                if position == points[-1]:
                    continue
                length += sqrt(_distance_squared(position, points[-1]))
            points.append(position)
            distances.append(length)
        self.points = tuple(points)
        self._distances = distances
        self.length = length

    @classmethod
    def from_trajectory(cls, trace):
        return cls((horizontal, vertical) for _, horizontal, vertical in trace.frames())

    def resample(self, count):
        if not self.length:
            return (self.points[0],) * count
        samples = [self.points[0]]
        right = 1
        for index in range(1, count - 1):
            target = self.length * index / (count - 1)
            while self._distances[right] < target:
                right += 1
            left = right - 1
            fraction = (target - self._distances[left]) / (self._distances[right] - self._distances[left])
            samples.append(_interpolate(self.points[left], self.points[right], fraction))
        samples.append(self.points[-1])
        return tuple(samples)


def _alignment(reference, sample):
    """Yield matched index pairs backwards; both paths share an adaptive resolution."""
    count = len(reference)
    radius = (count + 6) // 8
    width = 2 * radius + 1
    steps = bytearray(count * width)
    previous = [_INFINITY] * (count + 1)
    current = previous[:]
    previous[0] = 0.0
    for row, point in enumerate(reference, 1):
        first = max(1, row - radius)
        last = min(count, row + radius)
        current[first - 1] = _INFINITY
        if last < count:
            current[last + 1] = _INFINITY
        offset = (row - 1) * width - row + radius
        for column in range(first, last + 1):
            cost = previous[column - 1]
            step = 0
            if previous[column] < cost:
                cost = previous[column]
                step = 1
            if current[column - 1] < cost:
                cost = current[column - 1]
                step = 2
            current[column] = cost + _distance_squared(point, sample[column - 1])
            steps[offset + column] = step
        previous, current = current, previous

    row = column = count
    while row and column:
        yield row - 1, column - 1
        step = steps[(row - 1) * width + column - row + radius]
        if step != 2:
            row -= 1
        if step != 1:
            column -= 1


def _refine(reference, samples, robust_radius):
    count = len(reference)
    horizontal = [0.0] * count
    vertical = [0.0] * count
    weight_totals = [0.0] * count
    for sample in samples:
        sums_x = [0.0] * count
        sums_y = [0.0] * count
        matches = [0] * count
        for ref_index, sample_index in _alignment(reference, sample):
            sample_x, sample_y = sample[sample_index]
            sums_x[ref_index] += sample_x
            sums_y[ref_index] += sample_y
            matches[ref_index] += 1
        for index, point in enumerate(reference):
            if index == 0 or index == count - 1:
                position = sample[index]
            else:
                position = (sums_x[index] / matches[index], sums_y[index] / matches[index])
            delta = sqrt(_distance_squared(point, position))
            weight = robust_radius / delta if delta > robust_radius else 1.0
            horizontal[index] += position[0] * weight
            vertical[index] += position[1] * weight
            weight_totals[index] += weight
    return tuple(
        (horizontal[index] / weight, vertical[index] / weight)
        for index, weight in enumerate(weight_totals)
    )


class LearnedPath:
    def __init__(self, examples, grid):
        paths = sorted(
            (SpatialPath.from_trajectory(trace) for trace in examples),
            key=lambda path: (path.length, path.points),
        )
        middle = len(paths) // 2
        self.typical_length = (paths[(len(paths) - 1) // 2].length + paths[middle].length) / 2
        self._grid_unit = (grid - 1) / 7
        count = _point_count(paths[-1].length)
        samples = tuple(path.resample(count) for path in paths)
        consensus = samples[middle]
        if len(samples) > 1:
            for _ in range(_FUSION_PASSES):
                consensus = _refine(consensus, samples, self._grid_unit)
        self._template = consensus
        self.points = tuple(
            point for index, point in enumerate(consensus)
            if not index or point != consensus[index - 1]
        )

    def compare(self, candidate, tolerance):
        """Compare a new path against the existing model, without changing either."""
        count = max(len(self._template), _point_count(candidate.length))
        reference = _resample_progress(self._template, count)
        sample = candidate.resample(count)
        return _compare(reference, sample, abs(candidate.length-self.typical_length),
                        self.typical_length, self._grid_unit, tolerance)


def _compare(reference, sample, length_error, base_length, unit, tolerance):
    total = peak = 0.0
    matched = 0
    for ref_index, sample_index in _alignment(reference, sample):
        delta = _distance_squared(reference[ref_index], sample[sample_index])
        total += delta
        peak = max(peak, delta)
        matched += 1
    values = {
        "rms_grid_error": sqrt(total / matched),
        "peak_grid_error": sqrt(peak),
        "length_grid_error": length_error,
    }
    limits = {
        "rms_grid_error": 1.25 * unit * tolerance,
        "peak_grid_error": 2.5 * unit * tolerance,
        "length_grid_error": max(1.5 * unit, 0.5 * base_length) * tolerance,
    }
    values["reasons"] = tuple(name for name in limits if values[name] > limits[name])
    values["limits"] = limits
    return values


# Weight average error, peak error, and length mismatch by 60%, 25%, and 15%.
def match_cost(match):
    return sum(weight * match[field] / match['limits'][field] for weight, field in (
        (0.6, 'rms_grid_error'), (0.25, 'peak_grid_error'), (0.15, 'length_grid_error')))


def pair_cost(left, right, grid):
    """Use the shorter path to set length tolerance. Do not link dissimilar paths."""
    first, second = left.length, right.length
    unit = (grid - 1) / 7
    shorter = min(first, second)
    gap = abs(first - second)
    if gap > max(1.5 * unit, .5 * shorter):
        return None
    match = _compare(left.resample(32), right.resample(32), gap, shorter, unit, 1.0)
    if match['reasons']:
        return None
    return round(10000 * match_cost(match))
