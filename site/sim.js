// Maze Voice core for the browser: the same rules as the Python package
// ros2_ws/src/maze_voice/maze_voice (commands.py, maze.py, controller.py, sim.py).
// tests/test_parity.py runs this file in Node and checks it against Python.
(function (root) {
  "use strict";

  // ---------- commands.py ----------
  const NUMBER_WORDS = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9,
    to: 2, too: 2, for: 4, won: 1 };
  const SYNONYMS = { forward: "forward", forwards: "forward", ahead: "forward", go: "forward",
    back: "back", backward: "back", backwards: "back", reverse: "back",
    left: "left", right: "right", stop: "stop", halt: "stop", wait: "stop", home: "home" };
  const MAX_CELLS = 9;

  function label(cmd) {
    if (cmd.kind === "forward" || cmd.kind === "back") return cmd.kind + " " + cmd.amount;
    if ((cmd.kind === "left" || cmd.kind === "right") && cmd.amount !== 1) return cmd.kind + " x" + cmd.amount;
    return cmd.kind;
  }

  function numberOf(word) {
    if (/^\d+$/.test(word)) { const n = parseInt(word, 10); return n >= 1 && n <= MAX_CELLS ? n : null; }
    return Object.prototype.hasOwnProperty.call(NUMBER_WORDS, word) ? NUMBER_WORDS[word] : null;
  }

  function parse(text) {
    const words = text.toLowerCase().split(/\s+/).map(w => w.replace(/^[.,!?;:]+|[.,!?;:]+$/g, "")).filter(w => w);
    for (let i = 0; i < words.length; i++) {
      const w = words[i];
      if (!Object.prototype.hasOwnProperty.call(SYNONYMS, w)) continue;
      let kind = SYNONYMS[w];
      if (w === "go") {
        const nxt = words[i + 1];
        if (nxt !== undefined && Object.prototype.hasOwnProperty.call(SYNONYMS, nxt) && nxt !== "go") continue;
        kind = "forward";
      }
      let amount = 1;
      if (kind === "forward" || kind === "back" || kind === "left" || kind === "right") {
        for (const nxt of words.slice(i + 1, i + 3)) {
          const n = numberOf(nxt);
          if (n !== null) { amount = n; break; }
        }
        if (kind === "left" || kind === "right") amount = Math.min(amount, 3);
      }
      return { kind, amount };
    }
    return null;
  }

  // ---------- maze.py ----------
  const CELL = 0.5;
  const MAZE_TEXT = [
    "#########",
    "#S..#...#",
    "###.#.#.#",
    "#...#.#.#",
    "#.###.#.#",
    "#...#.#.#",
    "#.#.#.#.#",
    "#.#...#G#",
    "#########",
  ].join("\n");

  class Maze {
    constructor(text = MAZE_TEXT, cell = CELL) {
      const rows = text.split("\n").filter(r => r.trim());
      const width = Math.max(...rows.map(r => r.length));
      this.grid = rows.map(r => r.padEnd(width, "#"));
      this.rows = this.grid.length;
      this.cols = width;
      this.cell = cell;
      this.start = this.find("S");
      this.goal = this.find("G");
    }
    find(ch) {
      for (let r = 0; r < this.rows; r++) { const c = this.grid[r].indexOf(ch); if (c >= 0) return [r, c]; }
      throw new Error("no " + ch);
    }
    isWall(r, c) {
      if (r < 0 || c < 0 || r >= this.rows || c >= this.cols) return true;
      return this.grid[r][c] === "#";
    }
    cellCenter(r, c) { return [c * this.cell + this.cell / 2, (this.rows - 1 - r) * this.cell + this.cell / 2]; }
    cellOf(x, y) { return [this.rows - 1 - Math.floor(y / this.cell), Math.floor(x / this.cell)]; }
    circleHitsWall(x, y, radius) {
      const [r0, c0] = this.cellOf(x, y);
      for (let r = r0 - 1; r < r0 + 2; r++) for (let c = c0 - 1; c < c0 + 2; c++) {
        if (!this.isWall(r, c)) continue;
        const x0 = c * this.cell, y0 = (this.rows - 1 - r) * this.cell;
        const nx = Math.min(Math.max(x, x0), x0 + this.cell);
        const ny = Math.min(Math.max(y, y0), y0 + this.cell);
        if ((x - nx) ** 2 + (y - ny) ** 2 < radius * radius) return true;
      }
      return false;
    }
    ray(x, y, theta, maxRange = 3.0, step = 0.005) {
      const dx = Math.cos(theta), dy = Math.sin(theta);
      const n = Math.trunc(maxRange / step);
      for (let i = 1; i <= n; i++) {
        const d = i * step;
        const [r, c] = this.cellOf(x + dx * d, y + dy * d);
        if (this.isWall(r, c)) return d;
      }
      return maxRange;
    }
    shortestPath(a, b) {
      const key = p => p[0] + "," + p[1];
      const prev = new Map([[key(a), null]]);
      const q = [a];
      while (q.length) {
        const cur = q.shift();
        if (cur[0] === b[0] && cur[1] === b[1]) break;
        const [r, c] = cur;
        for (const nb of [[r - 1, c], [r, c + 1], [r + 1, c], [r, c - 1]]) {
          if (!prev.has(key(nb)) && !this.isWall(nb[0], nb[1])) { prev.set(key(nb), cur); q.push(nb); }
        }
      }
      if (!prev.has(key(b))) return null;
      const path = [b];
      while (key(path[path.length - 1]) !== key(a)) path.push(prev.get(key(path[path.length - 1])));
      return path.reverse();
    }
  }

  // ---------- controller.py ----------
  function wrap(a) {
    while (a <= -Math.PI) a += 2 * Math.PI;
    while (a > Math.PI) a -= 2 * Math.PI;
    return a;
  }
  function headingIndex(theta) { return ((Math.round(wrap(theta) / (Math.PI / 2)) % 4) + 4) % 4; }

  function planHome(maze, cell, heading, target) {
    target = target || maze.start;
    const path = maze.shortestPath(cell, target);
    if (!path || path.length < 2) return [];
    const deltas = { "0,1": 0, "-1,0": 1, "0,-1": 2, "1,0": 3 };
    const cmds = [];
    let h = heading, i = 0;
    while (i < path.length - 1) {
      const step = [path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]];
      const want = deltas[step.join(",")];
      let n = 1;
      while (i + n < path.length - 1) {
        const nxt = [path[i + n + 1][0] - path[i + n][0], path[i + n + 1][1] - path[i + n][1]];
        if (nxt[0] !== step[0] || nxt[1] !== step[1]) break;
        n++;
      }
      const turn = ((want - h) % 4 + 4) % 4;
      if (turn === 1) cmds.push({ kind: "left", amount: 1 });
      else if (turn === 3) cmds.push({ kind: "right", amount: 1 });
      else if (turn === 2) cmds.push({ kind: "left", amount: 2 });
      cmds.push({ kind: "forward", amount: n });
      h = want;
      i += n;
    }
    return cmds;
  }

  class Driver {
    constructor(maze, cell = CELL, vmax = 0.3, wmax = 1.2, stopDistance = 0.2) {
      Object.assign(this, { maze, cell, vmax, wmax, stopDistance });
      this.queue = [];
      this.active = null;
      this.events = [];
    }
    push(cmd) {
      if (cmd.kind === "stop") {
        this.queue = [];
        if (this.active) this.events.push(["stopped", label(this.active.cmd)]);
        this.active = null;
        return;
      }
      this.queue.push(cmd);
    }
    busy() { return this.active !== null || this.queue.length > 0; }
    takeEvents() { const e = this.events; this.events = []; return e; }
    activate(pose) {
      const [x, y, th] = pose;
      while (this.queue.length) {
        const cmd = this.queue.shift();
        if (cmd.kind === "home") {
          if (!this.maze) { this.events.push(["ignored", "home (no map)"]); continue; }
          const plan = planHome(this.maze, this.maze.cellOf(x, y), headingIndex(th));
          this.events.push(["planned", plan.length ? "home: " + plan.map(label).join(", ") : "home: already there"]);
          this.queue.unshift(...plan);
          continue;
        }
        const base = headingIndex(th) * Math.PI / 2;
        if (cmd.kind === "left" || cmd.kind === "right") {
          const sign = cmd.kind === "left" ? 1 : -1;
          this.active = { cmd, heading: wrap(base + sign * cmd.amount * Math.PI / 2) };
        } else {
          const sign = cmd.kind === "forward" ? 1 : -1;
          this.active = { cmd, heading: wrap(base), start: [x, y], dist: cmd.amount * this.cell, sign };
        }
        this.events.push(["started", label(cmd)]);
        return;
      }
    }
    update(pose, front, back) {
      if (this.active === null) {
        this.activate(pose);
        if (this.active === null) return [0, 0];
      }
      const [x, y, th] = pose;
      const a = this.active;
      const err = wrap(a.heading - th);
      if (a.cmd.kind === "left" || a.cmd.kind === "right") {
        if (Math.abs(err) < 0.003) { this.finish("done"); return [0, 0]; }
        let w = Math.max(-this.wmax, Math.min(this.wmax, 3.0 * err));
        if (Math.abs(w) < 0.15) w = Math.sign(err) * 0.15;
        return [0, w];
      }
      const hx = Math.cos(a.heading), hy = Math.sin(a.heading);
      const travelled = ((x - a.start[0]) * hx + (y - a.start[1]) * hy) * a.sign;
      const remaining = a.dist - travelled;
      if (remaining < 0.002) { this.finish("done"); return [0, 0]; }
      const ahead = a.sign > 0 ? front : back;
      if (ahead < this.stopDistance) { this.finish("blocked"); this.queue = []; return [0, 0]; }
      const v = Math.max(0.05, Math.min(this.vmax, 1.5 * remaining)) * a.sign;
      const w = Math.max(-this.wmax, Math.min(this.wmax, 2.0 * err));
      return [v, w];
    }
    finish(how) { this.events.push([how, label(this.active.cmd)]); this.active = null; }
  }

  // ---------- sim.py ----------
  const DT = 0.05, RADIUS = 0.15;

  class SimRobot {
    constructor(maze, heading = 0) {
      this.maze = maze;
      [this.x, this.y] = maze.cellCenter(maze.start[0], maze.start[1]);
      this.th = heading;
      this.bumps = 0;
    }
    get pose() { return [this.x, this.y, this.th]; }
    sense() {
      const m = this.maze;
      return [m.ray(this.x, this.y, this.th), m.ray(this.x, this.y, this.th + Math.PI),
        m.ray(this.x, this.y, this.th + Math.PI / 2), m.ray(this.x, this.y, this.th - Math.PI / 2)];
    }
    step(v, w, dt = DT) {
      const nx = this.x + v * Math.cos(this.th) * dt, ny = this.y + v * Math.sin(this.th) * dt;
      if (this.maze.circleHitsWall(nx, ny, RADIUS)) this.bumps++;
      else { this.x = nx; this.y = ny; }
      this.th = Math.atan2(Math.sin(this.th + w * dt), Math.cos(this.th + w * dt));
    }
  }

  function run(commands, maze, maxSeconds = 300) {
    maze = maze || new Maze();
    const robot = new SimRobot(maze), driver = new Driver(maze);
    commands.forEach(c => driver.push(c));
    const events = [];
    let t = 0, ticks = 0;
    while (driver.busy() && t < maxSeconds) {
      const [front, back] = robot.sense();
      const [v, w] = driver.update(robot.pose, front, back);
      for (const [kind, lab] of driver.takeEvents()) events.push({ t: Math.round(t * 100) / 100, event: kind, command: lab });
      robot.step(v, w);
      t += DT;
      ticks++;
    }
    for (const [kind, lab] of driver.takeEvents()) events.push({ t: Math.round(t * 100) / 100, event: kind, command: lab });
    const endCell = maze.cellOf(robot.x, robot.y);
    return { events, ticks, endPose: [robot.x, robot.y, robot.th], endCell,
      reachedGoal: endCell[0] === maze.goal[0] && endCell[1] === maze.goal[1], bumps: robot.bumps };
  }

  const api = { parse, label, Maze, MAZE_TEXT, CELL, Driver, SimRobot, run, planHome, wrap, headingIndex, DT, RADIUS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.MazeVoice = api;
})(typeof window !== "undefined" ? window : globalThis);
