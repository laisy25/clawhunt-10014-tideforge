/* TIDEFORGE renderer — Canvas 2D, fully procedural, deterministic.
 * Every pixel is derived from the snapshot + tick + an optional interpolation
 * alpha in [0,1). No Math.random, no wall clock, no external assets.
 */
(function (global) {
  'use strict';

  const TAU = Math.PI * 2;

  function hexToRgb(hex) {
    const h = String(hex || '#000000').replace('#', '');
    const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  function rgba(hex, a) {
    const [r, g, b] = hexToRgb(hex);
    return 'rgba(' + r + ',' + g + ',' + b + ',' + a + ')';
  }
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function lerp(a, b, t) { return a + (b - a) * t; }

  function createRenderer(canvas, data, tokens) {
    const ctx = canvas.getContext('2d');
    const tile = data.grid.tile;
    const cols = data.grid.cols;
    const rows = data.grid.rows;
    const W = cols * tile;
    const H = rows * tile;
    const C = tokens.color;
    const F = tokens.font;
    const towerOrder = data.towerOrder || Object.keys(data.towers);
    const towerColor = { bolt: C.amber, frost: C.ice, mortar: C.ember, arc: C.violet };
    const tidePlots = new Set(data.map.tidePlots || []);
    const plotDefs = data.map.plots;

    /* paths in pixel space with cumulative length */
    const paths = {};
    for (const key of Object.keys(data.map.paths)) {
      const pts = data.map.paths[key].map(([x, y]) => ({ x: (x + 0.5) * tile, y: (y + 0.5) * tile }));
      const segs = [];
      let total = 0;
      for (let i = 0; i + 1 < pts.length; i += 1) {
        const a = pts[i];
        const b = pts[i + 1];
        const len = Math.hypot(b.x - a.x, b.y - a.y);
        segs.push({ x0: a.x, y0: a.y, x1: b.x, y1: b.y, start: total, len });
        total += len;
      }
      paths[key] = { pts, segs, length: total };
    }

    function posAt(path, dist) {
      const d = clamp(dist, 0, path.length);
      for (const s of path.segs) {
        if (d <= s.start + s.len) {
          const t = s.len === 0 ? 0 : (d - s.start) / s.len;
          return { x: s.x0 + (s.x1 - s.x0) * t, y: s.y0 + (s.y1 - s.y0) * t };
        }
      }
      const last = path.segs[path.segs.length - 1];
      return { x: last.x1, y: last.y1 };
    }
    function dirAt(path, dist) {
      const d = clamp(dist, 0, path.length);
      for (const s of path.segs) {
        if (d <= s.start + s.len) {
          const len = s.len || 1;
          return { x: (s.x1 - s.x0) / len, y: (s.y1 - s.y0) / len };
        }
      }
      const last = path.segs[path.segs.length - 1];
      const len = last.len || 1;
      return { x: (last.x1 - last.x0) / len, y: (last.y1 - last.y0) / len };
    }

    function roundRect(x, y, w, h, r) {
      const rr = Math.min(r, w / 2, h / 2);
      ctx.beginPath();
      ctx.moveTo(x + rr, y);
      ctx.arcTo(x + w, y, x + w, y + h, rr);
      ctx.arcTo(x + w, y + h, x, y + h, rr);
      ctx.arcTo(x, y + h, x, y, rr);
      ctx.arcTo(x, y, x + w, y, rr);
      ctx.closePath();
    }

    /* ───────────── layers ───────────── */
    function drawBackdrop(snap) {
      const g = ctx.createLinearGradient(0, 0, W, H);
      g.addColorStop(0, '#07111A');
      g.addColorStop(0.55, '#081824');
      g.addColorStop(1, '#061019');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, W, H);

      // ambient glows: forge core on the right, tide on the lower left
      let rg = ctx.createRadialGradient(930, 270, 10, 930, 270, 300);
      rg.addColorStop(0, rgba(C.ember, 0.16));
      rg.addColorStop(1, rgba(C.ember, 0));
      ctx.fillStyle = rg;
      ctx.fillRect(0, 0, W, H);
      rg = ctx.createRadialGradient(240, 470, 10, 240, 470, 340);
      rg.addColorStop(0, rgba(C.seaHi, 0.22));
      rg.addColorStop(1, rgba(C.seaHi, 0));
      ctx.fillStyle = rg;
      ctx.fillRect(0, 0, W, H);

      // grid
      ctx.save();
      ctx.strokeStyle = rgba(C.foam, 0.05);
      ctx.lineWidth = 1;
      for (let x = 0; x <= cols; x += 1) {
        ctx.beginPath(); ctx.moveTo(x * tile + 0.5, 0); ctx.lineTo(x * tile + 0.5, H); ctx.stroke();
      }
      for (let y = 0; y <= rows; y += 1) {
        ctx.beginPath(); ctx.moveTo(0, y * tile + 0.5); ctx.lineTo(W, y * tile + 0.5); ctx.stroke();
      }
      ctx.restore();

      // corner brackets
      ctx.save();
      ctx.strokeStyle = rgba(C.foam, 0.35);
      ctx.lineWidth = 2;
      const m = 10;
      const b = 22;
      [[m, m, 1, 1], [W - m, m, -1, 1], [m, H - m, 1, -1], [W - m, H - m, -1, -1]].forEach(([x, y, sx, sy]) => {
        ctx.beginPath();
        ctx.moveTo(x + sx * b, y);
        ctx.lineTo(x, y);
        ctx.lineTo(x, y + sy * b);
        ctx.stroke();
      });
      ctx.restore();

      // watermark
      ctx.save();
      ctx.font = '600 11px ' + F.mono;
      ctx.fillStyle = rgba(C.muted, 0.55);
      ctx.textAlign = 'left';
      ctx.fillText('TIDEFORGE // TIDAL DEFENSE GRID', 18, 26);
      ctx.textAlign = 'right';
      ctx.fillText('SECTOR 01 · ' + (snap.tide === 'high' ? 'HIGH TIDE' : 'LOW TIDE'), W - 18, H - 16);
      ctx.restore();
    }

    function waveY(x, baseY, amp, phase) {
      return baseY + Math.sin(x * 0.035 + phase) * amp + Math.sin(x * 0.011 + phase * 1.7) * amp * 0.5;
    }

    function drawWater(snap) {
      const tick = snap.tick;
      const high = snap.tide === 'high';
      ctx.save();
      if (high) {
        const g = ctx.createLinearGradient(0, 290, 0, H);
        g.addColorStop(0, rgba(C.seaHi, 0.10));
        g.addColorStop(0.28, rgba(C.seaHi, 0.42));
        g.addColorStop(0.75, rgba(C.sea, 0.72));
        g.addColorStop(1, rgba(C.sea, 0.88));
        ctx.fillStyle = g;
        ctx.fillRect(0, 300, W, H - 300);
        for (let k = 0; k < 7; k += 1) {
          const baseY = 318 + k * 34;
          ctx.beginPath();
          for (let x = 0; x <= W; x += 12) {
            const y = waveY(x, baseY, 4.5, tick * 0.055 + k * 0.9);
            if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
          }
          ctx.strokeStyle = rgba(C.foam, 0.12 + (k % 2) * 0.05);
          ctx.lineWidth = 1.5;
          ctx.stroke();
        }
      } else {
        const g = ctx.createLinearGradient(0, 474, 0, H);
        g.addColorStop(0, rgba(C.seaHi, 0));
        g.addColorStop(1, rgba(C.seaHi, 0.30));
        ctx.fillStyle = g;
        ctx.fillRect(0, 474, W, H - 474);
        for (let k = 0; k < 2; k += 1) {
          const baseY = 506 + k * 20;
          ctx.beginPath();
          for (let x = 0; x <= W; x += 12) {
            const y = waveY(x, baseY, 3, tick * 0.05 + k * 1.4);
            if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
          }
          ctx.strokeStyle = rgba(C.foam, 0.12);
          ctx.lineWidth = 1.4;
          ctx.stroke();
        }
      }
      ctx.restore();
    }

    function tracePath(key) {
      const pts = paths[key].pts;
      ctx.beginPath();
      ctx.moveTo(pts[0].x, pts[0].y);
      for (let i = 1; i < pts.length; i += 1) ctx.lineTo(pts[i].x, pts[i].y);
    }

    function drawPaths(snap) {
      const tick = snap.tick;
      const high = snap.tide === 'high';
      ctx.save();
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';

      // low tide: reef road (warm sand)
      tracePath('low');
      ctx.strokeStyle = rgba(C.sand, high ? 0.32 : 0.62);
      ctx.lineWidth = 42;
      ctx.stroke();
      tracePath('low');
      ctx.strokeStyle = rgba(C.sandHi, high ? 0.08 : 0.30);
      ctx.lineWidth = 26;
      ctx.stroke();
      tracePath('low');
      ctx.setLineDash([10, 12]);
      ctx.lineDashOffset = -tick * 0.6;
      ctx.strokeStyle = rgba(C.sandHi, high ? 0.26 : 0.72);
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.setLineDash([]);

      // high tide: sea channel (teal)
      tracePath('high');
      ctx.strokeStyle = rgba(C.seaHi, high ? 0.92 : 0.42);
      ctx.lineWidth = 42;
      ctx.stroke();
      tracePath('high');
      ctx.strokeStyle = rgba(C.foam, high ? 0.20 : 0.07);
      ctx.lineWidth = 24;
      ctx.stroke();
      tracePath('high');
      ctx.setLineDash([14, 12]);
      ctx.lineDashOffset = tick * 0.8;
      ctx.strokeStyle = rgba(C.foam, high ? 0.78 : 0.30);
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.setLineDash([]);

      if (high) {
        tracePath('high');
        ctx.strokeStyle = rgba(C.ice, 0.10);
        ctx.lineWidth = 54;
        ctx.stroke();
      } else {
        tracePath('low');
        ctx.strokeStyle = rgba(C.amber, 0.08);
        ctx.lineWidth = 52;
        ctx.stroke();
      }
      ctx.restore();
    }

    function plotCenter(i) {
      return { x: (plotDefs[i][0] + 0.5) * tile, y: (plotDefs[i][1] + 0.5) * tile };
    }

    function drawPlots(snap) {
      const tick = snap.tick;
      const high = snap.tide === 'high';
      const buildType = snap.selectedBuild;
      for (let i = 0; i < plotDefs.length; i += 1) {
        const [tx, ty] = plotDefs[i];
        const cx = (tx + 0.5) * tile;
        const cy = (ty + 0.5) * tile;
        const hasTower = snap.towers.some((t) => t.plot === i);
        const submerged = high && tidePlots.has(i);
        ctx.save();
        if (submerged) {
          // drowned socket: teal fill + ripple rings + '≈'
          roundRect(cx - 22, cy - 22, 44, 44, 10);
          ctx.fillStyle = rgba(C.seaHi, 0.85);
          ctx.fill();
          ctx.strokeStyle = rgba(C.foam, 0.55);
          ctx.lineWidth = 2;
          ctx.stroke();
          ctx.strokeStyle = rgba(C.foam, 0.42 + 0.12 * Math.sin(tick * 0.18 + i));
          ctx.lineWidth = 1.6;
          for (let r = 0; r < 2; r += 1) {
            ctx.beginPath();
            ctx.arc(cx, cy + 2, 7 + r * 6, Math.PI * 0.15, Math.PI * 0.85);
            ctx.stroke();
          }
          ctx.fillStyle = rgba(C.foam, 0.85);
          ctx.font = '600 12px ' + F.mono;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText('≈', cx, cy - 2);
        } else {
          roundRect(cx - 22, cy - 22, 44, 44, 10);
          ctx.fillStyle = '#0A1822';
          ctx.fill();
          if (hasTower) {
            ctx.strokeStyle = rgba(C.foam, 0.22);
            ctx.lineWidth = 1.5;
            ctx.stroke();
          } else {
            const highlight = buildType && !hasTower;
            ctx.setLineDash([6, 5]);
            ctx.lineDashOffset = -tick * 0.35;
            ctx.strokeStyle = highlight ? rgba(C.amber, 0.95) : rgba(C.amber, 0.52);
            ctx.lineWidth = highlight ? 2.4 : 1.8;
            ctx.stroke();
            ctx.setLineDash([]);
            // corner runes
            ctx.strokeStyle = rgba(C.amber, highlight ? 0.95 : 0.55);
            ctx.lineWidth = 2;
            [[-15, -15, 1, 1], [15, -15, -1, 1], [-15, 15, 1, -1], [15, 15, -1, -1]].forEach(([dx, dy, sx, sy]) => {
              ctx.beginPath();
              ctx.moveTo(cx + dx + sx * 5, cy + dy);
              ctx.lineTo(cx + dx, cy + dy);
              ctx.lineTo(cx + dx, cy + dy + sy * 5);
              ctx.stroke();
            });
            // plus mark
            ctx.strokeStyle = rgba(C.amber, highlight ? 0.9 : 0.42);
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.moveTo(cx - 5, cy); ctx.lineTo(cx + 5, cy);
            ctx.moveTo(cx, cy - 5); ctx.lineTo(cx, cy + 5);
            ctx.stroke();
            if (highlight) {
              ctx.fillStyle = rgba(C.amber, 0.08);
              roundRect(cx - 22, cy - 22, 44, 44, 10);
              ctx.fill();
            }
          }
        }
        ctx.restore();
      }
    }

    function drawSpawnGates(snap) {
      const tick = snap.tick;
      const gates = [
        { key: 'low', pos: { x: 30, y: 90 }, color: C.amber },
        { key: 'high', pos: { x: 30, y: 450 }, color: C.foam },
      ];
      ctx.save();
      for (const g of gates) {
        const active = snap.tide === g.key;
        const a = active ? 1 : 0.35;
        ctx.beginPath();
        ctx.arc(g.pos.x, g.pos.y, 20, 0, TAU);
        ctx.fillStyle = rgba(C.ink, 0.85);
        ctx.fill();
        ctx.strokeStyle = rgba(g.color, 0.35 + 0.55 * a);
        ctx.lineWidth = 2.5;
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(g.pos.x, g.pos.y, 12 + Math.sin(tick * 0.2) * 2 * (active ? 1 : 0), 0, TAU);
        ctx.strokeStyle = rgba(g.color, 0.25 + 0.5 * a);
        ctx.lineWidth = 1.5;
        ctx.stroke();
        // chevron pointing right
        ctx.beginPath();
        ctx.moveTo(g.pos.x - 4, g.pos.y - 6);
        ctx.lineTo(g.pos.x + 5, g.pos.y);
        ctx.lineTo(g.pos.x - 4, g.pos.y + 6);
        ctx.strokeStyle = rgba(g.color, 0.5 + 0.45 * a);
        ctx.lineWidth = 2.4;
        ctx.lineJoin = 'round';
        ctx.stroke();
      }
      ctx.restore();
    }

    function drawCore(snap) {
      const tick = snap.tick;
      const cx = (data.map.core[0] + 0.5) * tile;
      const cy = (data.map.core[1] + 0.5) * tile;
      const ratio = clamp(snap.lives / Math.max(1, snap.maxLives), 0, 1);
      const pulse = 0.5 + 0.5 * Math.sin(tick * 0.16);
      ctx.save();
      // outer halo
      const halo = ctx.createRadialGradient(cx, cy, 4, cx, cy, 46);
      halo.addColorStop(0, rgba(C.ember, 0.35 + 0.15 * pulse));
      halo.addColorStop(1, rgba(C.ember, 0));
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(cx, cy, 46, 0, TAU);
      ctx.fill();
      // life ring
      ctx.beginPath();
      ctx.arc(cx, cy, 27, 0, TAU);
      ctx.strokeStyle = rgba(C.ink, 0.9);
      ctx.lineWidth = 5;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(cx, cy, 27, -Math.PI / 2, -Math.PI / 2 + TAU * ratio);
      ctx.strokeStyle = ratio > 0.4 ? C.amber : C.coral;
      ctx.lineWidth = 4;
      ctx.lineCap = 'round';
      ctx.stroke();
      // forge crystal
      ctx.translate(cx, cy);
      ctx.rotate(Math.PI / 4);
      const s = 15 + pulse * 1.5;
      const grad = ctx.createLinearGradient(-s, -s, s, s);
      grad.addColorStop(0, '#FFE0A3');
      grad.addColorStop(0.5, C.amber);
      grad.addColorStop(1, C.ember);
      ctx.fillStyle = grad;
      ctx.fillRect(-s, -s, s * 2, s * 2);
      ctx.strokeStyle = rgba('#FFFFFF', 0.55);
      ctx.lineWidth = 1.5;
      ctx.strokeRect(-s, -s, s * 2, s * 2);
      ctx.rotate(-Math.PI / 4);
      ctx.beginPath();
      ctx.arc(0, 0, 5, 0, TAU);
      ctx.fillStyle = '#FFF6E0';
      ctx.fill();
      ctx.restore();
    }

    function aimAngle(snap, tower) {
      const c = plotCenter(tower.plot);
      const def = data.towers[tower.type];
      const stats = def.levels[tower.level - 1];
      let best = null;
      let bestD = Infinity;
      for (const e of snap.enemies) {
        const dx = e.x - c.x;
        const dy = e.y - c.y;
        const d2 = dx * dx + dy * dy;
        if (d2 <= stats.range * stats.range && d2 < bestD) { bestD = d2; best = e; }
      }
      if (!best) return 0;
      return Math.atan2(best.y - c.y, best.x - c.x);
    }

    function drawTowerIcon(type, level, snap, tower, cx, cy, submerged) {
      const color = towerColor[type];
      const tick = snap.tick;
      ctx.save();
      ctx.translate(cx, cy);
      if (submerged) ctx.globalAlpha = 0.38;
      // base plate
      ctx.beginPath();
      ctx.arc(0, 0, 20, 0, TAU);
      ctx.fillStyle = rgba(C.ink2, 0.96);
      ctx.fill();
      ctx.strokeStyle = rgba(color, 0.85);
      ctx.lineWidth = 2.5;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(0, 0, 20, -Math.PI / 2, -Math.PI / 2 + TAU * (level / 3));
      ctx.strokeStyle = rgba('#FFFFFF', 0.5);
      ctx.lineWidth = 1.5;
      ctx.stroke();

      if (type === 'bolt') {
        ctx.rotate(aimAngle(snap, tower));
        // ballista limbs
        ctx.strokeStyle = color;
        ctx.lineWidth = 4;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(8, -14);
        ctx.quadraticCurveTo(20, -10, 16, 0);
        ctx.quadraticCurveTo(20, 10, 8, 14);
        ctx.stroke();
        ctx.strokeStyle = rgba(C.sandHi, 0.8);
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(8, -14);
        ctx.lineTo(8, 14);
        ctx.stroke();
        // bolt shaft + tip
        ctx.strokeStyle = '#FFE9BF';
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(-4, 0);
        ctx.lineTo(24, 0);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(29, 0);
        ctx.lineTo(21, -5);
        ctx.lineTo(21, 5);
        ctx.closePath();
        ctx.fillStyle = '#FFE9BF';
        ctx.fill();
        ctx.beginPath();
        ctx.arc(0, 0, 8, 0, TAU);
        ctx.fillStyle = color;
        ctx.fill();
      } else if (type === 'frost') {
        const wob = Math.sin(tick * 0.12) * 0.08;
        ctx.rotate(wob);
        // snow arms
        ctx.strokeStyle = rgba(C.ice, 0.85);
        ctx.lineWidth = 2;
        for (let k = 0; k < 6; k += 1) {
          const a = (k / 6) * TAU;
          ctx.beginPath();
          ctx.moveTo(Math.cos(a) * 7, Math.sin(a) * 7);
          ctx.lineTo(Math.cos(a) * 19, Math.sin(a) * 19);
          ctx.stroke();
          ctx.beginPath();
          ctx.moveTo(Math.cos(a) * 13, Math.sin(a) * 13);
          ctx.lineTo(Math.cos(a + 0.5) * 17, Math.sin(a + 0.5) * 17);
          ctx.moveTo(Math.cos(a) * 13, Math.sin(a) * 13);
          ctx.lineTo(Math.cos(a - 0.5) * 17, Math.sin(a - 0.5) * 17);
          ctx.stroke();
        }
        // crystal spire
        const g = ctx.createLinearGradient(-10, -16, 10, 16);
        g.addColorStop(0, '#E8FCFF');
        g.addColorStop(0.5, C.ice);
        g.addColorStop(1, '#2E9FB8');
        ctx.beginPath();
        ctx.moveTo(0, -18);
        ctx.lineTo(10, 0);
        ctx.lineTo(0, 18);
        ctx.lineTo(-10, 0);
        ctx.closePath();
        ctx.fillStyle = g;
        ctx.fill();
        ctx.strokeStyle = rgba('#FFFFFF', 0.65);
        ctx.lineWidth = 1.2;
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(0, 0, 6.5, 0, TAU);
        ctx.fillStyle = C.ice;
        ctx.fill();
        ctx.beginPath();
        ctx.arc(-1.6, -1.6, 1.8, 0, TAU);
        ctx.fillStyle = 'rgba(255,255,255,0.9)';
        ctx.fill();
      } else if (type === 'mortar') {
        const a = aimAngle(snap, tower);
        ctx.rotate(a);
        // barrel
        ctx.fillStyle = '#2A1A12';
        roundRect(-2, -9, 24, 18, 7);
        ctx.fill();
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.4;
        ctx.stroke();
        // muzzle glow
        ctx.beginPath();
        ctx.arc(22, 0, 5, 0, TAU);
        ctx.fillStyle = '#1A0E09';
        ctx.fill();
        ctx.strokeStyle = rgba(C.amber, 0.8);
        ctx.lineWidth = 1.6;
        ctx.stroke();
        // body
        const g = ctx.createRadialGradient(-3, -3, 2, 0, 0, 13);
        g.addColorStop(0, '#FFC98F');
        g.addColorStop(0.55, C.ember);
        g.addColorStop(1, '#8A3418');
        ctx.beginPath();
        ctx.arc(0, 0, 12.5, 0, TAU);
        ctx.fillStyle = g;
        ctx.fill();
        ctx.strokeStyle = rgba('#FFD9B0', 0.6);
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(0, 0, 7.5, 0, TAU);
        ctx.fillStyle = C.ember;
        ctx.fill();
      } else if (type === 'arc') {
        const flick = Math.sin(tick * 0.5) * 0.15 + 1;
        // coil rings
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        for (let k = 0; k < 3; k += 1) {
          const ry = 4 + k * 5;
          ctx.beginPath();
          ctx.ellipse(0, -2 + k * 5, 12 - k * 2, 4, 0, 0, TAU);
          ctx.stroke();
        }
        // rod
        ctx.strokeStyle = rgba(C.violet, 0.9);
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(0, -17);
        ctx.lineTo(0, 10);
        ctx.stroke();
        // orb
        const g = ctx.createRadialGradient(0, -17, 1, 0, -17, 8 * flick);
        g.addColorStop(0, '#FFFFFF');
        g.addColorStop(0.5, C.violet);
        g.addColorStop(1, rgba(C.violet, 0));
        ctx.beginPath();
        ctx.arc(0, -17, 8 * flick, 0, TAU);
        ctx.fillStyle = g;
        ctx.fill();
        // sparks
        ctx.strokeStyle = rgba('#E9DCFF', 0.9);
        ctx.lineWidth = 1.4;
        for (let k = 0; k < 3; k += 1) {
          const a = (tick * 0.3 + k * 2.1) % TAU;
          ctx.beginPath();
          ctx.moveTo(Math.cos(a) * 7, -17 + Math.sin(a) * 5);
          ctx.lineTo(Math.cos(a) * 12, -17 + Math.sin(a) * 8);
          ctx.stroke();
        }
        ctx.beginPath();
        ctx.arc(0, 0, 7.5, 0, TAU);
        ctx.fillStyle = color;
        ctx.fill();
      }
      // level pips
      ctx.rotate(0);
      for (let k = 0; k < 3; k += 1) {
        ctx.beginPath();
        ctx.arc(-8 + k * 8, 17, 2.2, 0, TAU);
        ctx.fillStyle = k < level ? color : rgba(C.muted, 0.35);
        ctx.fill();
      }
      ctx.restore();
    }

    function drawTowers(snap) {
      for (const t of snap.towers) {
        const c = plotCenter(t.plot);
        drawTowerIcon(t.type, t.level, snap, t, c.x, c.y, t.submerged);
      }
    }

    function drawHpBar(x, y, w, ratio) {
      const h = 4.5;
      ctx.fillStyle = 'rgba(3,9,14,0.82)';
      roundRect(x - w / 2 - 1, y - 1, w + 2, h + 2, 3);
      ctx.fill();
      const color = ratio > 0.55 ? C.foam : ratio > 0.28 ? C.amber : C.coral;
      ctx.fillStyle = color;
      roundRect(x - w / 2, y, Math.max(2, w * clamp(ratio, 0, 1)), h, 2);
      ctx.fill();
    }

    function drawEnemy(e, snap, alpha) {
      const base = data.enemies[e.type];
      const color = base.color;
      const path = paths[snap.tide] || paths.low;
      const factor = e.slowTicks > 0 ? (100 - e.slowPct) / 100 : 1;
      const p = posAt(path, e.dist + base.speed * factor * alpha);
      const d = dirAt(path, e.dist);
      const ang = Math.atan2(d.y, d.x);
      const tick = snap.tick;
      const r = base.radius || 11;
      ctx.save();
      ctx.translate(p.x, p.y);

      // aura / glow
      const glow = ctx.createRadialGradient(0, 0, 2, 0, 0, r * 2.1);
      glow.addColorStop(0, rgba(color, 0.30));
      glow.addColorStop(1, rgba(color, 0));
      ctx.fillStyle = glow;
      ctx.beginPath();
      ctx.arc(0, 0, r * 2.1, 0, TAU);
      ctx.fill();

      if (e.type === 'crawler') {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.ellipse(0, 0, r + 1, r - 2, 0, 0, TAU);
        ctx.fill();
        ctx.strokeStyle = '#3A0D14';
        ctx.lineWidth = 1.6;
        ctx.stroke();
        ctx.strokeStyle = '#FFB3BB';
        ctx.lineWidth = 2;
        for (let k = -1; k <= 1; k += 1) {
          const off = k * 5 + Math.sin(tick * 0.7 + k) * 1.6;
          ctx.beginPath();
          ctx.moveTo(-7, off);
          ctx.lineTo(-13, off + 3);
          ctx.moveTo(7, off);
          ctx.lineTo(13, off + 3);
          ctx.stroke();
        }
        ctx.fillStyle = '#FFF4F5';
        ctx.beginPath(); ctx.arc(4, -3, 2.2, 0, TAU); ctx.arc(4, 3, 2.2, 0, TAU); ctx.fill();
        ctx.fillStyle = '#2A0A10';
        ctx.beginPath(); ctx.arc(4.8, -3, 1.1, 0, TAU); ctx.arc(4.8, 3, 1.1, 0, TAU); ctx.fill();
        ctx.beginPath(); ctx.arc(0, 0, 6.5, 0, TAU); ctx.fillStyle = color; ctx.fill();
      } else if (e.type === 'runner') {
        ctx.rotate(ang);
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.moveTo(13, 0);
        ctx.quadraticCurveTo(2, -8, -10, -3);
        ctx.lineTo(-14, -8);
        ctx.lineTo(-11, 0);
        ctx.lineTo(-14, 8);
        ctx.lineTo(-10, 3);
        ctx.quadraticCurveTo(2, 8, 13, 0);
        ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = '#5A3C05';
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.fillStyle = '#FFF9E3';
        ctx.beginPath(); ctx.arc(6, -2.5, 2, 0, TAU); ctx.fill();
        ctx.fillStyle = '#3A2604';
        ctx.beginPath(); ctx.arc(6.8, -2.5, 1, 0, TAU); ctx.fill();
        ctx.fillStyle = '#FFE9A8';
        ctx.beginPath(); ctx.arc(0, 0, 5.5, 0, TAU); ctx.fill();
      } else if (e.type === 'brute') {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(0, 0, r, 0, TAU);
        ctx.fill();
        ctx.strokeStyle = '#4A2A12';
        ctx.lineWidth = 2.2;
        ctx.stroke();
        ctx.strokeStyle = '#F2C58A';
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        ctx.arc(0, 0, r - 4, -2.5, -0.65);
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(0, 0, r - 4, 0.65, 2.5);
        ctx.stroke();
        // horns
        ctx.fillStyle = '#F2D79B';
        ctx.beginPath();
        ctx.moveTo(-r + 3, -r + 5); ctx.lineTo(-r - 5, -r - 3); ctx.lineTo(-r + 8, -r + 2); ctx.closePath(); ctx.fill();
        ctx.beginPath();
        ctx.moveTo(r - 3, -r + 5); ctx.lineTo(r + 5, -r - 3); ctx.lineTo(r - 8, -r + 2); ctx.closePath(); ctx.fill();
        ctx.fillStyle = '#FFE9C4';
        ctx.beginPath(); ctx.arc(-3, -2, 2.6, 0, TAU); ctx.arc(5, -2, 2.6, 0, TAU); ctx.fill();
        ctx.fillStyle = '#2A1508';
        ctx.beginPath(); ctx.arc(-2.4, -2, 1.2, 0, TAU); ctx.arc(5.6, -2, 1.2, 0, TAU); ctx.fill();
        ctx.beginPath(); ctx.arc(0, 0, 7.5, 0, TAU); ctx.fillStyle = color; ctx.fill();
      } else if (e.type === 'shell') {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(0, 0, r, 0, TAU);
        ctx.fill();
        ctx.strokeStyle = '#33475C';
        ctx.lineWidth = 2;
        ctx.stroke();
        // spikes
        ctx.fillStyle = '#D7E6F5';
        for (let k = 0; k < 8; k += 1) {
          const a = (k / 8) * TAU + 0.2;
          ctx.beginPath();
          ctx.moveTo(Math.cos(a) * (r - 2), Math.sin(a) * (r - 2));
          ctx.lineTo(Math.cos(a) * (r + 6), Math.sin(a) * (r + 6));
          ctx.lineTo(Math.cos(a + 0.38) * (r - 1), Math.sin(a + 0.38) * (r - 1));
          ctx.closePath();
          ctx.fill();
        }
        // plate seams
        ctx.strokeStyle = 'rgba(51,71,92,0.8)';
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(-r + 4, 0); ctx.lineTo(r - 4, 0);
        ctx.moveTo(0, -r + 4); ctx.lineTo(0, r - 4);
        ctx.stroke();
        ctx.fillStyle = '#EAF4FF';
        ctx.beginPath(); ctx.arc(-3, -3, 2.2, 0, TAU); ctx.arc(4, -3, 2.2, 0, TAU); ctx.fill();
        ctx.fillStyle = '#16222E';
        ctx.beginPath(); ctx.arc(-2.5, -3, 1, 0, TAU); ctx.arc(4.5, -3, 1, 0, TAU); ctx.fill();
        ctx.beginPath(); ctx.arc(0, 0, 6.5, 0, TAU); ctx.fillStyle = color; ctx.fill();
      } else if (e.type === 'wisp') {
        const bob = Math.sin(tick * 0.3 + e.id) * 2;
        ctx.translate(0, bob);
        ctx.fillStyle = rgba(color, 0.88);
        ctx.beginPath();
        ctx.arc(0, -3, r, Math.PI, 0);
        ctx.quadraticCurveTo(r, 8, 0, 8);
        ctx.quadraticCurveTo(-r, 8, -r, -3);
        ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = '#FFE3F2';
        ctx.lineWidth = 1.6;
        ctx.stroke();
        ctx.strokeStyle = rgba(color, 0.85);
        ctx.lineWidth = 2;
        for (let k = -2; k <= 2; k += 1) {
          ctx.beginPath();
          ctx.moveTo(k * 4, 7);
          ctx.quadraticCurveTo(k * 4 + Math.sin(tick * 0.4 + k) * 4, 13, k * 4, 18);
          ctx.stroke();
        }
        ctx.fillStyle = '#FFF3FA';
        ctx.beginPath(); ctx.arc(-3, -3, 2.4, 0, TAU); ctx.arc(3, -3, 2.4, 0, TAU); ctx.fill();
        ctx.fillStyle = '#5A1E3C';
        ctx.beginPath(); ctx.arc(-2.6, -3, 1.1, 0, TAU); ctx.arc(3.4, -3, 1.1, 0, TAU); ctx.fill();
        ctx.beginPath(); ctx.arc(0, 0, 6, 0, TAU); ctx.fillStyle = color; ctx.fill();
      } else if (e.type === 'boss') {
        const pulse = 0.5 + 0.5 * Math.sin(tick * 0.2);
        const aura = ctx.createRadialGradient(0, 0, 6, 0, 0, r * 2.2);
        aura.addColorStop(0, rgba(color, 0.42 + 0.14 * pulse));
        aura.addColorStop(1, rgba(color, 0));
        ctx.fillStyle = aura;
        ctx.beginPath(); ctx.arc(0, 0, r * 2.2, 0, TAU); ctx.fill();
        // body
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.ellipse(0, 2, r, r - 2, 0, 0, TAU);
        ctx.fill();
        ctx.strokeStyle = '#5A0E24';
        ctx.lineWidth = 2.6;
        ctx.stroke();
        // crown
        ctx.fillStyle = '#FFD27A';
        ctx.beginPath();
        ctx.moveTo(-13, -14);
        ctx.lineTo(-15, -25);
        ctx.lineTo(-7, -19);
        ctx.lineTo(0, -28);
        ctx.lineTo(7, -19);
        ctx.lineTo(15, -25);
        ctx.lineTo(13, -14);
        ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = '#8A5A10';
        ctx.lineWidth = 1.4;
        ctx.stroke();
        ctx.fillStyle = '#FFE9C4';
        ctx.beginPath(); ctx.arc(-7, -3, 4, 0, TAU); ctx.arc(7, -3, 4, 0, TAU); ctx.fill();
        ctx.fillStyle = '#2A0610';
        ctx.beginPath(); ctx.arc(-6, -3, 2, 0, TAU); ctx.arc(8, -3, 2, 0, TAU); ctx.fill();
        ctx.strokeStyle = '#FFD9E2';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(-8, 9);
        ctx.quadraticCurveTo(0, 14, 8, 9);
        ctx.stroke();
        ctx.beginPath(); ctx.arc(0, 0, 10, 0, TAU); ctx.fillStyle = color; ctx.fill();
      }

      // slow ring
      if (e.slowTicks > 0) {
        ctx.strokeStyle = rgba(C.ice, 0.85);
        ctx.lineWidth = 2;
        ctx.setLineDash([4, 4]);
        ctx.lineDashOffset = -tick * 0.6;
        ctx.beginPath();
        ctx.arc(0, 0, r + 6, 0, TAU);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      ctx.restore();

      // hp bar (screen aligned)
      const barW = e.type === 'boss' ? 62 : clamp(r * 2.3, 24, 40);
      const ratio = clamp(e.hp / Math.max(1, e.maxHp), 0, 1);
      drawHpBar(p.x, p.y - r - 12 - (e.type === 'boss' ? 8 : 0), barW, ratio);
      if (base.armor > 0) {
        ctx.save();
        ctx.font = '600 9px ' + F.mono;
        ctx.fillStyle = rgba(C.foam, 0.9);
        ctx.textAlign = 'center';
        ctx.fillText('◆' + base.armor, p.x, p.y - r - 18 - (e.type === 'boss' ? 8 : 0));
        ctx.restore();
      }
    }

    function drawEnemies(snap, alpha) {
      for (const e of snap.enemies) drawEnemy(e, snap, alpha);
    }

    function drawEffects(effects, snap, alpha) {
      const tick = snap.tick;
      for (const fx of effects) {
        const age = tick - fx.tick + alpha;
        if (age > 3.2) continue;
        const t = clamp(1 - age / 3.2, 0, 1);
        ctx.save();
        if (fx.kind === 'bolt') {
          ctx.strokeStyle = rgba(fx.crit ? '#FFE9A8' : C.amber, 0.25 + 0.7 * t);
          ctx.lineWidth = (fx.crit ? 5 : 2.6) * (0.4 + 0.6 * t);
          ctx.lineCap = 'round';
          ctx.beginPath();
          ctx.moveTo(fx.x0, fx.y0);
          ctx.lineTo(fx.x1, fx.y1);
          ctx.stroke();
          ctx.beginPath();
          ctx.arc(fx.x1, fx.y1, 3 + 5 * (1 - t), 0, TAU);
          ctx.strokeStyle = rgba('#FFF3D0', 0.4 + 0.6 * t);
          ctx.lineWidth = 2;
          ctx.stroke();
          if (fx.crit) {
            ctx.fillStyle = rgba('#FFE9A8', 0.5 + 0.5 * t);
            ctx.font = '700 13px ' + F.mono;
            ctx.textAlign = 'center';
            ctx.fillText('CRIT', fx.x1, fx.y1 - 12);
          }
        } else if (fx.kind === 'mortar') {
          const rr = fx.r * (0.35 + 0.65 * (1 - t));
          ctx.beginPath();
          ctx.arc(fx.x, fx.y, rr, 0, TAU);
          ctx.fillStyle = rgba(C.ember, 0.10 + 0.22 * t);
          ctx.fill();
          ctx.strokeStyle = rgba(C.ember, 0.3 + 0.6 * t);
          ctx.lineWidth = 3;
          ctx.stroke();
          ctx.beginPath();
          ctx.arc(fx.x, fx.y, rr * 0.55, 0, TAU);
          ctx.strokeStyle = rgba('#FFD9A8', 0.3 + 0.5 * t);
          ctx.lineWidth = 2;
          ctx.stroke();
        } else if (fx.kind === 'arc') {
          ctx.strokeStyle = rgba(C.violet, 0.35 + 0.65 * t);
          ctx.lineWidth = 2.6;
          ctx.lineCap = 'round';
          ctx.lineJoin = 'round';
          ctx.shadowColor = C.violet;
          ctx.shadowBlur = 10;
          for (let i = 0; i + 1 < fx.pts.length; i += 1) {
            const a = fx.pts[i];
            const b = fx.pts[i + 1];
            const mx = (a.x + b.x) / 2;
            const my = (a.y + b.y) / 2;
            const nx = -(b.y - a.y) * 0.16;
            const ny = (b.x - a.x) * 0.16;
            const j = Math.sin(tick * 1.7 + i * 2.3);
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.quadraticCurveTo(mx + nx * j, my + ny * j, b.x, b.y);
            ctx.stroke();
            ctx.beginPath();
            ctx.arc(b.x, b.y, 3 + 2 * t, 0, TAU);
            ctx.fillStyle = rgba('#EFE6FF', 0.5 + 0.5 * t);
            ctx.fill();
          }
          ctx.shadowBlur = 0;
        } else if (fx.kind === 'frost') {
          const rr = fx.r * (0.55 + 0.45 * (1 - t));
          ctx.beginPath();
          ctx.arc(fx.x, fx.y, rr, 0, TAU);
          ctx.fillStyle = rgba(C.ice, 0.05 + 0.12 * t);
          ctx.fill();
          ctx.strokeStyle = rgba(C.ice, 0.25 + 0.6 * t);
          ctx.lineWidth = 2;
          ctx.setLineDash([5, 7]);
          ctx.lineDashOffset = -tick * 0.5;
          ctx.stroke();
          ctx.setLineDash([]);
        } else if (fx.kind === 'kill') {
          for (let k = 0; k < 7; k += 1) {
            const a = (k / 7) * TAU + 0.4;
            const len = 6 + 14 * (1 - t);
            ctx.beginPath();
            ctx.moveTo(fx.x + Math.cos(a) * 4, fx.y + Math.sin(a) * 4);
            ctx.lineTo(fx.x + Math.cos(a) * (4 + len), fx.y + Math.sin(a) * (4 + len));
            ctx.strokeStyle = rgba(k % 2 ? '#FFE9BF' : C.amber, 0.25 + 0.7 * t);
            ctx.lineWidth = 2;
            ctx.stroke();
          }
          ctx.beginPath();
          ctx.arc(fx.x, fx.y, 10 * (1 - t) + 2, 0, TAU);
          ctx.strokeStyle = rgba('#FFF3D0', 0.3 + 0.5 * t);
          ctx.lineWidth = 1.6;
          ctx.stroke();
        } else if (fx.kind === 'leak') {
          const rr = 18 + 42 * (1 - t);
          ctx.beginPath();
          ctx.arc(fx.x, fx.y, rr, 0, TAU);
          ctx.strokeStyle = rgba(C.coral, 0.3 + 0.65 * t);
          ctx.lineWidth = 3;
          ctx.stroke();
          ctx.fillStyle = rgba(C.coral, 0.10 + 0.2 * t);
          ctx.beginPath();
          ctx.arc(fx.x, fx.y, 30, 0, TAU);
          ctx.fill();
        } else if (fx.kind === 'build' || fx.kind === 'upgrade') {
          const rr = 14 + 18 * (1 - t);
          ctx.beginPath();
          ctx.arc(fx.x, fx.y, rr, 0, TAU);
          ctx.strokeStyle = rgba(fx.kind === 'upgrade' ? C.foam : C.amber, 0.25 + 0.65 * t);
          ctx.lineWidth = 2.5;
          ctx.stroke();
        }
        ctx.restore();
      }
    }

    function drawSelection(snap) {
      if (snap.selectedPlot === null || snap.selectedPlot === undefined) return;
      const tw = snap.towers.find((t) => t.plot === snap.selectedPlot);
      if (!tw) return;
      const def = data.towers[tw.type];
      const stats = def.levels[tw.level - 1];
      const c = plotCenter(tw.plot);
      const color = towerColor[tw.type];
      ctx.save();
      ctx.beginPath();
      ctx.arc(c.x, c.y, stats.range, 0, TAU);
      ctx.fillStyle = rgba(color, 0.055);
      ctx.fill();
      ctx.strokeStyle = rgba(color, 0.62);
      ctx.lineWidth = 1.8;
      ctx.setLineDash([7, 7]);
      ctx.lineDashOffset = -snap.tick * 0.5;
      ctx.stroke();
      ctx.setLineDash([]);
      // selected ring
      ctx.beginPath();
      ctx.arc(c.x, c.y, 25, 0, TAU);
      ctx.strokeStyle = rgba('#FFFFFF', 0.85);
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.restore();
    }

    function render(snap, effects, alpha) {
      alpha = alpha || 0;
      ctx.clearRect(0, 0, W, H);
      drawBackdrop(snap);
      drawWater(snap);
      drawPaths(snap);
      drawPlots(snap);
      drawSpawnGates(snap);
      drawCore(snap);
      drawTowers(snap);
      drawEnemies(snap, alpha);
      drawEffects(effects || [], snap, alpha);
      drawSelection(snap);
    }

    function tileFromPoint(x, y) {
      const tx = Math.floor(x / tile);
      const ty = Math.floor(y / tile);
      if (tx < 0 || ty < 0 || tx >= cols || ty >= rows) return null;
      return { tx, ty };
    }

    function plotFromPoint(x, y) {
      const t = tileFromPoint(x, y);
      if (!t) return null;
      for (let i = 0; i < plotDefs.length; i += 1) {
        if (plotDefs[i][0] === t.tx && plotDefs[i][1] === t.ty) return i;
      }
      return null;
    }

    return { render, plotFromPoint, tileFromPoint, width: W, height: H };
  }

  global.TideforgeRender = { createRenderer };
})(typeof window !== 'undefined' ? window : globalThis);
