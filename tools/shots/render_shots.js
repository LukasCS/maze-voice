// Renders shots 1 to 3 in shots/ at 1280x800 by running the page's own code
// (site/sim.js and site/draw.js) in Node with @napi-rs/canvas. No browser is used,
// so the HTML text box and buttons under the canvas are not in these pictures.
"use strict";
const fs = require("fs");
const path = require("path");
const { createCanvas, GlobalFonts } = require("@napi-rs/canvas");
const ROOT = path.resolve(__dirname, "..", "..");
const MV = require(path.join(ROOT, "site", "sim.js"));
const { drawScene } = require(path.join(ROOT, "site", "draw.js"));
const W = 1280, H = 800, OUT = path.join(ROOT, "shots");

for (const f of ["Inter-Regular.otf", "Inter-SemiBold.otf", "Inter-Bold.otf", "Inter-Medium.otf"]) {
  const p = path.join("/usr/share/fonts/opentype/inter", f);
  if (fs.existsSync(p)) GlobalFonts.registerFromPath(p, "Inter");
}
const FONT = GlobalFonts.has("Inter") ? "Inter" : "sans-serif";

function save(name, state) {
  const c = createCanvas(W, H);
  drawScene(c.getContext("2d"), W, H, Object.assign({ font: FONT, title: "Maze Voice" }, state));
  fs.writeFileSync(path.join(OUT, name), c.toBuffer("image/png"));
  console.log("wrote shots/" + name);
}

// Drive the browser simulator the way app.js does, with typed phrases.
function live(phrases, extraTicks = 0) {
  const maze = new MV.Maze(), robot = new MV.SimRobot(maze), driver = new MV.Driver(maze);
  const trail = [[robot.x, robot.y]], heard = [];
  let status = "Ready. Try “forward two”, “turn right” or “go home”.";
  const tick = () => {
    const [front, back] = robot.sense();
    const [v, w] = driver.update(robot.pose, front, back);
    for (const [kind, lab] of driver.takeEvents()) {
      if (kind === "blocked") status = "Wall ahead: stopped during " + lab + ".";
      if (kind === "planned") status = "Planned " + lab;
    }
    robot.step(v, w);
    trail.push([robot.x, robot.y]);
  };
  for (const p of phrases) {
    const cmd = MV.parse(p);
    heard.forEach(h => (h.current = false));
    heard.push({ text: p, cmd: cmd ? MV.label(cmd) : "not understood", ok: !!cmd, current: true });
    if (cmd) { driver.push(cmd); status = "Typed: " + MV.label(cmd); }
    let n = 0;
    while (driver.busy() && n++ < 4000) tick();
  }
  for (let i = 0; i < extraTicks; i++) tick();
  return { maze, pose: robot.pose, rays: robot.sense(), trail, heard, status };
}

const liveSub = "Live in this tab: the same controller code as the ROS 2 node, driving a 2D simulated robot.";
save("1-live-start.png", Object.assign(live([]), { subtitle: liveSub }));
save("2-live-typed-commands.png", Object.assign(
  live(["forward two", "turn right", "forward two", "turn right", "forward two", "left"]), { subtitle: liveSub }));
save("3-live-wall-ahead.png", Object.assign(live(["forward five"]), { subtitle: liveSub }));

// Shots 4 and 5 (the recorded Gazebo run on site/gazebo.html) are taken in a real browser by
// tools/shots/browser_shots.js, so they also show the page's text and controls.
