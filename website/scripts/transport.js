const service = '6e400001-b5a3-f393-e0a9-e50e24dcca9e';
const receive = service.replace('0001-', '0002-');
const transmit = service.replace('0001-', '0003-');
const delay = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));

// Match the Adler-32 checksum used by the robot’s memory store.
export function checksum(text) {
  let first = 1, second = 0;
  for (const value of new TextEncoder().encode(text)) {
    first = (first + value) % 65521;
    second = (second + first) % 65521;
  }
  return [second, first].map(value => value.toString(16).padStart(4, '0')).join('');
}

export class LabLink {
  constructor(emit) {
    this.emit = emit;
    this.kind = 'off';
    this.sequence = 0;
    this.generation = 0;
    this.pending = new Map();
    this.queue = [];
    this.stick = [0, 0];
    this.hand = 0;
    this.token = null;
  }

  // Match replies by ID. Messages without IDs are unsolicited events.
  handle(message) {
    if (message.id !== undefined) {
      const job = this.pending.get(message.id);
      if (!job) return;
      this.pending.delete(message.id);
      clearTimeout(job.timer);
      if (!message.ok) job.reject(new Error(message.error));
      else {
        if (message.state && !Array.isArray(message.state.selected)) {
          job.reject(new Error('protocol'));
          return;
        }
        if (message.state) this.emit(message.state);
        job.resolve(message);
      }
    } else if (message.t !== 'state' || Array.isArray(message.selected)) this.emit(message);
  }

  // Keep incomplete JSON lines across USB reads and Bluetooth notifications.
  parse(bytes) {
    this.partial += this.decoder.decode(bytes, {stream:true});
    const lines = this.partial.split('\n');
    this.partial = lines.pop();
    if (this.partial.length > 4096) this.partial = '';
    for (const line of lines) {
      if (!line.trim()) continue;
      let message;
      try { message = JSON.parse(line); } catch { continue; }
      if (message && typeof message === 'object') this.handle(message);
    }
  }

  // Each poll sends the simulated inputs and at most one queued command.
  async simulation(generation) {
    while (generation === this.generation) {
      const start = performance.now();
      const cmd = this.queue.shift();
      try {
        const response = await fetch('/sim', {
          method:'POST', headers:{'Content-Type':'application/json'},
          body:JSON.stringify({token:this.token, cmd, p:this.stick, hand:this.hand}),
          signal:AbortSignal.timeout(4500)
        });
        if (generation !== this.generation) return;
        if (!response.ok) throw new Error('server');
        const result = await response.json();
        if (generation !== this.generation) return;
        this.token = result.token;
        for (const message of result.messages) this.handle(message);
      } catch {
        if (generation === this.generation) {
          this.token = null;
          this.close('server');
        }
        return;
      }
      await delay(Math.max(0, (this.queue.length ? 5 : 50) - (performance.now()-start)));
    }
  }

  async listen(reader, generation) {
    try {
      while (this.generation === generation) {
        const {value, done} = await reader.read();
        if (done || generation !== this.generation) break;
        this.parse(value);
      }
    } catch {} finally {
      reader.releaseLock();
      if (this.generation === generation) this.close('disconnected');
    }
  }

  // Open the transport and check the protocol version before reporting a connection.
  async open(kind) {
    let device;
    if (kind === 'ble') {
      if (!navigator.bluetooth) throw new Error('browser');
      device = await navigator.bluetooth.requestDevice({filters:[{services:[service]}]});
    } else if (kind === 'usb') {
      if (!navigator.serial) throw new Error('browser');
      device = await navigator.serial.requestPort();
    }
    await this.close();
    const generation = ++this.generation;
    this.decoder = new TextDecoder();
    this.partial = '';
    this.kind = kind;
    this.emit({t:'link',kind:'connecting'});
    try {
      if (kind === 'ble') {
        this.device = device;
        device.addEventListener('gattserverdisconnected', () => {
          if (generation === this.generation) this.close('disconnected');
        }, {once:true});
        const server = await device.gatt.connect();
        const nus = await server.getPrimaryService(service);
        this.rx = await nus.getCharacteristic(receive);
        const tx = await nus.getCharacteristic(transmit);
        tx.addEventListener('characteristicvaluechanged', event => {
          if (generation === this.generation) this.parse(event.target.value);
        });
        await tx.startNotifications();
      } else if (kind === 'usb') {
        this.port = device;
        await device.open({baudRate:115200});
        await device.setSignals({dataTerminalReady:true});
        this.writer = device.writable.getWriter();
        this.reader = device.readable.getReader();
        this.listen(this.reader, generation);
      } else this.simulation(generation);
      const end = performance.now()+20000;
      while (generation === this.generation) {
        try {
          const reply = await this.send('hello');
          if (reply.version !== 6) throw new Error('protocol');
          break;
        } catch (error) {
          if (error.message !== 'wave' || performance.now()>end) throw error;
          this.emit({t:'wave'});
          await delay(420);
        }
      }
      if (generation !== this.generation) return;
      this.emit({t:'link',kind});
      if (kind !== 'sim') this.timer = setInterval(() => {
        this.send('ping').catch(error => {
          if (generation === this.generation && error.message !== 'cancelled') this.close('disconnected');
        });
      }, 5000);
    } catch (error) {
      if (generation === this.generation) await this.close();
      throw error;
    }
  }

