// Live demo: type or say a command, the robot drives in real time in this tab.
(function () {
  "use strict";
  const MV = window.MazeVoice, canvas = document.getElementById("scene"), ctx = canvas.getContext("2d");
  const input = document.getElementById("command"), micBtn = document.getElementById("mic");
  const micNote = document.getElementById("mic-note");
  let maze, robot, driver, trail, heard, status, acc = 0, last = null;

  function reset() {
    maze = new MV.Maze();
    robot = new MV.SimRobot(maze);
    driver = new MV.Driver(maze);
    trail = [[robot.x, robot.y]];
    heard = [];
    status = "Ready. Try “forward two”, “turn right” or “go home”.";
  }

  function give(text, source) {
    const cmd = MV.parse(text);
    heard.forEach(h => (h.current = false));
    heard.push({ text, cmd: cmd ? MV.label(cmd) : "not understood", ok: !!cmd, current: true });
    if (heard.length > 40) heard.shift();
    if (!cmd) { status = "Not understood (" + source + ")."; return; }
    driver.push(cmd);
    status = (source === "voice" ? "Heard: " : "Typed: ") + MV.label(cmd);
  }

  function frame(now) {
    if (last === null) last = now;
    acc += Math.min(0.25, (now - last) / 1000);
    last = now;
    while (acc >= MV.DT) {
      const [front, back] = robot.sense();
      const [v, w] = driver.update(robot.pose, front, back);
      for (const [kind, lab] of driver.takeEvents()) {
        if (kind === "blocked") status = "Wall ahead: stopped during " + lab + ".";
        else if (kind === "planned") status = "Planned " + lab;
        else if (kind === "stopped") status = "Stopped.";
      }
      robot.step(v, w);
      const p = trail[trail.length - 1];
      if (Math.hypot(robot.x - p[0], robot.y - p[1]) > 0.01) trail.push([robot.x, robot.y]);
      acc -= MV.DT;
    }
    const cell = maze.cellOf(robot.x, robot.y);
    if (cell[0] === maze.goal[0] && cell[1] === maze.goal[1] && !driver.busy()) status = "Goal reached.";
    MazeDraw.drawScene(ctx, canvas.width, canvas.height, {
      maze, pose: robot.pose, rays: robot.sense(), trail, heard, status,
      title: "Maze Voice",
      subtitle: "Live in this tab: the same controller code as the ROS 2 node, driving a 2D simulated robot.",
    });
    requestAnimationFrame(frame);
  }

  document.getElementById("command-form").addEventListener("submit", e => {
    e.preventDefault();
    if (input.value.trim()) give(input.value.trim(), "typed");
    input.value = "";
  });
  document.querySelectorAll("[data-say]").forEach(b => b.addEventListener("click", () => give(b.dataset.say, "typed")));
  document.getElementById("reset").addEventListener("click", reset);

  // Web Speech API: Chrome and Edge send the audio to their speech service; Safari
  // uses Apple's; Firefox has no SpeechRecognition. Typed commands always work.
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    micBtn.disabled = true;
    micNote.textContent = "This browser has no speech recognition. Typed commands work everywhere.";
  } else {
    const rec = new SR();
    rec.lang = "en-US"; rec.interimResults = false; rec.maxAlternatives = 3; rec.continuous = true;
    let listening = false;
    rec.onresult = e => {
      const res = e.results[e.results.length - 1];
      let pick = res[0].transcript;
      for (let i = 0; i < res.length; i++) if (MV.parse(res[i].transcript)) { pick = res[i].transcript; break; }
      give(pick.trim(), "voice");
    };
    rec.onend = () => { if (listening) rec.start(); };
    rec.onerror = e => { micNote.textContent = "Microphone: " + e.error; };
    micBtn.addEventListener("click", () => {
      listening = !listening;
      if (listening) { rec.start(); micBtn.textContent = "Stop listening"; micNote.textContent = "Listening. Say a command."; }
      else { rec.stop(); micBtn.textContent = "Speak commands"; micNote.textContent = ""; }
    });
  }

  reset();
  requestAnimationFrame(frame);
})();
