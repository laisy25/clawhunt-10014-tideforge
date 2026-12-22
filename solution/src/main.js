/* TIDEFORGE main — DOM HUD, input, real-time loop, test hooks. */
(function () {
  'use strict';

  const Engine = window.TideforgeEngine;
  const Render = window.TideforgeRender;
  const Sound = window.TideforgeSound;
  const $ = (id) => document.querySelector('[data-testid="' + id + '"]');
  const params = new URLSearchParams(location.search);
  const testMode = params.get('test') === '1';
  const TOAST_TICKS = 18;
  const POLICY_LABELS = Engine.POLICY_LABELS;
  const TIDE_LABELS = Engine.TIDE_LABELS;
  const pad = (n, w) => String(n).padStart(w, '0');
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

  let data = null;
  let tokens = null;
  let rules = null;
  let engine = null;
  let renderer = null;
  let soundOn = true;
  let toastText = '';
  let toastUntil = -1;
  let lastTs = 0;
  let acc = 0;
  let bootError = null;
  const els = {};

  function readBest() {
    try {
      const v = Number(localStorage.getItem('tideforge.best') || 0);
      return Number.isFinite(v) && v > 0 ? Math.floor(v) : 0;
    } catch (err) { return 0; }
  }
  function writeBest(v) {
    try { localStorage.setItem('tideforge.best', String(v)); } catch (err) { /* ignore */ }
  }
  function readSound() {
    try { return localStorage.getItem('tideforge.sound') !== '0'; } catch (err) { return true; }
  }
  function writeSound(v) {
    try { localStorage.setItem('tideforge.sound', v ? '1' : '0'); } catch (err) { /* ignore */ }
  }

  function applyTokens(t) {
    const c = t.color || {};
    const vars = {
      '--c-ink': c.ink, '--c-ink2': c.ink2, '--c-ink3': c.ink3, '--c-sea': c.sea,
      '--c-sea-hi': c.seaHi, '--c-foam': c.foam, '--c-sand': c.sand, '--c-sand-hi': c.sandHi,
      '--c-amber': c.amber, '--c-ember': c.ember, '--c-ice': c.ice, '--c-violet': c.violet,
      '--c-coral': c.coral, '--c-text': c.text, '--c-muted': c.muted,
    };
    const root = document.documentElement.style;
    for (const k of Object.keys(vars)) if (vars[k]) root.setProperty(k, vars[k]);
    if (t.font) {
      if (t.font.display) root.setProperty('--font-display', t.font.display);
      if (t.font.body) root.setProperty('--font-body', t.font.body);
      if (t.font.mono) root.setProperty('--font-mono', t.font.mono);
    }
    if (t.layout) {
      if (t.layout.boardWidth) root.setProperty('--board-width', t.layout.boardWidth + 'px');
      if (t.layout.sidebarWidth) root.setProperty('--sidebar-width', t.layout.sidebarWidth + 'px');
      if (t.layout.radius) root.setProperty('--radius', t.layout.radius + 'px');
      if (t.layout.gap) root.setProperty('--gap', t.layout.gap + 'px');
    }
  }

  function statLine(type, level) {
    const def = data.towers[type];
    const s = def.levels[level - 1];
    const sec = (ticks) => (ticks * rules.tickMs / 1000).toFixed(1) + 's';
    if (type === 'bolt') {
      return '伤害 ' + s.damage + ' · 射程 ' + s.range + ' · 间隔 ' + sec(s.cooldownTicks)
        + ' · 暴击 ' + Math.round((def.critChance || 0) * 100) + '% ×' + (def.critMult || 1);
    }
    if (type === 'frost') {
      return '伤害 ' + s.damage + ' · 射程 ' + s.range + ' · 脉冲 ' + sec(s.cooldownTicks)
        + ' · 减速 ' + s.slowPct + '% / ' + sec(s.slowTicks);
    }
    if (type === 'mortar') {
      return '伤害 ' + s.damage + ' · 射程 ' + s.range + ' · 溅射 ' + s.splashRadius + ' · 间隔 ' + sec(s.cooldownTicks);
    }
    if (type === 'arc') {
      return '伤害 ' + s.damage + ' · 射程 ' + s.range + ' · 连锁 ' + s.chainCount
        + ' · 衰减 ' + Math.round((def.chainFalloff || 1) * 100) + '% · 间隔 ' + sec(s.cooldownTicks);
    }
    return '';
  }

  function showToast(text) {
    toastText = text;
    toastUntil = engine.snapshot().tick + TOAST_TICKS;
  }
  function clearToast() {
    toastText = '';
    toastUntil = -1;
  }

  function handleEvents(prev, next) {
    if (!prev || !next) return;
    if (next.kills > prev.kills) Sound.play('kill');
    if (next.leaked > prev.leaked) Sound.play('leak');
    const ev = next.lastEvent;
    if (ev === 'wave_clear') {
      showToast('第 ' + prev.wave + ' 波清空 · +' + rules.waveClearBonus + ' 金币');
      Sound.play('wave');
    } else if (ev === 'victory') {
      Sound.play('victory');
    } else if (ev === 'gameover') {
      Sound.play('defeat');
    } else if (ev === 'call_wave') {
      showToast('提前开波 · +' + (rules.earlyCallScore || 0) + ' 分');
      Sound.play('call');
    } else if (ev === 'wave_start') {
      showToast('第 ' + next.wave + ' 波 · ' + TIDE_LABELS[next.tide]);
    } else if (ev === 'build') {
      Sound.play('build');
    } else if (ev === 'upgrade') {
      Sound.play('upgrade');
    } else if (ev === 'sell') {
      Sound.play('sell');
    } else if (ev === 'policy') {
      Sound.play('click');
    } else if (ev === 'pause') {
      Sound.play('pause');
    } else if (ev === 'resume') {
      Sound.play('resume');
    } else if (ev === 'start' || ev === 'restart') {
      Sound.play('start');
    }
  }

  function renderFrame(alpha) {
    if (!engine || !renderer) return;
    renderer.render(engine.snapshot(), engine.getEffects(), alpha || 0);
  }

  function sync() {
    if (!engine) return;
    const s = engine.snapshot();
    const status = s.status;
    els.wave.textContent = s.wave + '/' + s.totalWaves;
    els.tide.textContent = TIDE_LABELS[s.tide] || s.tide;
    els.tide.dataset.tide = s.tide;
    els.tide.className = 'tide-badge tide-' + s.tide;
    els.prep.textContent = s.phase === 'prep' ? '准备 ' + s.prepTicks : '进行中';
    els.prep.dataset.value = String(s.prepTicks);
    els.gold.textContent = String(s.gold);
    els.lives.textContent = String(s.lives);
    els.lives.classList.toggle('is-low', s.lives <= 5);
    els.score.textContent = pad(s.score, 6);
    els.best.textContent = pad(s.best, 6);
    els.kills.textContent = String(s.kills);
    els.seed.textContent = String(s.seed);

    // overlay
    const running = status === 'running';
    els.overlay.hidden = running;
    els.overlay.dataset.status = status;
    if (!running) {
      if (status === 'idle') {
        els.overlayTitle.textContent = 'READY';
        els.overlayDetail.textContent = '潮铸炉心等待守护 · 共 ' + s.totalWaves + ' 波潮汐来袭 · 按「开始」或空格布防';
      } else if (status === 'paused') {
        els.overlayTitle.textContent = 'PAUSED';
        els.overlayDetail.textContent = '已暂停 · 按 P 或「继续」恢复战场';
      } else if (status === 'gameover') {
        els.overlayTitle.textContent = 'DEFEAT';
        els.overlayDetail.textContent = '炉心熄灭 · 得分 ' + s.score + ' · 止步第 ' + s.wave + '/' + s.totalWaves + ' 波 · 按「重来」再战';
      } else if (status === 'victory') {
        els.overlayTitle.textContent = 'VICTORY';
        els.overlayDetail.textContent = '防线守住了 · 得分 ' + s.score + ' · 剩余核心 ' + s.lives + ' · 最佳 ' + s.best;
      }
    }

    // buttons
    if (status === 'idle') { els.start.disabled = false; els.start.textContent = '开始'; }
    else if (status === 'paused') { els.start.disabled = false; els.start.textContent = '继续'; }
    else if (status === 'running') { els.start.disabled = true; els.start.textContent = '进行中'; }
    else { els.start.disabled = false; els.start.textContent = '重来'; }

    els.pause.disabled = !(status === 'running' || status === 'paused');
    els.pause.textContent = status === 'paused' ? '继续' : '暂停';
    els.call.disabled = !(status === 'running' && s.phase === 'prep');
    els.call.textContent = '提前开波 +' + (rules.earlyCallScore || 0) + ' 分';
    els.restart.disabled = false;
    els.sound.textContent = soundOn ? '音效 开' : '音效 关';
    els.sound.setAttribute('aria-pressed', soundOn ? 'true' : 'false');

    // tower bar
    for (const type of data.towerOrder) {
      const btn = els['towerBtn_' + type];
      if (!btn) continue;
      const cost = data.towers[type].levels[0].cost;
      btn.setAttribute('aria-pressed', s.selectedBuild === type ? 'true' : 'false');
      btn.classList.toggle('is-selected', s.selectedBuild === type);
      btn.classList.toggle('is-poor', s.gold < cost);
      btn.dataset.cost = String(cost);
      const nameEl = btn.querySelector('.tb-name');
      const costEl = btn.querySelector('.tb-cost');
      if (nameEl) nameEl.textContent = data.towers[type].name;
      if (costEl) costEl.textContent = '$' + cost;
    }

    // tower info
    const selTower = s.selectedPlot !== null ? s.towers.find((t) => t.plot === s.selectedPlot) : null;
    let infoName = '未选择';
    let infoLevel = '—';
    let infoStats = '点击塔位建造；点击已有塔可查看、升级、出售或切换目标策略。';
    if (selTower) {
      const def = data.towers[selTower.type];
      infoName = def.name + ' ' + def.nameEn;
      infoLevel = 'Lv.' + selTower.level + '/3';
      infoStats = statLine(selTower.type, selTower.level);
      if (selTower.submerged) infoStats += ' · 高潮淹没中';
    } else if (s.selectedBuild) {
      const def = data.towers[s.selectedBuild];
      infoName = def.name + ' ' + def.nameEn;
      infoLevel = '建造预览';
      infoStats = statLine(s.selectedBuild, 1) + ' · 造价 $' + def.levels[0].cost;
    }
    els.infoName.textContent = infoName;
    els.infoLevel.textContent = infoLevel;
    els.infoStats.textContent = infoStats;

    const canAct = status === 'running';
    if (selTower) {
      const def = data.towers[selTower.type];
      const maxed = selTower.level >= def.levels.length;
      const nextCost = maxed ? 0 : def.levels[selTower.level].cost;
      els.upgrade.textContent = maxed ? '已满级' : '升级 $' + nextCost;
      els.upgrade.disabled = !(canAct && !maxed && s.gold >= nextCost);
      const refund = Math.floor(selTower.invested * rules.sellRefundPct / 100);
      els.sell.textContent = '出售 +$' + refund;
      els.sell.disabled = !canAct;
      els.policy.textContent = '目标: ' + (POLICY_LABELS[selTower.policy] || selTower.policy);
      els.policy.disabled = !(canAct && def.targeting !== 'pulse');
    } else {
      els.upgrade.textContent = '升级';
      els.upgrade.disabled = true;
      els.sell.textContent = '出售';
      els.sell.disabled = true;
      els.policy.textContent = '目标: 最前';
      els.policy.disabled = true;
    }

    // toast
    const toastVisible = Boolean(toastText) && s.tick <= toastUntil && status !== 'idle';
    els.toast.hidden = !toastVisible;
    if (toastVisible) els.toast.textContent = toastText;
  }

  function afterAction(before) {
    const next = engine.snapshot();
    handleEvents(before, next);
    renderFrame(0);
    sync();
    return next;
  }

  function wrap(fn) {
    return function () {
      const before = engine.snapshot();
      const result = fn.apply(null, arguments);
      afterAction(before);
      return result;
    };
  }

  function canvasPoint(ev) {
    const rect = els.board.getBoundingClientRect();
    const lx = (ev.clientX - rect.left) * (renderer.width / rect.width);
    const ly = (ev.clientY - rect.top) * (renderer.height / rect.height);
    return { x: lx, y: ly };
  }

  function plotClientPoint(i) {
    const rect = els.board.getBoundingClientRect();
    const p = data.map.plots[i];
    const lx = (p[0] + 0.5) * data.grid.tile;
    const ly = (p[1] + 0.5) * data.grid.tile;
    return { x: rect.left + (lx / renderer.width) * rect.width, y: rect.top + (ly / renderer.height) * rect.height };
  }
  function tileClientPoint(tx, ty) {
    const rect = els.board.getBoundingClientRect();
    const lx = (tx + 0.5) * data.grid.tile;
    const ly = (ty + 0.5) * data.grid.tile;
    return { x: rect.left + (lx / renderer.width) * rect.width, y: rect.top + (ly / renderer.height) * rect.height };
  }

  function bind() {
    els.board.addEventListener('click', (ev) => {
      if (!engine) return;
      Sound.init();
      const before = engine.snapshot();
      if (before.status !== 'running') return;
      const pt = canvasPoint(ev);
      const plot = renderer.plotFromPoint(pt.x, pt.y);
      if (plot !== null) engine.clickPlot(plot);
      else engine.deselect();
      afterAction(before);
    });

    els.start.addEventListener('click', wrap(() => engine.start()));
    els.pause.addEventListener('click', wrap(() => engine.setPaused(engine.snapshot().status === 'running')));
    els.call.addEventListener('click', wrap(() => engine.callWave()));
    els.restart.addEventListener('click', wrap(() => engine.restart()));
    els.upgrade.addEventListener('click', wrap(() => {
      const s = engine.snapshot();
      if (s.selectedPlot !== null) engine.upgrade(s.selectedPlot);
    }));
    els.sell.addEventListener('click', wrap(() => {
      const s = engine.snapshot();
      if (s.selectedPlot !== null) engine.sell(s.selectedPlot);
    }));
    els.policy.addEventListener('click', wrap(() => {
      const s = engine.snapshot();
      if (s.selectedPlot !== null) engine.cyclePolicy(s.selectedPlot);
    }));
    for (const type of data.towerOrder) {
      const btn = els['towerBtn_' + type];
      if (!btn) continue;
      btn.addEventListener('click', wrap(() => {
        const s = engine.snapshot();
        engine.selectBuild(s.selectedBuild === type ? null : type);
      }));
    }
    els.sound.addEventListener('click', () => {
      soundOn = !soundOn;
      Sound.setEnabled(soundOn);
      writeSound(soundOn);
      Sound.init();
      if (soundOn) Sound.play('click');
      sync();
    });

    window.addEventListener('keydown', (ev) => {
      if (!engine || ev.repeat) return;
      const tag = (ev.target && ev.target.tagName) || '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      let key = ev.key;
      if (key === 'Spacebar') key = ' ';
      Sound.init();
      const before = engine.snapshot();
      let handled = false;
      try { handled = engine.press(key); } catch (err) { handled = false; }
      if (!handled) return;
      ev.preventDefault();
      afterAction(before);
    });

    document.addEventListener('visibilitychange', () => { lastTs = 0; });
  }

  function frame(ts) {
    if (!engine) return;
    if (!lastTs) lastTs = ts;
    const dt = clamp(ts - lastTs, 0, 150);
    lastTs = ts;
    const snap0 = engine.snapshot();
    if (snap0.status === 'running') {
      acc += dt;
      let steps = 0;
      while (acc >= rules.tickMs && steps < 4) {
        acc -= rules.tickMs;
        const before = engine.snapshot();
        engine.stepTick();
        const after = engine.snapshot();
        handleEvents(before, after);
        steps += 1;
      }
      if (steps >= 4) acc = 0;
      renderFrame(clamp(acc / rules.tickMs, 0, 0.999));
      sync();
    } else {
      acc = 0;
      renderFrame(0);
      sync();
    }
    requestAnimationFrame(frame);
  }

  function boot() {
    els.board = $('board');
    els.overlay = $('overlay');
    els.overlayTitle = $('overlay-title');
    els.overlayDetail = $('overlay-detail');
    els.toast = $('toast');
    els.wave = $('hud-wave');
    els.tide = $('hud-tide');
    els.prep = $('hud-prep');
    els.gold = $('hud-gold');
    els.lives = $('hud-lives');
    els.score = $('hud-score');
    els.best = $('hud-best');
    els.kills = $('hud-kills');
    els.seed = $('hud-seed');
    els.start = $('btn-start');
    els.pause = $('btn-pause');
    els.call = $('btn-call');
    els.restart = $('btn-restart');
    els.sound = $('btn-sound');
    els.upgrade = $('btn-upgrade');
    els.sell = $('btn-sell');
    els.policy = $('btn-policy');
    els.infoName = $('tower-info-name');
    els.infoLevel = $('tower-info-level');
    els.infoStats = $('tower-info-stats');
    els.legend = $('legend');
    for (const type of ['bolt', 'frost', 'mortar', 'arc']) els['towerBtn_' + type] = $('tower-btn-' + type);
  }

  async function start() {
    boot();
    try {
      const [d, t] = await Promise.all([
        fetch('data/game.json', { cache: 'no-store' }).then((r) => { if (!r.ok) throw new Error('data/game.json HTTP ' + r.status); return r.json(); }),
        fetch('design/tokens.json', { cache: 'no-store' }).then((r) => { if (!r.ok) throw new Error('design/tokens.json HTTP ' + r.status); return r.json(); }),
      ]);
      if (!d || !d.grid || !d.map || !d.towers || !d.enemies || !d.waves || !d.rules) throw new Error('game.json 缺少必需字段');
      if (!t || !t.color || !t.color.amber) throw new Error('tokens.json 缺少 color 字段');
      data = d;
      tokens = t;
      rules = data.rules;
      document.body.classList.toggle('test-mode', testMode);
      applyTokens(tokens);
      const seedRaw = params.get('seed');
      const seedNum = seedRaw !== null && /^\d+$/.test(seedRaw) ? Number(seedRaw) : data.defaultSeed;
      soundOn = readSound();
      Sound.setEnabled(soundOn);
      engine = Engine.createEngine(data, {
        seed: seedNum,
        best: readBest(),
        testMode,
        onBest: (v) => { writeBest(v); },
      });
      renderer = Render.createRenderer(els.board, data, tokens);
      bind();
      renderFrame(0);
      sync();
      if (!testMode) requestAnimationFrame(frame);
    } catch (err) {
      bootError = String(err && err.message ? err.message : err);
      window.__TIDEFORGE_ERROR__ = bootError;
      try {
        els.overlay.hidden = false;
        els.overlayTitle.textContent = 'ERROR';
        els.overlayDetail.textContent = '初始化失败：' + bootError;
      } catch (e) { /* ignore */ }
    } finally {
      window.__TIDEFORGE__ = {
        version: Engine.VERSION,
        testMode,
        error: bootError,
        snapshot: () => engine.snapshot(),
        start: wrap(() => engine.start()),
        restart: wrap(() => engine.restart()),
        setPaused: wrap((v) => engine.setPaused(v)),
        callWave: wrap(() => engine.callWave()),
        build: wrap((p, t) => engine.build(p, t)),
        upgrade: wrap((p) => engine.upgrade(p)),
        sell: wrap((p) => engine.sell(p)),
        setPolicy: wrap((p, pol) => engine.setPolicy(p, pol)),
        cyclePolicy: wrap((p) => engine.cyclePolicy(p)),
        select: wrap((p) => engine.select(p)),
        selectBuild: wrap((t) => engine.selectBuild(t)),
        deselect: wrap(() => engine.deselect()),
        clickPlot: wrap((p) => engine.clickPlot(p)),
        press: wrap((k) => engine.press(k)),
        stepTicks: wrap((n) => engine.stepTicks(n)),
        loadScenario: (sc) => { clearToast(); const out = engine.loadScenario(sc); renderFrame(0); sync(); return out; },
        plotClientPoint,
        tileClientPoint,
      };
      window.__TIDEFORGE_READY__ = true;
    }
  }

  window.addEventListener('DOMContentLoaded', start);
})();
