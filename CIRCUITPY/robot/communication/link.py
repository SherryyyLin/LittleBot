import json
import usb_cdc

from ..config import DEVICE_NAME
from . import Protocol


class Channel:
    def __init__(self, stream, packet):
        self.stream = stream
        self.packet = packet
        self.clear()

    def clear(self):
        self.buffer = b''
        self.pending = b''
        self.discard = False

    # Assemble complete JSON lines even when a read ends in the middle of a message.
    def receive(self):
        size = self.stream.in_waiting
        if size:
            self.buffer += self.stream.read(min(192, size)) or b''
        while b'\n' in self.buffer:
            line, self.buffer = self.buffer.split(b'\n', 1)
            if not self.discard and 0 < len(line) <= 480:
                try:
                    request = json.loads(line.decode('utf-8'))
                    if type(request) is dict and type(request.get('id')) is int:
                        yield request
                except (ValueError, RuntimeError):
                    pass
            self.discard = False
        if len(self.buffer) > 480:
            self.buffer = b''
            self.discard = True

    def send(self, message, priority=False):
        if priority:
            self.pending = b'\n'
        if len(self.pending) < 2400:
            self.pending += json.dumps(message).encode('utf-8') + b'\n'

    def flush(self):
        if self.pending:
            fragment = self.pending[:self.packet]
            sent = self.stream.write(fragment)
            if self.packet == 20:
                sent = len(fragment)
            if sent:
                self.pending = self.pending[sent:]


class Link:
    def __init__(self, brain):
        self.brain = brain
        self.protocol = Protocol(brain)
        self.usb = self.ble = self.radio = self.owner = None
        self.check_at = self.last_message = self.next_radio = self.confirm_until = self.refresh_at = 0
        self.signature = None
        self.clear_seen = self.confirmed = False
        if usb_cdc.data:
            usb_cdc.data.timeout = usb_cdc.data.write_timeout = 0
            self.usb = Channel(usb_cdc.data, 128)
        try:
            from adafruit_ble import BLERadio
            from adafruit_ble.advertising.standard import ProvideServicesAdvertisement
            from adafruit_ble.services.nordic import UARTService
            radio = BLERadio()
            radio.name = DEVICE_NAME
            uart = UARTService()
            self.ad = ProvideServicesAdvertisement(uart)
            self.ble = Channel(uart, 20)
            self.radio = radio
        except Exception as error:
            print('BLE:', error)
            brain.output.faults.append('ble')

    def _detach(self, now):
        if self.owner:
            self.owner.clear()
            self.protocol.reset()
            self.brain.offline(now)
            self.owner = self.signature = None
        self.confirmed = False
        self.confirm_until = 0

    # Grant control to one client. Bluetooth also requires a local hand gesture.
    def _receive(self, channel, now):
        for request in channel.receive():
            op = request.get('op')
            if channel != self.owner:
                error = 'busy' if self.owner else 'hello'
                if not self.owner and op == 'hello':
                    if channel == self.ble and not self.confirmed:
                        if now > self.confirm_until:
                            self.confirm_until = now+20
                            self.clear_seen = False
                        error = 'wave'
                    else:
                        self.owner = channel
                if channel != self.owner:
                    channel.send({'id': request['id'], 'ok': False, 'error': error})
                    continue
            self.last_message = now
            if op == 'bye':
                self._detach(now)
                break
            channel.send(self.protocol.handle(request, now), op == 'stop')
            if op == 'stop':
                channel.buffer = b''
                break

    # Expire idle sessions and send state changes ahead of joystick samples.
    def _service(self, now, position):
        self.protocol.tick(now)
        wired = self.usb and self.usb.stream.connected
        wireless = self.radio and self.radio.connected
        if not wireless:
            self.confirmed = False
            self.confirm_until = 0
            if self.ble and (self.ble.buffer or self.ble.pending):
                self.ble.clear()
            if self.radio and not self.radio.advertising and now >= self.next_radio:
                self.next_radio = now + 2
                try:
                    self.radio.start_advertising(self.ad)
                except (RuntimeError, OSError, ValueError) as error:
                    print('Advertising:', error)
                    if 'ble' not in self.brain.output.faults:
                        self.brain.output.faults.append('ble')
                else:
                    if 'ble' in self.brain.output.faults:
                        self.brain.output.faults.remove('ble')
        if self.owner and (now-self.last_message > 20 or not (wired if self.owner == self.usb else wireless)):
            self._detach(now)
        if wireless and not self.owner and now < self.confirm_until:
            if self.brain.hand == 0:
                self.clear_seen = True
            elif self.clear_seen and self.brain.hand in (1, 2):
                self.confirmed = True
        for channel, connected in ((self.usb, wired), (self.ble, wireless)):
            if connected:
                self._receive(channel, now)
                if channel != self.owner:
                    channel.flush()
        events = self.brain.drain()
        if not self.owner:
            return
        for event in events:
            self.owner.send(event)
        if now >= self.check_at or events:
            self.check_at = now + .12
            status = self.brain.status()
            if status != self.signature or now >= self.refresh_at:
                self.owner.send(status)
                self.signature = status
                self.refresh_at = now+2
        if position is not None and len(self.owner.pending) < 100:
            self.owner.send({'p': [round(axis*100) for axis in position]})
        self.owner.flush()

    def poll(self, now, position):
        try:
            self._service(now, position)
        except (OSError, ValueError, RuntimeError, ConnectionError) as error:
            print('Link:', error)
            self._detach(now)
