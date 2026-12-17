import binascii
import json
import os
from errno import ENOENT

from ..memory.actions import ACTIONS, ActionMemory
from ..memory.selection import CAPACITY
from ..memory.trajectory import Trajectory
from ..memory.path_learning import SpatialPath, match_cost


MAX_ARCHIVE = 48000


def checksum(text):
    first, second = 1, 0
    for value in text.encode('utf-8'):
        first = (first + value) % 65521
        second = (second + first) % 65521
    return '%04x%04x' % (second, first)


def encode(commands, order):
    used = {key: 0 for key in ACTIONS}
    rows = []
    for name in order:
        trace = commands[name][used[name]]
        used[name] += 1
        rows.append((name, trace.duration_ms, binascii.hexlify(trace._packed).decode('ascii')))
    return json.dumps({'version': 6, 'grid': 16, 'samples': rows})


def decode(text):
    if not 0 < len(text) <= MAX_ARCHIVE:
        raise ValueError('bad_file')
    data = json.loads(text)
    if not isinstance(data, dict) or data.get('version') != 6 or data.get('grid') != 16:
        raise ValueError('bad_file')
    rows = data.get('samples')
    if not isinstance(rows, list) or len(rows) > len(ACTIONS)*CAPACITY:
        raise ValueError('bad_file')
    commands, order = {}, []
    for row in rows:
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError('bad_file')
        name, duration, packed = row
        if name not in ACTIONS or type(duration) is not int or not 500 <= duration <= 10000:
            raise ValueError('bad_file')
        if not isinstance(packed, str) or not 18 <= len(packed) <= 1212 or len(packed) % 6:
            raise ValueError('bad_file')
        if any(letter not in '0123456789abcdef' for letter in packed):
            raise ValueError('bad_file')
        trace = Trajectory(16, duration, binascii.unhexlify(packed))
        previous = commands.get(name, ())
        if len(previous) >= CAPACITY or SpatialPath.from_trajectory(trace).length < 5:
            raise ValueError('bad_file')
        commands[name] = previous + (trace,)
        order.append(name)
    return commands, tuple(order)


def remove_if_present(filename):
    try:
        os.remove(filename)
    except OSError as error:
        if error.args[0] != ENOENT:
            raise


# Use memory only in the simulator. On the board, read and write an archive.
class Store(ActionMemory):
    def __init__(self, filename=None):
        super().__init__()
        self.filename = filename
        self.revision = 0
        self.health = 'ok' if filename else 'demo'
        self._valid_main = False
        if not filename:
            return
        for source in (filename, filename + '.bak'):
            try:
                with open(source, 'r') as stream:
                    record = json.loads(stream.read(MAX_ARCHIVE + 1024))
                if type(record) is not dict or type(record.get('data')) is not str:
                    raise ValueError('bad_file')
                if checksum(record['data']) != record.get('sum'):
                    raise ValueError('bad_file')
                commands, order = decode(record['data'])
                self._commit(commands, order, persist=False)
                self._valid_main = source == filename
                self.health = 'ok' if self._valid_main else 'recovered'
                break
            except OSError as error:
                if error.args[0] != ENOENT:
                    self.health = 'damaged'
            except (ValueError, TypeError, RuntimeError):
                self.health = 'damaged'

    # Write the temporary file before rotating the previous copy into the backup.
    def _write(self, commands, order):
        if self.filename:
            text = encode(commands, order)
            staged = self.filename + '.tmp'
            backup = self.filename + '.bak'
            with open(staged, 'w') as stream:
                json.dump({'sum': checksum(text), 'data': text}, stream)
            if hasattr(os, 'sync'):
                os.sync()
            if self._valid_main:
                remove_if_present(backup)
                os.rename(self.filename, backup)
                self._valid_main = False
            else:
                remove_if_present(self.filename)
            os.rename(staged, self.filename)
            self._valid_main = True
            self.health = 'ok'
        self.revision += 1

    def counts(self):
        return [len(self._commands.get(name, ())) for name in ACTIONS]

    def archive(self):
        return encode(self._commands, self._order)

    def restore(self, text):
        try:
            commands, order = decode(text)
        except (ValueError, TypeError, RuntimeError):
            raise ValueError('bad_file')
        self._commit(commands, order)

    def path(self, name, index=-1):
        self._name(name)
        if type(index) is not int or not -1 <= index < len(self._commands.get(name, ())):
            raise ValueError('bad_action')
        if index < 0:
            points = self.get_path(name) or ()
        else:
            points = SpatialPath.from_trajectory(self._commands[name][index]).points
        return ''.join('%02x%02x' % (round(horizontal*10), round(vertical*10))
                       for horizontal, vertical in points)

    def learn(self, name, trace):
        return self.add_example(name, trace.duration_ms, trace._packed)

    # Only trained actions compete. The top rounded similarity must exceed 60.
    def predict(self, trace):
        candidate = SpatialPath.from_trajectory(trace)
        ranking, scores = [], []
        for name in ACTIONS:
            if not self.can_guess(name):
                scores.append(None)
                continue
            match = self._model(name).compare(candidate, 1.0)
            cost = match_cost(match)
            score = round(100 / (1 + cost * cost))
            scores.append(score)
            ranking.append((cost, name, score))
        ranking.sort()
        winner = None
        if ranking and ranking[0][2] > 60:
            winner = ranking[0][1]
        return winner, scores
