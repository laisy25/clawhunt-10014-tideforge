/* TIDEFORGE engine — deterministic tower-defense simulation.
 * Pure state machine: no DOM, no timers, no wall clock, no external deps.
 * Works in the browser (window.TideforgeEngine) and in Node (module.exports).
 *
 * All rules, costs, stats, paths, plots, waves and enemy definitions are read
 * from data/game.json. Nothing numeric is hard-coded here.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.TideforgeEngine = factory();
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const VERSION = '1.0';
  const POLICIES = ['first', 'last', 'strongest', 'weakest'];
  const POLICY_LABELS = { first: '最前', last: '最后', strongest: '最强', weakest: '最弱' };
  const TIDE_LABELS = { low: '低潮', high: '高潮' };
  const STATUSES = ['idle', 'running', 'paused', 'gameover', 'victory'];

  /* Deterministic PRNG used only for bolt critical hits. */
  function mulberry32(a) {
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), 1 | t);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function normSeed(v, fallback) {
    const n = Number(v);
    return Number.isFinite(n) ? (Math.trunc(n) >>> 0) : (fallback >>> 0);
  }

  function createEngine(data, options) {
    options = options || {};
    const grid = data.grid;
    const tile = grid.tile;
    const rules = data.rules;
    const towersDef = data.towers;
    const enemiesDef = data.enemies;
    const waves = data.waves;
    const towerOrder = data.towerOrder || Object.keys(towersDef);
    const plotDefs = data.map.plots;
    const tidePlotSet = new Set(data.map.tidePlots || []);
    const core = data.map.core;
    const testMode = Boolean(options.testMode);

    /* Paths in pixel space: waypoint tile centers + cumulative segment table. */
    const paths = {};
    for (const key of Object.keys(data.map.paths)) {
      const pts = data.map.paths[key].map(([x, y]) => ({ x: (x + 0.5) * tile, y: (y + 0.5) * tile }));
      const segs = [];
      let total = 0;
      for (let i = 0; i + 1 < pts.length; i += 1) {
        const a = pts[i];
        const b = pts[i + 1];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const len = Math.sqrt(dx * dx + dy * dy);
        segs.push({ x0: a.x, y0: a.y, x1: b.x, y1: b.y, start: total, len });
        total += len;
      }
      paths[key] = { pts, segs, length: total };
    }
    const plotPx = plotDefs.map(([x, y]) => ({ x: (x + 0.5) * tile, y: (y + 0.5) * tile }));

    const state = {
      seed: normSeed(options.seed, data.defaultSeed),
      rng: null,
      tick: 0,
      status: 'idle',
      phase: 'prep',
      wave: 1,
      tide: waves[0].tide,
      prepTicks: rules.initialPrepTicks,
      waveStartTick: 0,
      gold: rules.startGold,
      lives: rules.startLives,
      score: 0,
      best: Math.max(0, Math.floor(Number(options.best) || 0)),
      kills: 0,
      leaked: 0,
      nextEnemyId: 1,
      towers: new Map(),
      enemies: [],
      schedule: [],
      spawnedCount: 0,
      selectedPlot: null,
      selectedBuild: null,
      lastEvent: null,
      effects: [],
    };
    state.rng = mulberry32(state.seed);

    /* ───────────── geometry helpers ───────────── */
    function enemyPos(e) {
      const path = paths[state.tide] || paths.low;
      const d = Math.max(0, Math.min(e.dist, path.length));
      for (const s of path.segs) {
        if (d <= s.start + s.len) {
          const t = s.len === 0 ? 0 : (d - s.start) / s.len;
          return { x: s.x0 + (s.x1 - s.x0) * t, y: s.y0 + (s.y1 - s.y0) * t };
        }
      }
      const last = path.segs[path.segs.length - 1];
      return { x: last.x1, y: last.y1 };
    }

    function inRange(px, py, range, ex, ey) {
      const dx = ex - px;
      const dy = ey - py;
      return dx * dx + dy * dy <= range * range;
    }

    function isSubmerged(plot) {
      return state.tide === 'high' && tidePlotSet.has(plot);
    }

    function updateBest() {
      if (state.score > state.best) {
        state.best = state.score;
        if (typeof options.onBest === 'function') {
          try { options.onBest(state.best); } catch (err) { /* persistence is best-effort */ }
        }
      }
    }

    /* ───────────── targeting & damage ───────────── */
    function acquire(tower) {
      const def = towersDef[tower.type];
      const stats = def.levels[tower.level - 1];
      const px = plotPx[tower.plot].x;
      const py = plotPx[tower.plot].y;
      let best = null;
      let bestPos = null;
      for (const e of state.enemies) {
        const p = enemyPos(e);
        if (!inRange(px, py, stats.range, p.x, p.y)) continue;
        if (!best) { best = e; bestPos = p; continue; }
        let better = false;
        if (tower.policy === 'last') better = e.dist < best.dist;
        else if (tower.policy === 'strongest') better = e.hp > best.hp;
        else if (tower.policy === 'weakest') better = e.hp < best.hp;
        else better = e.dist > best.dist;
        if (better) { best = e; bestPos = p; }
      }
      return best ? { enemy: best, pos: bestPos } : null;
    }

    function dealDamage(e, raw) {
      const def = enemiesDef[e.type];
      const dealt = Math.max(1, raw - (def.armor || 0));
      e.hp -= dealt;
      if (e.hp <= 0) {
        const idx = state.enemies.indexOf(e);
        if (idx >= 0) state.enemies.splice(idx, 1);
        const p = enemyPos(e);
        state.gold += def.bounty || 0;
        state.score += def.bounty || 0;
        state.kills += 1;
        state.lastEvent = 'kill';
        updateBest();
        state.effects.push({ kind: 'kill', x: p.x, y: p.y, tick: state.tick });
        return true;
      }
      return false;
    }

    function fire(tower, target) {
      const def = towersDef[tower.type];
      const stats = def.levels[tower.level - 1];
      const px = plotPx[tower.plot].x;
      const py = plotPx[tower.plot].y;
      const kind = def.targeting;

      if (kind === 'pulse') {
        const targets = [];
        for (const e of state.enemies) {
          const p = enemyPos(e);
          if (inRange(px, py, stats.range, p.x, p.y)) targets.push(e);
        }
        if (!targets.length) return false;
        state.effects.push({ kind: 'frost', x: px, y: py, r: stats.range, tick: state.tick });
        for (const e of targets) {
          if (!enemiesDef[e.type].slowImmune) {
            e.slowPct = Math.max(e.slowPct, stats.slowPct);
            e.slowTicks = Math.max(e.slowTicks, stats.slowTicks);
          }
          dealDamage(e, stats.damage);
        }
        return true;
      }

      if (!target) return false;

      if (kind === 'single') {
        let raw = stats.damage;
        let crit = false;
        if (def.critChance && state.rng() < def.critChance) {
          crit = true;
          raw = Math.round(raw * def.critMult);
        }
        const tp = enemyPos(target);
        state.effects.push({ kind: 'bolt', x0: px, y0: py, x1: tp.x, y1: tp.y, crit, tick: state.tick });
        dealDamage(target, raw);
        return true;
      }

      if (kind === 'splash') {
        const tp = enemyPos(target);
        const radius = stats.splashRadius;
        const targets = [];
        for (const e of state.enemies) {
          const p = enemyPos(e);
          if (inRange(tp.x, tp.y, radius, p.x, p.y)) targets.push(e);
        }
        state.effects.push({ kind: 'mortar', x: tp.x, y: tp.y, r: radius, tick: state.tick });
        for (const e of targets) dealDamage(e, stats.damage);
        return true;
      }

      if (kind === 'chain') {
        const targets = [target];
        let prevPos = enemyPos(target);
        for (let i = 1; i < stats.chainCount; i += 1) {
          let best = null;
          let bestPos = null;
          let bestD2 = Infinity;
          for (const e of state.enemies) {
            if (targets.indexOf(e) >= 0) continue;
            const p = enemyPos(e);
            const dx = p.x - prevPos.x;
            const dy = p.y - prevPos.y;
            const d2 = dx * dx + dy * dy;
            if (d2 > stats.chainRange * stats.chainRange) continue;
            if (d2 < bestD2 || (d2 === bestD2 && best && e.id < best.id)) {
              best = e;
              bestPos = p;
              bestD2 = d2;
            }
          }
          if (!best) break;
          targets.push(best);
          prevPos = bestPos;
        }
        const pts = [{ x: px, y: py }];
        for (const e of targets) pts.push(enemyPos(e));
        state.effects.push({ kind: 'arc', pts, tick: state.tick });
        let raw = stats.damage;
        for (const e of targets) {
          dealDamage(e, Math.round(raw));
          raw *= def.chainFalloff;
        }
        return true;
      }
      return false;
    }

    /* ───────────── waves & ticks ───────────── */
    function buildSchedule(startTick) {
      const w = waves[state.wave - 1];
      const list = [];
      w.groups.forEach((g, gi) => {
        for (let i = 0; i < g.count; i += 1) {
          list.push({ tick: startTick + g.delayTicks + i * g.intervalTicks, enemy: g.enemy, gi, i });
        }
      });
      list.sort((a, b) => a.tick - b.tick || a.gi - b.gi || a.i - b.i);
      state.schedule = list;
      state.spawnedCount = 0;
    }

    function beginWave(startTick) {
      state.phase = 'wave';
      state.waveStartTick = startTick;
      state.tide = waves[state.wave - 1].tide;
      buildSchedule(startTick);
      state.lastEvent = 'wave_start';
    }

    function spawnEnemy(type, waveNumber) {
      const base = enemiesDef[type];
      const hp = Math.round(base.hp * waves[waveNumber - 1].hpMult);
      const e = { id: state.nextEnemyId, type, hp, maxHp: hp, dist: 0, slowPct: 0, slowTicks: 0 };
      state.nextEnemyId += 1;
      state.enemies.push(e);
      return e;
    }

    function stepTick() {
      if (state.status !== 'running') return false;
      state.tick += 1;
      state.lastEvent = null;
      state.effects = state.effects.filter((fx) => state.tick - fx.tick <= 4);

      // 1. prep countdown -> wave start (first spawn can land on tick + 1)
      if (state.phase === 'prep') {
        state.prepTicks = Math.max(0, state.prepTicks - 1);
        if (state.prepTicks === 0) beginWave(state.tick + 1);
      }

      // 2. spawn due enemies (schedule order)
      for (const ev of state.schedule) {
        if (ev.tick === state.tick) {
          spawnEnemy(ev.enemy, state.wave);
          state.spawnedCount += 1;
          state.lastEvent = 'spawn';
        }
      }

      // 3. towers act in ascending plot order
      for (let p = 0; p < plotPx.length; p += 1) {
        const t = state.towers.get(p);
        if (!t) continue;
        if (isSubmerged(p)) continue;
        if (t.cooldown > 0) t.cooldown -= 1;
        if (t.cooldown !== 0) continue;
        const def = towersDef[t.type];
        const stats = def.levels[t.level - 1];
        const px = plotPx[p].x;
        const py = plotPx[p].y;
        let target = null;
        if (def.targeting === 'pulse') {
          for (const e of state.enemies) {
            const q = enemyPos(e);
            if (inRange(px, py, stats.range, q.x, q.y)) { target = e; break; }
          }
        } else {
          const got = acquire(t);
          target = got ? got.enemy : null;
        }
        if (target && fire(t, target)) t.cooldown = stats.cooldownTicks;
      }

      // 4. enemies move along the active tide path
      const path = paths[state.tide];
      for (const e of state.enemies.slice()) {
        const base = enemiesDef[e.type];
        const factor = e.slowTicks > 0 ? (100 - e.slowPct) / 100 : 1;
        e.dist += base.speed * factor;
        if (e.dist >= path.length) {
          const idx = state.enemies.indexOf(e);
          if (idx >= 0) state.enemies.splice(idx, 1);
          state.lives = Math.max(0, state.lives - base.leak);
          state.leaked += 1;
          state.lastEvent = 'leak';
          state.effects.push({ kind: 'leak', x: (core[0] + 0.5) * tile, y: (core[1] + 0.5) * tile, tick: state.tick });
        }
      }

      // 5. defeat check (before wave clear, so a last-enemy leak cannot become a clear)
      if (state.lives <= 0) {
        state.status = 'gameover';
        state.lastEvent = 'gameover';
        updateBest();
        return true;
      }

      // 6. slow decay
      for (const e of state.enemies) {
        if (e.slowTicks > 0) {
          e.slowTicks -= 1;
          if (e.slowTicks === 0) e.slowPct = 0;
        }
      }

      // 7. wave clear / victory
      if (state.phase === 'wave' && state.spawnedCount === state.schedule.length && state.enemies.length === 0) {
        state.score += rules.waveClearBonus;
        state.gold += rules.waveClearBonus;
        state.lastEvent = 'wave_clear';
        updateBest();
        state.wave += 1;
        if (state.wave > waves.length) {
          state.wave = waves.length;
          state.score += state.lives * rules.victoryLifeBonus;
          state.status = 'victory';
          state.lastEvent = 'victory';
          updateBest();
          return true;
        }
        state.phase = 'prep';
        state.prepTicks = rules.waveGapTicks;
        state.tide = waves[state.wave - 1].tide;
        state.schedule = [];
        state.spawnedCount = 0;
      }
      return true;
    }

    function stepTicks(n) {
      if (!testMode) return 0;
      const limit = Math.max(0, Math.floor(Number(n) || 0));
      let done = 0;
      while (done < limit && state.status === 'running') {
        stepTick();
        done += 1;
      }
      return done;
    }

    /* ───────────── player actions ───────────── */
    function resetGame(event) {
      state.tick = 0;
      state.status = 'running';
      state.phase = 'prep';
      state.wave = 1;
      state.tide = waves[0].tide;
      state.prepTicks = rules.initialPrepTicks;
      state.waveStartTick = 0;
      state.gold = rules.startGold;
      state.lives = rules.startLives;
      state.score = 0;
      state.kills = 0;
      state.leaked = 0;
      state.nextEnemyId = 1;
      state.towers = new Map();
      state.enemies = [];
      state.schedule = [];
      state.spawnedCount = 0;
      state.selectedPlot = null;
      state.selectedBuild = null;
      state.effects = [];
      state.rng = mulberry32(state.seed);
      state.lastEvent = event;
    }

    function start() {
      if (state.status === 'running') return snapshot();
      if (state.status === 'paused') {
        state.status = 'running';
        state.lastEvent = 'resume';
        return snapshot();
      }
      resetGame('start');
      return snapshot();
    }

    function restart() {
      resetGame('restart');
      return snapshot();
    }

    function setPaused(paused) {
      if (paused && state.status === 'running') {
        state.status = 'paused';
        state.lastEvent = 'pause';
        return true;
      }
      if (!paused && state.status === 'paused') {
        state.status = 'running';
        state.lastEvent = 'resume';
        return true;
      }
      return false;
    }

    function callWave() {
      if (state.status !== 'running' || state.phase !== 'prep') return 0;
      const bonus = Math.max(0, Math.floor(Number(rules.earlyCallScore) || 0));
      state.score += bonus;
      if (bonus > 0) updateBest();
      state.prepTicks = 0;
      beginWave(state.tick + 1);
      state.lastEvent = 'call_wave';
      return bonus;
    }

    function build(plot, type) {
      if (state.status !== 'running') return false;
      if (!Number.isInteger(plot) || plot < 0 || plot >= plotDefs.length) return false;
      if (!towersDef[type]) return false;
      if (state.towers.has(plot)) return false;
      if (isSubmerged(plot)) return false;
      const def = towersDef[type];
      const cost = def.levels[0].cost;
      if (state.gold < cost) return false;
      state.gold -= cost;
      state.towers.set(plot, { plot, type, level: 1, policy: def.defaultPolicy, cooldown: 0, invested: cost });
      state.lastEvent = 'build';
      state.effects.push({ kind: 'build', x: plotPx[plot].x, y: plotPx[plot].y, tick: state.tick });
      return true;
    }

    function upgrade(plot) {
      if (state.status !== 'running') return false;
      const t = state.towers.get(plot);
      if (!t) return false;
      const def = towersDef[t.type];
      if (t.level >= def.levels.length) return false;
      const cost = def.levels[t.level].cost;
      if (state.gold < cost) return false;
      state.gold -= cost;
      t.level += 1;
      t.invested += cost;
      state.lastEvent = 'upgrade';
      state.effects.push({ kind: 'upgrade', x: plotPx[plot].x, y: plotPx[plot].y, tick: state.tick });
      return true;
    }

    function sell(plot) {
      if (state.status !== 'running') return 0;
      const t = state.towers.get(plot);
      if (!t) return 0;
      const refund = Math.floor((t.invested * rules.sellRefundPct) / 100);
      state.gold += refund;
      state.towers.delete(plot);
      if (state.selectedPlot === plot) state.selectedPlot = null;
      state.lastEvent = 'sell';
      return refund;
    }

    function setPolicy(plot, policy) {
      if (state.status !== 'running') return false;
      const t = state.towers.get(plot);
      if (!t) return false;
      if (POLICIES.indexOf(policy) < 0) return false;
      if (towersDef[t.type].targeting === 'pulse') return false;
      t.policy = policy;
      state.lastEvent = 'policy';
      return true;
    }

    function cyclePolicy(plot) {
      const t = state.towers.get(plot);
      if (!t) return null;
      if (towersDef[t.type].targeting === 'pulse') return null;
      const next = POLICIES[(POLICIES.indexOf(t.policy) + 1) % POLICIES.length];
      return setPolicy(plot, next) ? next : null;
    }

    function select(plot) {
      if (plot === null || plot === undefined) {
        state.selectedPlot = null;
        return null;
      }
      if (state.towers.has(plot)) {
        state.selectedPlot = plot;
        state.selectedBuild = null;
        return plot;
      }
      state.selectedPlot = null;
      return null;
    }

    function selectBuild(type) {
      if (type === null || type === undefined) {
        state.selectedBuild = null;
        return null;
      }
      if (!towersDef[type]) return state.selectedBuild;
      state.selectedBuild = type;
      state.selectedPlot = null;
      return type;
    }

    function deselect() {
      state.selectedPlot = null;
      state.selectedBuild = null;
    }

    function clickPlot(plot) {
      if (!Number.isInteger(plot) || plot < 0 || plot >= plotDefs.length) {
        state.selectedPlot = null;
        return { action: 'none' };
      }
      if (state.towers.has(plot)) {
        state.selectedPlot = plot;
        state.selectedBuild = null;
        return { action: 'select', plot };
      }
      if (state.selectedBuild) {
        const type = state.selectedBuild;
        const ok = build(plot, type);
        return { action: ok ? 'build' : 'build_failed', plot, type };
      }
      state.selectedPlot = null;
      return { action: 'none' };
    }

    function press(key) {
      if (key === null || key === undefined) return false;
      const k = String(key);
      if (k === '1' || k === '2' || k === '3' || k === '4') {
        const type = towerOrder[Number(k) - 1];
        if (!type) return false;
        selectBuild(state.selectedBuild === type ? null : type);
        return true;
      }
      const low = k.length === 1 ? k.toLowerCase() : k;
      if (low === 'u') {
        if (state.selectedPlot === null) return false;
        upgrade(state.selectedPlot);
        return true;
      }
      if (low === 'x') {
        if (state.selectedPlot === null) return false;
        sell(state.selectedPlot);
        return true;
      }
      if (low === 't') {
        if (state.selectedPlot === null) return false;
        cyclePolicy(state.selectedPlot);
        return true;
      }
      if (k === ' ' || k === 'Space' || k === 'Spacebar' || k === 'Enter') {
        if (state.status === 'idle') { start(); return true; }
        if (state.status === 'paused') { setPaused(false); return true; }
        if (state.status === 'gameover' || state.status === 'victory') { restart(); return true; }
        if (state.status === 'running' && state.phase === 'prep') { callWave(); return true; }
        return false;
      }
      if (low === 'p') {
        if (state.status === 'running') { setPaused(true); return true; }
        if (state.status === 'paused') { setPaused(false); return true; }
        return false;
      }
      if (low === 'r') { restart(); return true; }
      if (k === 'Escape') { deselect(); return true; }
      return false;
    }

    /* ───────────── scenarios (tests / verifier / reference renders) ───────────── */
    function cumulativeCost(type, level) {
      const def = towersDef[type];
      let sum = 0;
      for (let i = 0; i < Math.min(level, def.levels.length); i += 1) sum += def.levels[i].cost;
      return sum;
    }

    function loadScenario(sc) {
      sc = sc || {};
      const seed = sc.seed !== undefined ? normSeed(sc.seed, state.seed) : state.seed;
      const wave = Math.min(waves.length, Math.max(1, Math.floor(Number(sc.wave) || 1)));
      const phase = sc.phase === 'wave' ? 'wave' : 'prep';
      const tick = Math.max(0, Math.floor(Number(sc.tick) || 0));
      const tide = sc.tide === 'low' || sc.tide === 'high' ? sc.tide : waves[wave - 1].tide;
      const status = STATUSES.indexOf(sc.status) >= 0 ? sc.status : 'running';

      state.seed = seed;
      state.rng = mulberry32(seed);
      state.status = status;
      state.phase = phase;
      state.tick = tick;
      state.wave = wave;
      state.tide = tide;
      state.prepTicks = sc.prepTicks !== undefined ? Math.max(0, Math.floor(Number(sc.prepTicks) || 0))
        : (phase === 'prep' ? rules.initialPrepTicks : 0);
      state.waveStartTick = sc.waveStartTick !== undefined ? Math.max(0, Math.floor(Number(sc.waveStartTick) || 0))
        : (phase === 'wave' ? tick + 1 : tick);
      state.gold = sc.gold !== undefined ? Math.floor(Number(sc.gold) || 0) : rules.startGold;
      state.lives = sc.lives !== undefined ? Math.max(0, Math.floor(Number(sc.lives) || 0)) : rules.startLives;
      state.score = sc.score !== undefined ? Math.max(0, Math.floor(Number(sc.score) || 0)) : 0;
      state.kills = sc.kills !== undefined ? Math.max(0, Math.floor(Number(sc.kills) || 0)) : 0;
      state.leaked = sc.leaked !== undefined ? Math.max(0, Math.floor(Number(sc.leaked) || 0)) : 0;

      state.towers = new Map();
      for (const spec of sc.towers || []) {
        if (!spec || !towersDef[spec.type]) continue;
        const plot = Math.floor(Number(spec.plot));
        if (!Number.isInteger(plot) || plot < 0 || plot >= plotDefs.length) continue;
        if (state.towers.has(plot)) continue;
        const def = towersDef[spec.type];
        const level = Math.min(def.levels.length, Math.max(1, Math.floor(Number(spec.level) || 1)));
        const policy = (def.targeting !== 'pulse' && POLICIES.indexOf(spec.policy) >= 0) ? spec.policy : def.defaultPolicy;
        state.towers.set(plot, {
          plot,
          type: spec.type,
          level,
          policy,
          cooldown: Math.max(0, Math.floor(Number(spec.cooldown) || 0)),
          invested: spec.invested !== undefined ? Math.max(0, Math.floor(Number(spec.invested) || 0)) : cumulativeCost(spec.type, level),
        });
      }

      state.enemies = [];
      let maxId = 0;
      for (const spec of sc.enemies || []) {
        if (!spec || !enemiesDef[spec.type]) continue;
        const base = enemiesDef[spec.type];
        const maxHp = spec.maxHp !== undefined ? Math.max(1, Math.floor(Number(spec.maxHp) || 1))
          : Math.round(base.hp * waves[wave - 1].hpMult);
        const id = spec.id !== undefined ? Math.max(1, Math.floor(Number(spec.id) || 1)) : maxId + 1;
        if (id > maxId) maxId = id;
        state.enemies.push({
          id,
          type: spec.type,
          hp: spec.hp !== undefined ? Math.max(1, Math.floor(Number(spec.hp) || 1)) : maxHp,
          maxHp,
          dist: Math.max(0, Number(spec.dist) || 0),
          slowPct: Math.max(0, Math.min(100, Math.floor(Number(spec.slowPct) || 0))),
          slowTicks: Math.max(0, Math.floor(Number(spec.slowTicks) || 0)),
        });
      }
      state.enemies.sort((a, b) => a.id - b.id);
      state.nextEnemyId = sc.nextEnemyId !== undefined ? Math.max(1, Math.floor(Number(sc.nextEnemyId) || 1)) : maxId + 1;

      state.selectedPlot = (sc.selectedPlot !== undefined && sc.selectedPlot !== null) ? Math.floor(Number(sc.selectedPlot)) : null;
      state.selectedBuild = sc.selectedBuild && towersDef[sc.selectedBuild] ? sc.selectedBuild : null;
      state.lastEvent = sc.lastEvent !== undefined ? sc.lastEvent : 'scenario';
      state.effects = [];
      state.schedule = [];
      state.spawnedCount = 0;
      if (phase === 'wave') buildSchedule(state.waveStartTick);
      return snapshot();
    }

    /* ───────────── snapshot ───────────── */
    function snapshot() {
      const towers = [];
      for (let p = 0; p < plotPx.length; p += 1) {
        const t = state.towers.get(p);
        if (!t) continue;
        towers.push({
          plot: p,
          type: t.type,
          level: t.level,
          policy: t.policy,
          cooldown: t.cooldown,
          invested: t.invested,
          submerged: isSubmerged(p),
        });
      }
      const enemies = state.enemies.slice().sort((a, b) => a.id - b.id).map((e) => {
        const p = enemyPos(e);
        return {
          id: e.id,
          type: e.type,
          hp: e.hp,
          maxHp: e.maxHp,
          dist: e.dist,
          x: p.x,
          y: p.y,
          slowPct: e.slowPct,
          slowTicks: e.slowTicks,
        };
      });
      const plots = plotDefs.map(([x, y], i) => {
        const t = state.towers.get(i);
        return { x, y, tidePlot: tidePlotSet.has(i), submerged: isSubmerged(i), tower: t ? t.type : null };
      });
      return {
        version: VERSION,
        status: state.status,
        phase: state.phase,
        tick: state.tick,
        seed: state.seed,
        wave: state.wave,
        totalWaves: waves.length,
        tide: state.tide,
        prepTicks: state.prepTicks,
        waveStartTick: state.waveStartTick,
        gold: state.gold,
        lives: state.lives,
        maxLives: rules.startLives,
        score: state.score,
        best: state.best,
        kills: state.kills,
        leaked: state.leaked,
        nextEnemyId: state.nextEnemyId,
        selectedPlot: state.selectedPlot,
        selectedBuild: state.selectedBuild,
        towers,
        enemies,
        plots,
        lastEvent: state.lastEvent,
      };
    }

    function getEffects() {
      return state.effects;
    }

    function getData() {
      return data;
    }

    function getBest() {
      return state.best;
    }

    return {
      version: VERSION,
      start,
      restart,
      setPaused,
      callWave,
      build,
      upgrade,
      sell,
      setPolicy,
      cyclePolicy,
      select,
      selectBuild,
      deselect,
      clickPlot,
      press,
      stepTick,
      stepTicks,
      loadScenario,
      snapshot,
      getEffects,
      getData,
      getBest,
    };
  }

  return {
    createEngine,
    mulberry32,
    POLICIES,
    POLICY_LABELS,
    TIDE_LABELS,
    STATUSES,
    VERSION,
  };
});
