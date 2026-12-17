import argparse
import json
import mimetypes
import os
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


# Share the board’s learning and behavior code with the simulator.
ROOT = Path(__file__).resolve().parent
BOARD = ROOT.parent / 'CIRCUITPY'
sys.path.insert(0, str(BOARD))
from robot.behavior import Brain
from robot.communication import Protocol
from robot.learning import Store
from robot.speaker.config import AUDIO_FILES


# Each session owns a separate in-memory robot with no hardware outputs.
class VirtualRobot:
    ready = True
    busy = False

    def __init__(self):
        self.faults = []
        self.move_name = ''
        self.brain = Brain(Store(), self, time.monotonic())
        self.protocol = Protocol(self.brain)
        self.next_sample = 0

    def move(self, command):
        self.move_name = command

    def prepare(self, action):
        return True

    def face(self, name):
        pass

    def sound(self, name):
        pass

    def stop(self):
        self.move_name = ''

    def calibrate(self):
        pass

    # Apply the optional command, sample the stick, and return events plus current state.
    def interact(self, data):
        now = time.monotonic()
        self.protocol.tick(now)
        messages = []
        if data.get('cmd'):
            messages.append(self.protocol.handle(data['cmd'], now))
        position = None
        if now >= self.next_sample:
            self.next_sample = now+.04
            position = tuple(max(-1, min(1, float(axis))) for axis in data['p'])
            if len(position) != 2:
                raise ValueError('position')
            messages.append({'p': [round(axis*100) for axis in position]})
        self.brain.tick(now, position, int(data.get('hand', 0)) & 3)
        messages.extend(self.brain.drain())
        messages.append(self.brain.status())
        return messages


sessions = {}
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_data(self, data, kind):
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    # Serve registered sounds from the board folder and web assets from the site folder.
    def do_GET(self):
        route = unquote(urlsplit(self.path).path).strip('/') or 'index.html'
        if route.startswith('audio/') and route[6:] in AUDIO_FILES:
            target = BOARD / 'robot/speaker/assets' / AUDIO_FILES[route[6:]]
        else:
            target = (ROOT/route).resolve()
            if ROOT not in target.parents or target.suffix not in {'.html', '.css', '.js', '.svg', '.png'}:
                self.send_error(404)
                return
        if not target.is_file():
            self.send_error(404)
            return
        self.send_data(target.read_bytes(), mimetypes.guess_type(target.name)[0] or 'application/octet-stream')

    # Only the local site can submit JSON requests to the simulation endpoint.
    def do_POST(self):
        expected = ['http://%s:%s' % (host, self.server.server_port) for host in ('127.0.0.1','localhost')]
        if self.path != '/sim' or self.headers.get('Origin') not in expected or self.headers.get('Content-Type') != 'application/json':
            self.send_error(403)
            return
        try:
            length = int(self.headers['Content-Length'])
            if not 0 < length <= 2048:
                raise ValueError('size')
            data = json.loads(self.rfile.read(length))
            token = data.get('token')
            with lock:
                if token is None:
                    if len(sessions) >= 8:
                        sessions.pop(next(iter(sessions)))
                    token = secrets.token_hex(12)
                    sessions[token] = VirtualRobot()
                if token not in sessions:
                    self.send_error(410)
                    return
                result = sessions[token].interact(data)
            self.send_data(json.dumps({'token': token, 'messages': result}).encode(), 'application/json')
        except (AttributeError, TypeError, ValueError, KeyError):
            self.send_error(400)


# Bind to loopback. If the preferred port is busy, let the OS choose one.
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--open', action='store_true')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    try:
        server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    except OSError:
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    url = f'http://127.0.0.1:{server.server_port}/'
    print('Little Robot Lab:', url, '\nKeep this window open. Press Ctrl+C to stop.', flush=True)
    if args.open:
        if sys.platform == 'darwin' and os.path.exists('/Applications/Google Chrome.app'):
            subprocess.run(['open', '-a', 'Google Chrome', url], check=False)
        else:
            webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
