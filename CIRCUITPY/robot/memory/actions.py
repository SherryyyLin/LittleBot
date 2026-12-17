"""Keep raw demonstrations and select which paths to combine as examples change."""

from .path_learning import LearnedPath, SpatialPath
from .selection import CAPACITY, Selection
from .trajectory import TimedPathView, Trajectory


ACTIONS = ("dance", "think", "nap")


class NoPathMotion(ValueError):
    """The demonstration has no motion after removing pauses."""


class ActionMemory:
    def __init__(self):
        self._grid = 16
        self._pools = {}
        self._commands = {}
        self._order = ()
        self._models = {}

    @property
    def grid(self):
        return self._grid

    def _name(self, command):
        if command not in ACTIONS:
            raise ValueError('bad_action')
        return command

    def _write(self, commands, order):
        pass

    def _commit(self, commands, order, persist=True):
        pools = {}
        models = {}
        for name, traces in commands.items():
            if traces is self._commands.get(name):
                pools[name] = self._pools[name]
                if name in self._models:
                    models[name] = self._models[name]
            else:
                pools[name] = Selection(traces, self._grid, self._pools.get(name))
        if persist:
            self._write(commands, order)
        self._pools, self._models = pools, models
        self._commands = commands
        self._order = tuple(order)

    def can_guess(self, name=None):
        if name is None:
            return any(pool.ready for pool in self._pools.values())
        return name in self._pools and self._pools[name].ready

    def selection(self, name):
        return self._pools[name].selected if name in self._pools else ()

    def group(self, name):
        return self._pools[name].group if name in self._pools else ()

    def add_example(self, command, duration_ms, packed):
        """Keep every valid gesture, even if it differs from the current template."""
        name = self._name(command)
        trace = Trajectory(self._grid, duration_ms, packed)
        candidate = SpatialPath.from_trajectory(trace)
        if candidate.length < 5:
            raise NoPathMotion('short')
        previous = self._commands.get(name, ())
        commands = self._commands.copy()
        commands[name] = (previous + (trace,))[-CAPACITY:]
        order = list(self._order)
        if len(previous) == CAPACITY:
            order.remove(name)
        order.append(name)
        self._commit(commands, tuple(order))
        return len(commands[name])

    def commands(self):
        return tuple(sorted(self._commands))

    def _model(self, name):
        if name not in self._models:
            self._models[name] = LearnedPath(self._pools[name].traces, self._grid)
        return self._models[name]

    def get_path(self, command):
        """Return the fused path without timestamps, or None for an untaught action."""
        name = self._name(command)
        return self._model(name).points if name in self._commands else None

    def get_action(self, command):
        """Give the fused path evenly spaced timestamps for the legacy interface."""
        name = self._name(command)
        if name not in self._commands:
            return None
        durations = sorted(trace.duration_ms for trace in self._pools[name].traces)
        middle = len(durations) // 2
        duration_ms = (durations[(len(durations) - 1) // 2] + durations[middle]) // 2
        return TimedPathView(self._model(name).points, self._grid, duration_ms)

    def analyze(self, command):
        """Report the example count, fused point count, and median path length."""
        name = self._name(command)
        if name not in self._commands:
            return None
        model = self._model(name)
        return {
            "examples": len(self._commands[name]),
            "selected": self.selection(name),
            "path_points": len(model.points),
            "typical_length_grid": model.typical_length,
        }

    def clear_last_teaching(self):
        """Remove the last saved example and return its action name, or None if empty."""
        if not self._commands:
            return None
        if self._order:
            name = self._order[-1]
        elif len(self._commands) == 1:
            name = next(iter(self._commands))
        else:
            raise ValueError("latest teaching is unknown in legacy memory; clear a command explicitly")
        commands = self._commands.copy()
        remaining = commands[name][:-1]
        if remaining:
            commands[name] = remaining
        else:
            del commands[name]
        self._commit(commands, self._order[:-1])
        return name

    def clear_command_teachings(self, command):
        """Remove all examples for one action and return the number of actions removed (0 or 1)."""
        name = self._name(command)
        if name not in self._commands:
            return 0
        commands = self._commands.copy()
        del commands[name]
        order = tuple(entry for entry in self._order if entry != name)
        self._commit(commands, order)
        return 1

    def clear_all_teachings(self):
        """Delete all demonstrations and return the number of actions removed."""
        removed = len(self._commands)
        if removed:
            self._commit({}, ())
        return removed

    def clear(self, command=None):
        """Support the original clear interface and return the number of actions removed."""
        if command is None:
            return self.clear_all_teachings()
        return self.clear_command_teachings(command)