  // Invalidate callbacks from the old connection before releasing its resources.
  async close(reason='') {
    const old = this.kind;
    this.kind = 'off';
    this.generation++;
    clearInterval(this.timer);
    this.queue = [];
    this.sending = false;
    this.stick = [0, 0];
    this.hand = 0;
    for (const job of this.pending.values()) {
      clearTimeout(job.timer);
      job.reject(new Error('cancelled'));
    }
    this.pending.clear();
    const {reader,writer,port,device} = this;
    this.reader = this.writer = this.port = this.device = this.rx = null;
    if (old !== 'off') this.emit({t:'link',kind:'off',reason});
    if (old === 'sim') this.token = null;
    if (device?.gatt.connected) device.gatt.disconnect();
    if (reader) await reader.cancel().catch(()=>{});
    if (writer) writer.releaseLock();
    if (port) await port.close().catch(()=>{});
  }

  send(op, options={}) {
    if (this.kind === 'off') return Promise.reject(new Error('disconnected'));
    const id = ++this.sequence;
    if (op === 'stop') {
      for (const job of this.pending.values()) {
        clearTimeout(job.timer);
        job.reject(new Error('cancelled'));
      }
      this.pending.clear();
      this.queue = [];
    }
    return new Promise((resolve,reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error('timeout'));
      }, 6500);
      this.pending.set(id,{resolve,reject,timer});
      this.queue.push({id, op, ...options});
      if (this.kind !== 'sim') this.flush();
    });
  }

  // Serialize writes and split Bluetooth requests into 20-byte fragments.
  async flush() {
    if (this.sending) return;
    this.sending = true;
    const generation = this.generation;
    try {
      while (this.queue.length && this.generation === generation) {
        const command = this.queue.shift();
        if (!this.pending.has(command.id)) continue;
        const bytes = new TextEncoder().encode(JSON.stringify(command)+'\n');
        if (this.kind === 'usb') await this.writer.write(bytes);
        else {
          for (let start=0; start<bytes.length; start+=20) {
            if (this.generation !== generation) return;
            await this.rx.writeValueWithResponse(bytes.slice(start,start+20));
          }
        }
      }
    } catch {
      if (this.generation === generation) this.close('disconnected');
    } finally {
      if (this.generation === generation) this.sending = false;
    }
  }

  // Reject a download if the size, offset, or checksum changes during transfer.
  async download(options, progress=()=>{}) {
    let result = '', signature, size;
    do {
      const response = await this.send('read', {...options,offset:result.length});
      if (!result) { signature = response.sum; size = response.size; }
      if (signature !== response.sum || response.offset !== result.length || size > 48000 ||
          (!response.text && result.length<size)) throw new Error('bad_file');
      result += response.text;
      progress(result.length, size);
    } while (result.length < size);
    if (result.length !== size || checksum(result) !== signature) throw new Error('bad_file');
    return result;
  }

  // Upload chunks in order. Commit only after the device accepts the final offset.
  async restore(data, progress) {
    const text = JSON.stringify(data);
    if (text.length > 48000 || !/^[\x20-\x7e]+$/.test(text)) throw new Error('bad_file');
    await this.send('begin',{size:text.length,sum:checksum(text)});
    try {
      for (let offset=0;offset<text.length;offset+=192) {
        const part = text.slice(offset,offset+192);
        const reply = await this.send('write',{offset,text:part});
        if (reply.offset !== offset+part.length) throw new Error('bad_offset');
        progress(reply.offset,text.length);
      }
      await this.send('restore');
    } catch (error) {
      if (error.message !== 'cancelled') await this.send('cancel').catch(()=>{});
      throw error;
    }
  }
}
