from .. import config
from ..learning import Recorder
from ..memory.actions import ACTIONS


# Each cue specifies elapsed seconds, facial expression, sound, and movement.
PROGRAMS = {
    'dance': ((0, 'awe', None, None), (.5, 'glee', 'dance', None),
              (1, 'glee', None, 'sway'), (7, 'happy', None, None), (8, None, None, None)),
    'think': ((0, 'skeptic', None, None), (1, 'skeptic', None, 'down'),
              (3, 'focused', None, None), (5, 'awe', None, None),
              (6, 'happy', None, 'up'), (8, None, None, None)),
    'nap': ((0, 'sleepy', None, None), (1, 'sleep', 'nap', None),
            (6, 'neutral', None, None), (7, None, None, None)),
}


class Brain:
    def __init__(self, memory, output, now):
        self.memory = memory
        self.output = output
        self.mode = 'auto'
        self.muted = False
        self.phase = 'idle'
        self.face = None
        self.action = None
        self.events = []
        self.recorder = None
        self.last_trace = None
        self.guess_id = 0
        self.last_active = now
        self.released = False
        self.cooldown = now + .5
        self.hand = self.candidate = 0
        self.hand_since = now
        self.looking = 0
        self.turn_at = now
        self._mood('neutral')

    def _mood(self, face):
        if face != self.face:
            self.face = face
            self.output.face(face)

    def _play(self, name):
        if self.muted:
            return
        self.output.sound(name)
        self.events.append({'t': 'sound', 'name': name})

    def status(self):
        return {'t': 'state', 'phase': self.phase, 'mode': self.mode, 'action': self.action,
                'face': self.face, 'hand': self.hand, 'mute': self.muted, 'counts': self.memory.counts(),
                'selected': [self.memory.selection(name) for name in ACTIONS],
                'groups': [self.memory.group(name) for name in ACTIONS],
                'rev': self.memory.revision, 'health': self.memory.health, 'faults': self.output.faults,
                'ready': self.output.ready}

    def drain(self):
        events, self.events = self.events, []
        return events

    def _reset(self, now, cooldown=.45):
        self.phase, self.action = 'idle', None
        self.recorder = None
        self.released = False
        self.last_active = now
        self.cooldown = now + cooldown
        self._mood('neutral')

    def cancel(self, now, pause=False):
        self.output.stop()
        self.events = [{'t': 'sound', 'name': None}]
        self._reset(now, 1.0)
        self.last_trace = None
        if pause:
            self.phase = 'paused'
            self._mood('focused')

    def offline(self, now):
        self.mode = 'auto'
        self.cancel(now, self.phase == 'paused')

    def _feedback(self, now, face, sound, reason):
        self._reset(now, 1.25)
        self.phase = 'feedback'
        self._mood(face)
        self._play(sound)
        self.events.append({'t': 'notice', 'code': reason})

    def _show(self, now, action, replay):
        self.output.stop()
        if action != 'nap' and (self.hand or self.candidate):
            self._feedback(now, 'worried', 'blip', 'obstacle')
            return
        if action == 'dance':
            self.looking = 0
        self.phase, self.action = 'show', action
        self.step = 0
        self.started = None
        self.replay = replay
        self._mood(PROGRAMS[action][0][1])

    # Wait for positioning before starting the cue clock. An obstruction stops motion.
    def _perform(self, now):
        if self.action != 'nap' and self.hand:
            self.output.stop()
            self.events.append({'t': 'sound', 'name': None})
            self._feedback(now, 'worried', 'blip', 'obstacle')
            return
        if self.started is None:
            if self.action != 'nap' and self.output.busy:
                return
            if self.action != 'nap' and not self.output.prepare(self.action):
                return
            self.started = now
            self.events.append({'t': 'perform', 'action': self.action, 'replay': self.replay})
        due, mood, sound, move = PROGRAMS[self.action][self.step]
        if now - self.started < due or (self.action != 'nap' and (move or not mood) and self.output.busy):
            return
        if not mood:
            self._reset(now, 1)
            self.events.append({'t': 'notice', 'code': 'done'})
            return
        self._mood(mood)
        if sound:
            self._play(sound)
        if move:
            self.output.move(move)
        self.step += 1

    def _learn(self, now, name, trace):
        count = self.memory.learn(name, trace)
        self.last_trace = None
        if count-1 in self.memory.selection(name):
            self._feedback(now, 'glee', 'ding', 'saved')
        else:
            self._feedback(now, 'skeptic', 'blip', 'retained')
        self.events.append({'t': 'learned', 'action': name})

    # A teaching session saves the trace. A guess compares it without saving it.
    def _finish(self, now):
        trace = self.recorder.finish(now)
        self.recorder = None
        if self.action:
            self._learn(now, self.action, trace)
            return
        self._mood('skeptic')
        winner, scores = self.memory.predict(trace)
        self.last_trace = trace
        self.guess_id += 1
        self.events.append({'t': 'guess', 'guess': self.guess_id, 'winner': winner, 'scores': scores})
        if winner:
            self._show(now, winner, True)
        else:
            self._feedback(now, 'confused', 'unknown', 'unknown')

    def finish(self, now):
        if self.phase != 'record':
            raise ValueError('no_motion')
        try:
            self._finish(now)
        except (OSError, ValueError) as error:
            reason = 'storage' if isinstance(error, OSError) else str(error)
            self._feedback(now, 'confused', 'unknown', reason)

    def command(self, request, now):
        op, name = request.get('op'), request.get('action')
        if op == 'stop':
            self.cancel(now, True)
        elif op == 'mute':
            self.muted = bool(request.get('value'))
            if self.muted:
                self.output.sound(None)
                self.events.append({'t': 'sound', 'name': None})
        elif self.phase == 'paused':
            if op != 'resume':
                raise ValueError('paused')
            self._reset(now)
        elif op == 'cancel':
            self.cancel(now)
        elif op == 'finish':
            self.finish(now)
        elif self.phase not in ('idle', 'sleep', 'feedback'):
            raise ValueError('busy')
        elif op == 'mode':
            if request.get('value') not in ('manual', 'auto'):
                raise ValueError('bad_request')
            self.mode = request['value']
            self._reset(now, .15)
        elif op == 'calibrate':
            self.output.calibrate()
            self._reset(now)
        elif op in ('undo', 'forget', 'clear'):
            if op == 'undo':
                self.memory.clear_last_teaching()
            elif op == 'clear':
                self.memory.clear_all_teachings()
            else:
                self.memory.clear_command_teachings(name)
            self.last_trace = None
            self._feedback(now, 'surprised', 'clear', 'erased')
        elif op == 'correct':
            if self.last_trace is None or request.get('guess') != self.guess_id:
                raise ValueError('expired')
            self._learn(now, name, self.last_trace)
        elif op in ('teach', 'guess'):
            if not self.output.ready:
                raise ValueError('not_ready')
            if op == 'teach' and name not in ACTIONS:
                raise ValueError('bad_action')
            if op == 'guess' and not self.memory.can_guess():
                raise ValueError('untrained')
            self.output.stop()
            self._reset(now, 0)
            self.last_trace = None
            self.phase = 'ready'
            self.action = name if op == 'teach' else None
            self._mood('awe')
            self._play('listen')
        elif op in ('preview', 'show'):
            if name not in ACTIONS:
                raise ValueError('bad_action')
            if op == 'show' and name not in self.memory.commands():
                raise ValueError('untrained')
            self._show(now, name, op == 'show')
        else:
            raise ValueError('bad_request')

    # Debounce the sensors and advance recording, playback, or idle behavior.
    def tick(self, now, position, raw_hand):
        if raw_hand != self.candidate:
            self.candidate, self.hand_since = raw_hand, now
        if now-self.hand_since >= .1:
            self.hand = raw_hand
        if self.phase in ('paused', 'upload'):
            return
        if self.phase == 'show':
            self._perform(now)
            return
        if self.phase == 'feedback':
            if now >= self.cooldown:
                self._reset(now, 0)
            return
        if position is not None:
            moving = bool(position[0] or position[1])
            if not moving:
                self.released = True
            if moving:
                self.last_active = now
            auto = self.mode == 'auto' and self.phase in ('idle', 'sleep') and self.memory.can_guess()
            if self.released and moving and (self.phase == 'ready' or (auto and now >= self.cooldown)):
                self.output.stop()
                self.last_trace = None
                self.phase = 'record'
                self.recorder = Recorder(now, auto)
                self._mood('focused')
                self.events.append({'t': 'start', 'action': self.action, 'auto': auto})
            if self.phase == 'record':
                try:
                    if self.recorder.sample(now, position):
                        self.finish(now)
                except ValueError as error:
                    self._feedback(now, 'confused', 'unknown', str(error))
                return
        if self.phase in ('ready', 'record'):
            if self.phase == 'record' and now-self.recorder.last > .3:
                self._feedback(now, 'confused', 'unknown', 'gap')
            elif self.phase == 'ready' and now-self.last_active > 30:
                self._reset(now)
            return
        if self.hand:
            self.last_active = now
        if now < self.cooldown:
            return
        age = now-self.last_active
        if age >= config.IDLE_SLEEP:
            self.phase = 'sleep'
            self._mood('sleep')
            return
        self.phase = 'idle'
        if self.hand:
            self.turn_at = now
        target = self.hand if self.hand else (self.looking if now-self.turn_at < 3 else 0)
        if target != self.looking and not self.output.busy:
            self.output.move('left' if target == 1 else 'right' if target == 2 else 'center')
            self.looking = target
        if self.hand:
            self._mood('happy')
        elif age > config.IDLE_SLEEP-3:
            self._mood('sleepy')
        else:
            self._mood('happy' if 15 < age % 22 < 17 else 'neutral')
