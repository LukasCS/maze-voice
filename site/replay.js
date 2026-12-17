// Plays back a recorded run: the 2D simulator log written by tools/record_run.py (site/runs/run.js, on
// replay.html) or the Gazebo log written by tools/gazebo_run.py (site/runs/gazebo_run.js, on gazebo.html).
// Nothing here is simulated again: every pose and every transcript comes from the log.
(function () {
  "use strict";
  const GAZEBO = document.body.dataset.run === "gazebo";
  const RUN = GAZEBO ? window.MAZE_VOICE_GAZEBO_RUN : window.MAZE_VOICE_RUN, MV = window.MazeVoice;
  const canvas = document.getElementById("scene"), ctx = canvas.getContext("2d");
  const playBtn = document.getElementById("play"), seek = document.getElementById("seek");
  const clock = document.getElementById("clock"), sound = document.getElementById("sound");
  const maze = new MV.Maze(RUN.maze_text, RUN.cell);
  const traj = RUN.trajectory;
  document.getElementById("banner").textContent = RUN.banner;
  document.getElementById("details").textContent =
    `Recorded ${RUN.recorded_at} with ${RUN.speech_engine}. ${RUN.utterances.length} spoken commands, ` +
    `${RUN.utterances.filter(u => u.correct).length} transcribed as intended. ` +
    `Robot ${RUN.result.reached_goal ? "reached" : "did not reach"} the goal after ${RUN.result.seconds} simulated seconds, ` +
    (GAZEBO ? `closest lidar distance to a wall ${RUN.result.closest_wall_m} m.` : `${RUN.result.bumps} wall bumps.`);
  seek.max = traj.length - 1;
  let i = 0, playing = false, last = null, acc = 0;
  const audio = {};
  RUN.utterances.forEach(u => { if (u.audio) { audio[u.audio] = new Audio("runs/" + u.audio); } });

  function heardAt(t) {
    return RUN.utterances.filter(u => u.t <= t).map((u, k, arr) => ({
      text: u.heard || "(nothing)", cmd: u.command || "not understood", ok: !!u.command, current: k === arr.length - 1,
    }));
  }

  function draw() {
    const p = traj[i];
    const trail = traj.slice(0, i + 1).filter((_, k) => k % 3 === 0).map(q => [q.x, q.y]);
    const heard = heardAt(p.t);
    const cur = heard.length ? heard[heard.length - 1] : null;
    MazeDraw.drawScene(ctx, canvas.width, canvas.height, {
      maze, pose: [p.x, p.y, p.th], rays: p.rays, trail, heard,
      title: "Maze Voice",
      subtitle: GAZEBO ? "Recorded Gazebo run, played back from its log." : "Recorded run, played back from its log.",
      banner: RUN.short_banner,
      status: i === traj.length - 1 ? (RUN.result.reached_goal ? "Goal reached." : "Run ended.") : cur ? "Driving: " + cur.cmd : "Starting",
    });
    clock.textContent = p.t.toFixed(1) + " s / " + traj[traj.length - 1].t.toFixed(1) + " s";
    seek.value = i;
  }

  function frame(now) {
    if (!playing) return;
    if (last === null) last = now;
    acc += (now - last) / 1000 * 4; // four times real speed
    last = now;
    const before = traj[i].t;
    // move on by recorded time, not by entry count (Gazebo's log is not exactly every 0.05 s)
    while (i < traj.length - 1 && traj[i + 1].t - before <= acc) i++;
    acc -= traj[i].t - before;
    if (sound.checked) RUN.utterances.forEach(u => {
      if (u.audio && u.t > before && u.t <= traj[i].t) { audio[u.audio].currentTime = 0; audio[u.audio].play().catch(() => {}); }
    });
    draw();
    if (i >= traj.length - 1) { playing = false; playBtn.textContent = "Play again"; return; }
    requestAnimationFrame(frame);
  }

  playBtn.addEventListener("click", () => {
    if (i >= traj.length - 1) i = 0;
    playing = !playing;
    playBtn.textContent = playing ? "Pause" : "Play";
    last = null;
    if (playing) requestAnimationFrame(frame);
  });
  seek.addEventListener("input", () => { i = +seek.value; draw(); });
  draw();
})();
