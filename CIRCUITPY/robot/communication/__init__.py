from ..learning.store import MAX_ARCHIVE, checksum


class Protocol:
    def __init__(self, brain):
        self.brain = brain
        self.reset()

    def reset(self):
        self.download = ''
        self.upload = None
        self.deadline = 0

    def tick(self, now):
        if self.upload is not None and now > self.deadline:
            self.brain.cancel(now)
            self.reset()

    # Freeze the requested archive or path at offset zero so all chunks match.
    def _read(self, request):
        offset = request.get('offset', 0)
        if offset == 0:
            memory = self.brain.memory
            if request.get('kind') == 'archive':
                self.download = memory.archive()
            else:
                self.download = memory.path(request.get('action'), request.get('index', -1))
            self.digest = checksum(self.download)
        if type(offset) is not int or not 0 <= offset <= len(self.download):
            raise ValueError('bad_request')
        return {'offset': offset, 'text': self.download[offset:offset+192],
                'sum': self.digest, 'size': len(self.download)}

    # Route control requests and verify the upload before replacing stored examples.
    def _command(self, request, now):
        op = request.get('op')
        if op in ('hello', 'status'):
            return {'version': 6, 'state': self.brain.status()}
        if op == 'ping':
            return {}
        if op == 'read':
            return self._read(request)
        if op == 'begin':
            size = request.get('size')
            if self.brain.phase not in ('idle', 'sleep', 'feedback'):
                raise ValueError('busy')
            if type(size) is not int or not 1 <= size <= MAX_ARCHIVE:
                raise ValueError('bad_file')
            self.brain.cancel(now)
            self.brain.phase = 'upload'
            self.size, self.expected = size, request.get('sum')
            self.upload = bytearray()
            self.deadline = now+12
        elif op in ('write', 'restore'):
            if self.brain.phase != 'upload' or self.upload is None:
                raise ValueError('expired')
            if op == 'write':
                part = request.get('text')
                if type(part) is not str or len(part) > 192 or len(self.upload) + len(part) > self.size:
                    raise ValueError('bad_file')
                if request.get('offset') != len(self.upload):
                    raise ValueError('bad_offset')
                self.upload.extend(part.encode('utf-8'))
                self.deadline = now + 12
                return {'offset': len(self.upload)}
            try:
                if len(self.upload) != self.size:
                    raise ValueError('bad_file')
                archive = self.upload.decode('utf-8')
                self.upload = None
                if checksum(archive) != self.expected:
                    raise ValueError('bad_file')
                self.brain.memory.restore(archive)
            finally:
                self.brain.cancel(now)
                self.reset()
        else:
            if op in ('stop', 'cancel'):
                self.reset()
            self.brain.command(request, now)
        return {}

    def handle(self, request, now):
        if not isinstance(request, dict) or type(request.get('id')) is not int:
            return {'id': 0, 'ok': False, 'error': 'bad_request'}
        response = {'id': request['id'], 'ok': True}
        try:
            response.update(self._command(request, now))
        except (TypeError, ValueError, OSError, RuntimeError, MemoryError) as error:
            reason = 'storage' if isinstance(error, OSError) else 'bad_request'
            if isinstance(error, ValueError) and str(error) in (
                'bad_action', 'bad_file', 'bad_offset', 'paused', 'busy',
                'not_ready', 'expired', 'no_motion', 'untrained', 'calibration'):
                reason = str(error)
            response.update({'ok': False, 'error': reason})
        return response
