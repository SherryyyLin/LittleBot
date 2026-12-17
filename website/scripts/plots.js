const clamp = value => Math.max(-1, Math.min(value, 1));
// A 16-cell axis has eight steps below center and seven above it.
const unpack = value => (value-80)/(value < 80 ? 80 : 70);
export function decodePath(packed) {
  if (packed.length % 4 || /[^a-f0-9]/i.test(packed)) throw new Error('bad_file');
  const result = [];
  for (let offset=0; offset<packed.length; offset+=4) {
    const pair = parseInt(packed.slice(offset,offset+4), 16);
    result.push([unpack(pair>>8), unpack(pair&255)]);
  }
  return result;
}

function stroke(context, points, color, weight) {
  context.lineWidth = weight;
  context.strokeStyle = color;
  context.beginPath();
  for (const [left,top] of points) context.lineTo(left,top);
  context.stroke();
}

function spot(context, [left,top], color, radius) {
  context.fillStyle = color;
  context.beginPath();
  context.arc(left,top,radius,0,2*Math.PI);
  context.fill();
}

class Board {
  constructor(id) {
    this.node = document.getElementById(id);
    this.memory = id === 'model';
    this.context = this.node.getContext('2d');
  }

  // Cache the grid until the canvas size, resolution, or grid spacing changes.
  grid(steps) {
    const canvas = this.node;
    const width = canvas.clientWidth, height = canvas.clientHeight;
    const scale = Math.min(window.devicePixelRatio || 1, 3);
    if (this.width===width && this.height===height && this.steps===steps && this.scale===scale) {
      this.context.clearRect(0,0,width,height);
      this.context.drawImage(this.bg, 0,0,width,height);
      return;
    }
    this.width = width;
    this.height = height;
    this.scale = scale;
    this.steps = steps;
    this.bg = document.createElement('canvas');
    this.bg.width = canvas.width = Math.round(width*scale);
    this.bg.height = canvas.height = Math.round(height*scale);
    this.size = Math.max(1, Math.min(width,height)/2-16);
    this.context.scale(scale,scale);
    this.context.lineCap = this.context.lineJoin = 'round';
    const context = this.bg.getContext('2d');
    context.scale(scale,scale);
    context.translate(width/2, height/2);
    const cell = this.size*2/steps;
    const tint = this.memory ? '#daeae9' : '#e0e6f7';
    for (let index=-steps/2;index<=steps/2;index++) {
      const line = index*cell;
      stroke(context, [[line,-this.size],[line,this.size]],tint,1);
      stroke(context, [[-this.size,line],[this.size,line]],tint,1);
    }
    for (let column=-Math.ceil(width/(2*cell));column<=Math.ceil(width/(2*cell));column++) {
      if (Math.abs(column)<=steps/2) continue;
      for (let row=-steps/2;row<=steps/2;row++) {
        spot(context, [column*cell,row*cell], this.memory?'#d9eaea':'#dae1f6',1);
      }
    }
    if (!this.memory) {
      context.setLineDash([3,4]);
      stroke(context,[[-this.size-10,0],[this.size+10,0]],'#a9b7ec',1.2);
      stroke(context,[[0,-this.size-10],[0,this.size+10]],'#a9b7ec',1.2);
      context.strokeStyle = '#bdc9f8';
      context.beginPath();
      context.arc(0,0,this.size*.81,0,Math.PI*2);
      context.stroke();
      context.setLineDash([]);
    }
    this.context.drawImage(this.bg, 0,0,width,height);
  }

  // Invert Y because canvas coordinates increase downward.
  toPixel([horizontal,vertical]) {
    return [this.width/2+horizontal*this.size, this.height/2-vertical*this.size];
  }

  pointer(event) {
    const bounds = this.node.getBoundingClientRect();
    const axis = value => Math.abs(value)<.04 ? 0 : clamp(value);
    return [axis((event.clientX-bounds.left-bounds.width/2)/this.size),
            axis((bounds.top+bounds.height/2-event.clientY)/this.size)];
  }

  trace(points, color, radius, cursor) {
    const context = this.context;
    const pixels = points.map(point => this.toPixel(point));
    if (pixels.length > 1) stroke(context, pixels, color, 3.5);
    if (cursor) {
      const position = this.toPixel(cursor);
      spot(context,position,color+'22',radius*2.1);
      spot(context,position,'#ffffff',radius+2.5);
      spot(context,position,color,radius);
    }
  }
}

export class Plots {
  constructor() {
    this.live = new Board('live');
    this.model = new Board('model');
    this.stick = [0,0];
    this.steps = 16;
    this.ink = [];
    this.path = [];
    this.compare = false;
    this.until = 0;
    this.redraw = this.redraw.bind(this);
    const observer = new ResizeObserver(this.redraw);
    observer.observe(this.live.node);
    observer.observe(this.model.node);
    this.redraw();
  }

  // Update the cursor on movement, but add ink only while drawing.
  position(point, drawing) {
    const previous = this.stick;
    this.stick = point;
    if (point[0] === previous[0] && point[1] === previous[1]) return;
    if (drawing) {
      if (!this.ink.length) this.ink.push([0,0]);
      this.ink.push(point);
      if (this.ink.length > 350) this.ink.shift();
    }
    this.redraw();
  }

  clear() {
    this.ink = [];
    this.redraw();
  }

  show(points, duration=0) {
    this.path = points;
    this.duration = duration;
    this.until = performance.now()+duration;
    this.redraw();
  }

  // Draw the complete live trace and the visible fraction of the path being replayed.
  redraw() {
    cancelAnimationFrame(this.frame);
    this.live.grid(this.steps);
    this.live.trace(this.ink,'#5265e7',7.5,this.stick);
    this.model.grid(this.steps);
    if (this.compare) this.model.trace(this.ink,'#8695f580',0,null);
    const fraction = this.duration ? 1-Math.max(0,this.until-performance.now())/this.duration : 1;
    const shown = this.path.slice(0,Math.max(1,Math.ceil(this.path.length*fraction)));
    this.model.trace(shown,'#0f9f90',5.7,shown.at(-1));
    if (fraction<1) this.frame = requestAnimationFrame(this.redraw);
  }
}
