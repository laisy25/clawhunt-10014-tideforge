/* Deterministic headless balance / winnability harness for TIDEFORGE.
 *
 *   node tools/balance_sim.mjs            # run the scripted good plan + low-only plan + idle plan
 *   node tools/balance_sim.mjs --verbose  # per-wave log
 *
 * It imports the reference engine directly (no browser, no network, no clock)
 * and plays fixed scripted build orders. Evidence that the published balance is
 * winnable with a sensible mixed strategy, that a low-route-only defence loses
 * to the high-tide waves, and that doing nothing loses.
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const Engine = require(path.join(__dirname, '..', 'src', 'engine.js'));
const DATA = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'game.json'), 'utf8'));

const VERBOSE = process.argv.includes('--verbose');

/* Mixed strategy: two opening bolts, high-tide anchors (13/18/19), a dual-route
 * frost (12), then mid-route arc/bolt and upgrades. */
const GOOD_PLAN = [
  ['build', 0, 'bolt'], ['build', 1, 'bolt'], ['build', 13, 'arc'], ['build', 18, 'bolt'],
  ['build', 19, 'mortar'], ['build', 12, 'frost'], ['build', 9, 'bolt'], ['build', 11, 'arc'],
  ['upgrade', 13], ['upgrade', 18], ['upgrade', 19], ['upgrade', 0], ['upgrade', 1],
  ['upgrade', 11], ['upgrade', 12], ['upgrade', 13], ['upgrade', 18], ['upgrade', 19],
  ['upgrade', 9], ['upgrade', 11], ['upgrade', 12],
];

/* Low-route-only defence: ignores the high-tide channel entirely. */
const LOW_ONLY_PLAN = [
  ['build', 0, 'bolt'], ['build', 1, 'bolt'], ['build', 4, 'frost'], ['build', 5, 'mortar'],
  ['build', 7, 'arc'], ['build', 6, 'mortar'], ['build', 3, 'bolt'], ['build', 8, 'bolt'],
  ['upgrade', 5], ['upgrade', 7], ['upgrade', 0], ['upgrade', 1], ['upgrade', 4],
  ['upgrade', 6], ['upgrade', 3], ['upgrade', 8], ['upgrade', 5], ['upgrade', 7],
];

function runPlan(plan, { callEarly = true, label = 'plan' } = {}) {
  const eng = Engine.createEngine(DATA, { seed: DATA.defaultSeed, testMode: true });
  eng.start();
  let idx = 0;
  let guard = 0;
  while (eng.snapshot().status === 'running' && guard < 8000) {
    guard += 1;
    let progressed = true;
    while (progressed && idx < plan.length) {
      progressed = false;
      const [kind, plot, type] = plan[idx];
      const snap = eng.snapshot();
      if (kind === 'build') {
        const cost = DATA.towers[type].levels[0].cost;
        if (snap.gold >= cost && !snap.towers.some((t) => t.plot === plot)) {
          if (eng.build(plot, type)) { idx += 1; progressed = true; }
        }
      } else {
        const tw = snap.towers.find((t) => t.plot === plot);
        if (tw && tw.level < 3) {
          const cost = DATA.towers[tw.type].levels[tw.level].cost;
          if (snap.gold >= cost && eng.upgrade(plot)) { idx += 1; progressed = true; }
        } else if (tw && tw.level >= 3) { idx += 1; progressed = true; }
      }
    }
    if (callEarly && eng.snapshot().phase === 'prep' && eng.snapshot().prepTicks > 0) eng.callWave();
    const before = eng.snapshot();
    eng.stepTick();
    const after = eng.snapshot();
    if (VERBOSE && after.wave !== before.wave && after.status === 'running') {
      console.log(`  [${label}] W${before.wave} clear @tick ${after.tick} lives=${after.lives} gold=${after.gold} leaked=${after.leaked}`);
    }
  }
  const snap = eng.snapshot();
  if (VERBOSE) {
    console.log(`  [${label}] status=${snap.status} wave=${snap.wave}/${snap.totalWaves} lives=${snap.lives} gold=${snap.gold} score=${snap.score} kills=${snap.kills} leaked=${snap.leaked} tick=${snap.tick} plan=${idx}/${plan.length}`);
    console.log('    towers:', snap.towers.map((t) => `${t.plot}:${t.type}L${t.level}`).join(' '));
  }
  return { status: snap.status, wave: snap.wave, lives: snap.lives, gold: snap.gold, score: snap.score, kills: snap.kills, leaked: snap.leaked, tick: snap.tick, plan: `${idx}/${plan.length}` };
}

const good = runPlan(GOOD_PLAN, { callEarly: true, label: 'good' });
const goodLate = runPlan(GOOD_PLAN, { callEarly: false, label: 'good-wait' });
const lowOnly = runPlan(LOW_ONLY_PLAN, { callEarly: true, label: 'low-only' });
const idle = runPlan([], { callEarly: false, label: 'idle' });

console.log('GOOD mixed  :', JSON.stringify(good));
console.log('GOOD wait   :', JSON.stringify(goodLate));
console.log('LOW-ONLY    :', JSON.stringify(lowOnly));
console.log('IDLE        :', JSON.stringify(idle));

const ok = good.status === 'victory' && good.lives > 0
  && goodLate.status === 'victory' && goodLate.lives > 0
  && lowOnly.status !== 'victory'
  && idle.status === 'gameover';
if (!ok) {
  console.error('BALANCE CHECK FAILED');
  process.exit(1);
}
console.log('BALANCE OK: mixed plan wins (early-call and wait), low-only loses to high tide, idle loses.');
