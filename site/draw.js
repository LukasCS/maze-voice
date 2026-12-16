// Draws the maze, the robot and the side panel on a 2D canvas.
// Used by index.html, replay.html and tools/render_shots.js (the screenshots).
(function (root) {
  "use strict";
  const C = {
    bg: "#0f172a", floor: "#f1f5f9", wall: "#334155", grid: "#e2e8f0", start: "#bfdbfe",
    goal: "#86efac", trail: "#2563eb", robot: "#1d4ed8", nose: "#f8fafc", ray: "rgba(234,88,12,0.75)",
    panel: "#111827", text: "#f8fafc", muted: "#94a3b8", ok: "#4ade80", bad: "#f87171", accent: "#fbbf24",
  };

  function drawScene(ctx, W, H, s) {
    const font = s.font || "Inter, system-ui, sans-serif";
    const panelW = Math.round(W * 0.31);
    ctx.fillStyle = C.bg;
    ctx.fillRect(0, 0, W, H);

    // ---- maze ----
    const m = s.maze, pad = 28;
    const areaW = W - panelW - pad * 2, areaH = H - pad * 2;
    const px = Math.floor(Math.min(areaW / m.cols, areaH / m.rows));
    const ox = pad + Math.floor((areaW - px * m.cols) / 2), oy = pad + Math.floor((areaH - px * m.rows) / 2);
    const toScreen = (x, y) => [ox + (x / m.cell) * px, oy + (m.rows - y / m.cell) * px];
    for (let r = 0; r < m.rows; r++) for (let c = 0; c < m.cols; c++) {
      const ch = m.grid[r][c];
      ctx.fillStyle = ch === "#" ? C.wall : ch === "S" ? C.start : ch === "G" ? C.goal : C.floor;
      ctx.fillRect(ox + c * px, oy + r * px, px, px);
      if (ch !== "#") { ctx.strokeStyle = C.grid; ctx.lineWidth = 1; ctx.strokeRect(ox + c * px + 0.5, oy + r * px + 0.5, px - 1, px - 1); }
    }
    ctx.fillStyle = "#1e3a8a";
    ctx.font = `600 ${Math.round(px * 0.28)}px ${font}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("START", ox + (m.start[1] + 0.5) * px, oy + (m.start[0] + 0.5) * px);
    ctx.fillStyle = "#14532d";
    ctx.fillText("GOAL", ox + (m.goal[1] + 0.5) * px, oy + (m.goal[0] + 0.5) * px);

    // ---- trail ----
    if (s.trail && s.trail.length > 1) {
      ctx.strokeStyle = C.trail; ctx.lineWidth = Math.max(2, px * 0.05); ctx.lineJoin = "round";
      ctx.beginPath();
      s.trail.forEach((p, i) => { const [X, Y] = toScreen(p[0], p[1]); if (i) ctx.lineTo(X, Y); else ctx.moveTo(X, Y); });
      ctx.stroke();
    }

    // ---- robot and its distance rays ----
    if (s.pose) {
      const [x, y, th] = s.pose;
      const [X, Y] = toScreen(x, y);
      if (s.rays) {
        const angles = [0, Math.PI, Math.PI / 2, -Math.PI / 2];
        ctx.strokeStyle = C.ray; ctx.lineWidth = 2; ctx.setLineDash([6, 5]);
        s.rays.forEach((d, i) => {
          const a = th + angles[i];
          const [EX, EY] = toScreen(x + Math.cos(a) * d, y + Math.sin(a) * d);
          ctx.beginPath(); ctx.moveTo(X, Y); ctx.lineTo(EX, EY); ctx.stroke();
        });
        ctx.setLineDash([]);
      }
      const rr = (0.15 / m.cell) * px;
      ctx.fillStyle = C.robot;
      ctx.beginPath(); ctx.arc(X, Y, rr, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = C.nose; ctx.lineWidth = Math.max(3, rr * 0.25);
      ctx.beginPath(); ctx.moveTo(X, Y); ctx.lineTo(X + Math.cos(th) * rr * 0.9, Y - Math.sin(th) * rr * 0.9); ctx.stroke();
    }

    // ---- side panel ----
    const x0 = W - panelW;
    ctx.fillStyle = C.panel;
    ctx.fillRect(x0, 0, panelW, H);
    ctx.textAlign = "left"; ctx.textBaseline = "alphabetic";
    let ty = 52;
    ctx.fillStyle = C.text; ctx.font = `700 30px ${font}`;
    ctx.fillText(s.title || "Maze Voice", x0 + 28, ty);
    ty += 30;
    ctx.fillStyle = C.muted; ctx.font = `400 16px ${font}`;
    for (const line of wrapText(ctx, s.subtitle || "", panelW - 56)) { ctx.fillText(line, x0 + 28, ty); ty += 22; }
    if (s.banner) {
      ty += 8;
      ctx.fillStyle = "rgba(251,191,36,0.12)";
      const lines = wrapText(ctx, s.banner, panelW - 76);
      ctx.fillRect(x0 + 20, ty - 4, panelW - 40, lines.length * 21 + 20);
      ctx.fillStyle = C.accent; ctx.font = `500 15px ${font}`;
      ty += 18;
      for (const line of lines) { ctx.fillText(line, x0 + 36, ty); ty += 21; }
      ty += 6;
    }
    ty += 18;
    ctx.fillStyle = C.accent; ctx.font = `600 18px ${font}`;
    for (const line of wrapText(ctx, s.status || "", panelW - 56)) { ctx.fillText(line, x0 + 28, ty); ty += 24; }
    ty += 14;
    ctx.fillStyle = C.muted; ctx.font = `600 13px ${font}`;
    ctx.fillText("HEARD", x0 + 28, ty);
    ty += 26;
    const heard = (s.heard || []).slice(-Math.max(1, Math.floor((H - ty - 20) / 30)));
    for (const h of heard) {
      ctx.fillStyle = h.ok ? C.ok : C.bad; ctx.font = `600 18px ${font}`;
      ctx.fillText(h.ok ? "✓" : "?", x0 + 28, ty);
      ctx.fillStyle = h.current ? C.text : C.muted; ctx.font = `${h.current ? 600 : 400} 18px ${font}`;
      let t = "“" + h.text + "”" + (h.cmd ? "  → " + h.cmd : "");
      while (ctx.measureText(t).width > panelW - 80 && t.length > 4) t = t.slice(0, -2);
      ctx.fillText(t, x0 + 54, ty);
      ty += 30;
    }
  }

  function wrapText(ctx, text, width) {
    const out = [];
    let line = "";
    for (const w of text.split(" ")) {
      const t = line ? line + " " + w : w;
      if (ctx.measureText(t).width > width && line) { out.push(line); line = w; } else line = t;
    }
    if (line) out.push(line);
    return out;
  }

  const api = { drawScene };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.MazeDraw = api;
})(typeof window !== "undefined" ? window : globalThis);
