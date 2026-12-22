"""Independent Python oracle for TIDEFORGE.

Re-implements the deterministic tick rules from task/TASK.md §5 without
importing or sharing any code with the reference solution. The verifier compares
this oracle's snapshots against the browser's `window.__TIDEFORGE__.snapshot()`
tick by tick (B11).

Only the rule set is shared (as any independent implementation must); the code,
data structures and control flow are written from scratch in Python.
"""
from __future__ import annotations

import math

MASK = 0xFFFFFFFF
POLICIES = ("first", "last", "strongest", "weakest")


def _round_half_up(x: float) -> int:
    """JavaScript Math.round for non-negative values."""
    return int(math.floor(x + 0.5))


def mulberry32(seed: int):
    a = seed & MASK

    def rnd() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & MASK
        t = a
        t = ((t ^ (t >> 15)) * (1 | t)) & MASK
        t = ((t + (((t ^ (t >> 7)) * (61 | t)) & MASK)) & MASK) ^ t
        return ((t ^ (t >> 14)) & MASK) / 4294967296.0

    return rnd


class Oracle:
    def __init__(self, data: dict, seed: int | None = None, best: int = 0):
        self.data = data
        self.grid = data["grid"]
        self.tile = self.grid["tile"]
        self.rules = data["rules"]
        self.towers_def = data["towers"]
        self.enemies_def = data["enemies"]
        self.waves = data["waves"]
        self.plot_defs = data["map"]["plots"]
        self.tide_plot_set = set(data["map"]["tidePlots"])
        self.core = data["map"]["core"]
        self.tower_order = data.get("towerOrder") or list(self.towers_def.keys())
        self.paths = {}
        for key, pts in data["map"]["paths"].items():
            pix = [((x + 0.5) * self.tile, (y + 0.5) * self.tile) for x, y in pts]
            segs = []
            total = 0.0
            for i in range(len(pix) - 1):
                ax, ay = pix[i]
                bx, by = pix[i + 1]
                length = math.sqrt((bx - ax) ** 2 + (by - ay) ** 2)
                segs.append((ax, ay, bx, by, total, length))
                total += length
            self.paths[key] = {"pts": pix, "segs": segs, "length": total}
        self.plot_px = [((x + 0.5) * self.tile, (y + 0.5) * self.tile) for x, y in self.plot_defs]

        self.seed = self._norm_seed(seed, data["defaultSeed"])
        self.rng = mulberry32(self.seed)
        self.tick = 0
        self.status = "idle"
        self.phase = "prep"
        self.wave = 1
        self.tide = self.waves[0]["tide"]
        self.prep_ticks = self.rules["initialPrepTicks"]
        self.wave_start_tick = 0
        self.gold = self.rules["startGold"]
        self.lives = self.rules["startLives"]
        self.score = 0
        self.best = best
        self.kills = 0
        self.leaked = 0
        self.next_enemy_id = 1
        self.towers: dict[int, dict] = {}
        self.enemies: list[dict] = []
        self.schedule: list[dict] = []
        self.spawned_count = 0
        self.selected_plot = None
        self.selected_build = None
        self.last_event = None

    # ───────────── helpers ─────────────
    @staticmethod
    def _norm_seed(v, fallback):
        try:
            n = float(v)
        except (TypeError, ValueError):
            return int(fallback) & MASK
        if not math.isfinite(n):
            return int(fallback) & MASK
        return int(n) & MASK

    def _enemy_pos(self, e):
        path = self.paths.get(self.tide) or self.paths["low"]
        d = max(0.0, min(e["dist"], path["length"]))
        for x0, y0, x1, y1, start, length in path["segs"]:
            if d <= start + length:
                t = 0.0 if length == 0 else (d - start) / length
                return x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        x0, y0, x1, y1, start, length = path["segs"][-1]
        return x1, y1

    @staticmethod
    def _in_range(px, py, rng, ex, ey):
        dx = ex - px
        dy = ey - py
        return dx * dx + dy * dy <= rng * rng

    def _is_submerged(self, plot):
        return self.tide == "high" and plot in self.tide_plot_set

    def _update_best(self):
        if self.score > self.best:
            self.best = self.score

    # ───────────── actions ─────────────
    def reset_game(self, event):
        self.tick = 0
        self.status = "running"
        self.phase = "prep"
        self.wave = 1
        self.tide = self.waves[0]["tide"]
        self.prep_ticks = self.rules["initialPrepTicks"]
        self.wave_start_tick = 0
        self.gold = self.rules["startGold"]
        self.lives = self.rules["startLives"]
        self.score = 0
        self.kills = 0
        self.leaked = 0
        self.next_enemy_id = 1
        self.towers = {}
        self.enemies = []
        self.schedule = []
        self.spawned_count = 0
        self.selected_plot = None
        self.selected_build = None
        self.rng = mulberry32(self.seed)
        self.last_event = event

    def start(self):
        if self.status == "running":
            return self.snapshot()
        if self.status == "paused":
            self.status = "running"
            self.last_event = "resume"
            return self.snapshot()
        self.reset_game("start")
        return self.snapshot()

    def restart(self):
        self.reset_game("restart")
        return self.snapshot()

    def set_paused(self, paused: bool) -> bool:
        if paused and self.status == "running":
            self.status = "paused"
            self.last_event = "pause"
            return True
        if not paused and self.status == "paused":
            self.status = "running"
            self.last_event = "resume"
            return True
        return False

    def build(self, plot: int, type_: str) -> bool:
        if self.status != "running":
            return False
        if not isinstance(plot, int) or plot < 0 or plot >= len(self.plot_defs):
            return False
        if type_ not in self.towers_def or plot in self.towers:
            return False
        if self._is_submerged(plot):
            return False
        defn = self.towers_def[type_]
        cost = defn["levels"][0]["cost"]
        if self.gold < cost:
            return False
        self.gold -= cost
        self.towers[plot] = {"plot": plot, "type": type_, "level": 1, "policy": defn["defaultPolicy"],
                             "cooldown": 0, "invested": cost}
        self.last_event = "build"
        return True

    def upgrade(self, plot: int) -> bool:
        if self.status != "running":
            return False
        t = self.towers.get(plot)
        if not t:
            return False
        defn = self.towers_def[t["type"]]
        if t["level"] >= len(defn["levels"]):
            return False
        cost = defn["levels"][t["level"]]["cost"]
        if self.gold < cost:
            return False
        self.gold -= cost
        t["level"] += 1
        t["invested"] += cost
        self.last_event = "upgrade"
        return True

    def sell(self, plot: int) -> int:
        if self.status != "running":
            return 0
        t = self.towers.get(plot)
        if not t:
            return 0
        refund = (t["invested"] * self.rules["sellRefundPct"]) // 100
        self.gold += refund
        del self.towers[plot]
        if self.selected_plot == plot:
            self.selected_plot = None
        self.last_event = "sell"
        return refund

    def set_policy(self, plot: int, policy: str) -> bool:
        if self.status != "running":
            return False
        t = self.towers.get(plot)
        if not t or policy not in POLICIES:
            return False
        if self.towers_def[t["type"]]["targeting"] == "pulse":
            return False
        t["policy"] = policy
        self.last_event = "policy"
        return True

    def call_wave(self) -> int:
        if self.status != "running" or self.phase != "prep":
            return 0
        bonus = max(0, int(self.rules.get("earlyCallScore") or 0))
        self.score += bonus
        if bonus > 0:
            self._update_best()
        self.prep_ticks = 0
        self._begin_wave(self.tick + 1)
        self.last_event = "call_wave"
        return bonus

    # ───────────── waves ─────────────
    def _build_schedule(self, start_tick):
        w = self.waves[self.wave - 1]
        events = []
        for gi, g in enumerate(w["groups"]):
            for i in range(g["count"]):
                events.append({"tick": start_tick + g["delayTicks"] + i * g["intervalTicks"],
                               "enemy": g["enemy"], "gi": gi, "i": i})
        events.sort(key=lambda e: (e["tick"], e["gi"], e["i"]))
        self.schedule = events
        self.spawned_count = 0

    def _begin_wave(self, start_tick):
        self.phase = "wave"
        self.wave_start_tick = start_tick
        self.tide = self.waves[self.wave - 1]["tide"]
        self._build_schedule(start_tick)
        self.last_event = "wave_start"

    def _spawn(self, type_, wave_number):
        base = self.enemies_def[type_]
        hp = _round_half_up(base["hp"] * self.waves[wave_number - 1]["hpMult"])
        e = {"id": self.next_enemy_id, "type": type_, "hp": hp, "maxHp": hp,
             "dist": 0.0, "slowPct": 0, "slowTicks": 0}
        self.next_enemy_id += 1
        self.enemies.append(e)
        return e

    # ───────────── combat ─────────────
    def _acquire(self, tower):
        defn = self.towers_def[tower["type"]]
        stats = defn["levels"][tower["level"] - 1]
        px, py = self.plot_px[tower["plot"]]
        best = None
        for e in self.enemies:
            ex, ey = self._enemy_pos(e)
            if not self._in_range(px, py, stats["range"], ex, ey):
                continue
            if best is None:
                best = e
                continue
            pol = tower["policy"]
            if pol == "last":
                better = e["dist"] < best["dist"]
            elif pol == "strongest":
                better = e["hp"] > best["hp"]
            elif pol == "weakest":
                better = e["hp"] < best["hp"]
            else:
                better = e["dist"] > best["dist"]
            if better:
                best = e
        return best

    def _deal(self, e, raw):
        defn = self.enemies_def[e["type"]]
        dealt = max(1, raw - int(defn.get("armor", 0)))
        e["hp"] -= dealt
        if e["hp"] <= 0:
            if e in self.enemies:
                self.enemies.remove(e)
            self.gold += int(defn.get("bounty", 0))
            self.score += int(defn.get("bounty", 0))
            self.kills += 1
            self.last_event = "kill"
            self._update_best()
            return True
        return False

    def _fire(self, tower, target):
        defn = self.towers_def[tower["type"]]
        stats = defn["levels"][tower["level"] - 1]
        px, py = self.plot_px[tower["plot"]]
        kind = defn["targeting"]
        if kind == "pulse":
            targets = [e for e in self.enemies if self._in_range(px, py, stats["range"], *self._enemy_pos(e))]
            if not targets:
                return False
            for e in targets:
                if not self.enemies_def[e["type"]].get("slowImmune"):
                    e["slowPct"] = max(e["slowPct"], stats["slowPct"])
                    e["slowTicks"] = max(e["slowTicks"], stats["slowTicks"])
                self._deal(e, stats["damage"])
            return True
        if target is None:
            return False
        if kind == "single":
            raw = stats["damage"]
            if defn.get("critChance") and self.rng() < defn["critChance"]:
                raw = _round_half_up(raw * defn["critMult"])
            self._deal(target, raw)
            return True
        if kind == "splash":
            tx, ty = self._enemy_pos(target)
            radius = stats["splashRadius"]
            targets = [e for e in self.enemies if self._in_range(tx, ty, radius, *self._enemy_pos(e))]
            for e in targets:
                self._deal(e, stats["damage"])
            return True
        if kind == "chain":
            targets = [target]
            prev = self._enemy_pos(target)
            for _ in range(1, stats["chainCount"]):
                best = None
                best_pos = None
                best_d2 = None
                for e in self.enemies:
                    if e in targets:
                        continue
                    pos = self._enemy_pos(e)
                    dx = pos[0] - prev[0]
                    dy = pos[1] - prev[1]
                    d2 = dx * dx + dy * dy
                    if d2 > stats["chainRange"] ** 2:
                        continue
                    if best is None or d2 < best_d2 or (d2 == best_d2 and e["id"] < best["id"]):
                        best = e
                        best_pos = pos
                        best_d2 = d2
                if best is None:
                    break
                targets.append(best)
                prev = best_pos
            raw = float(stats["damage"])
            for e in targets:
                self._deal(e, _round_half_up(raw))
                raw *= defn["chainFalloff"]
            return True
        return False

    def step_tick(self) -> bool:
        if self.status != "running":
            return False
        self.tick += 1
        self.last_event = None

        # 1. prep countdown -> wave start
        if self.phase == "prep":
            self.prep_ticks = max(0, self.prep_ticks - 1)
            if self.prep_ticks == 0:
                self._begin_wave(self.tick + 1)

        # 2. spawn
        for ev in self.schedule:
            if ev["tick"] == self.tick:
                self._spawn(ev["enemy"], self.wave)
                self.spawned_count += 1
                self.last_event = "spawn"

        # 3. towers in ascending plot order
        for p in range(len(self.plot_px)):
            t = self.towers.get(p)
            if not t:
                continue
            if self._is_submerged(p):
                continue
            if t["cooldown"] > 0:
                t["cooldown"] -= 1
            if t["cooldown"] != 0:
                continue
            defn = self.towers_def[t["type"]]
            stats = defn["levels"][t["level"] - 1]
            px, py = self.plot_px[p]
            target = None
            if defn["targeting"] == "pulse":
                for e in self.enemies:
                    if self._in_range(px, py, stats["range"], *self._enemy_pos(e)):
                        target = e
                        break
            else:
                target = self._acquire(t)
            if target is not None and self._fire(t, target):
                t["cooldown"] = stats["cooldownTicks"]

        # 4. movement
        path = self.paths[self.tide]
        for e in list(self.enemies):
            base = self.enemies_def[e["type"]]
            factor = (100 - e["slowPct"]) / 100.0 if e["slowTicks"] > 0 else 1.0
            e["dist"] += base["speed"] * factor
            if e["dist"] >= path["length"]:
                if e in self.enemies:
                    self.enemies.remove(e)
                self.lives = max(0, self.lives - int(base["leak"]))
                self.leaked += 1
                self.last_event = "leak"

        # 5. defeat before wave clear
        if self.lives <= 0:
            self.status = "gameover"
            self.last_event = "gameover"
            self._update_best()
            return True

        # 6. slow decay
        for e in self.enemies:
            if e["slowTicks"] > 0:
                e["slowTicks"] -= 1
                if e["slowTicks"] == 0:
                    e["slowPct"] = 0

        # 7. wave clear / victory
        if self.phase == "wave" and self.spawned_count == len(self.schedule) and not self.enemies:
            self.score += self.rules["waveClearBonus"]
            self.gold += self.rules["waveClearBonus"]
            self.last_event = "wave_clear"
            self._update_best()
            self.wave += 1
            if self.wave > len(self.waves):
                self.wave = len(self.waves)
                self.score += self.lives * self.rules["victoryLifeBonus"]
                self.status = "victory"
                self.last_event = "victory"
                self._update_best()
                return True
            self.phase = "prep"
            self.prep_ticks = self.rules["waveGapTicks"]
            self.tide = self.waves[self.wave - 1]["tide"]
            self.schedule = []
            self.spawned_count = 0
        return True

    def step_ticks(self, n: int) -> int:
        done = 0
        while done < n and self.status == "running":
            self.step_tick()
            done += 1
        return done

    # ───────────── scenario ─────────────
    @staticmethod
    def _cumulative_cost(towers_def, type_, level):
        return sum(lv["cost"] for lv in towers_def[type_]["levels"][:level])

    def load_scenario(self, sc: dict):
        sc = sc or {}
        seed = self._norm_seed(sc["seed"], self.seed) if "seed" in sc else self.seed
        wave = min(len(self.waves), max(1, int(sc.get("wave") or 1)))
        phase = "wave" if sc.get("phase") == "wave" else "prep"
        tick = max(0, int(sc.get("tick") or 0))
        tide = sc["tide"] if sc.get("tide") in ("low", "high") else self.waves[wave - 1]["tide"]
        status = sc["status"] if sc.get("status") in ("idle", "running", "paused", "gameover", "victory") else "running"
        self.seed = seed
        self.rng = mulberry32(seed)
        self.status = status
        self.phase = phase
        self.tick = tick
        self.wave = wave
        self.tide = tide
        self.prep_ticks = max(0, int(sc["prepTicks"])) if "prepTicks" in sc else (
            self.rules["initialPrepTicks"] if phase == "prep" else 0)
        self.wave_start_tick = max(0, int(sc["waveStartTick"])) if "waveStartTick" in sc else (
            tick + 1 if phase == "wave" else tick)
        self.gold = int(sc["gold"]) if "gold" in sc else self.rules["startGold"]
        self.lives = max(0, int(sc["lives"])) if "lives" in sc else self.rules["startLives"]
        self.score = max(0, int(sc["score"])) if "score" in sc else 0
        self.kills = max(0, int(sc["kills"])) if "kills" in sc else 0
        self.leaked = max(0, int(sc["leaked"])) if "leaked" in sc else 0

        self.towers = {}
        for spec in sc.get("towers") or []:
            if not spec or spec.get("type") not in self.towers_def:
                continue
            plot = int(spec["plot"])
            if plot < 0 or plot >= len(self.plot_defs) or plot in self.towers:
                continue
            defn = self.towers_def[spec["type"]]
            level = min(len(defn["levels"]), max(1, int(spec.get("level") or 1)))
            policy = spec.get("policy") if (defn["targeting"] != "pulse" and spec.get("policy") in POLICIES) else defn["defaultPolicy"]
            invested = int(spec["invested"]) if "invested" in spec else self._cumulative_cost(self.towers_def, spec["type"], level)
            self.towers[plot] = {"plot": plot, "type": spec["type"], "level": level, "policy": policy,
                                 "cooldown": max(0, int(spec.get("cooldown") or 0)), "invested": invested}

        self.enemies = []
        max_id = 0
        for spec in sc.get("enemies") or []:
            if not spec or spec.get("type") not in self.enemies_def:
                continue
            base = self.enemies_def[spec["type"]]
            max_hp = int(spec["maxHp"]) if "maxHp" in spec else _round_half_up(base["hp"] * self.waves[wave - 1]["hpMult"])
            eid = int(spec["id"]) if "id" in spec else max_id + 1
            max_id = max(max_id, eid)
            self.enemies.append({
                "id": eid,
                "type": spec["type"],
                "hp": int(spec["hp"]) if "hp" in spec else max_hp,
                "maxHp": max_hp,
                "dist": float(spec.get("dist") or 0),
                "slowPct": max(0, min(100, int(spec.get("slowPct") or 0))),
                "slowTicks": max(0, int(spec.get("slowTicks") or 0)),
            })
        self.enemies.sort(key=lambda e: e["id"])
        self.next_enemy_id = int(sc["nextEnemyId"]) if "nextEnemyId" in sc else max_id + 1

        self.selected_plot = int(sc["selectedPlot"]) if sc.get("selectedPlot") is not None else None
        self.selected_build = sc.get("selectedBuild") if sc.get("selectedBuild") in self.towers_def else None
        self.last_event = sc["lastEvent"] if "lastEvent" in sc else "scenario"
        self.schedule = []
        self.spawned_count = 0
        if phase == "wave":
            self._build_schedule(self.wave_start_tick)
        return self.snapshot()

    # ───────────── snapshot ─────────────
    def snapshot(self):
        towers = []
        for p in range(len(self.plot_px)):
            t = self.towers.get(p)
            if not t:
                continue
            towers.append({"plot": p, "type": t["type"], "level": t["level"], "policy": t["policy"],
                           "cooldown": t["cooldown"], "invested": t["invested"],
                           "submerged": self._is_submerged(p)})
        enemies = []
        for e in sorted(self.enemies, key=lambda x: x["id"]):
            x, y = self._enemy_pos(e)
            enemies.append({"id": e["id"], "type": e["type"], "hp": e["hp"], "maxHp": e["maxHp"],
                            "dist": e["dist"], "x": x, "y": y,
                            "slowPct": e["slowPct"], "slowTicks": e["slowTicks"]})
        plots = []
        for i, (x, y) in enumerate(self.plot_defs):
            t = self.towers.get(i)
            plots.append({"x": x, "y": y, "tidePlot": i in self.tide_plot_set,
                          "submerged": self._is_submerged(i), "tower": t["type"] if t else None})
        return {
            "version": "1.0", "status": self.status, "phase": self.phase, "tick": self.tick,
            "seed": self.seed, "wave": self.wave, "totalWaves": len(self.waves), "tide": self.tide,
            "prepTicks": self.prep_ticks, "waveStartTick": self.wave_start_tick,
            "gold": self.gold, "lives": self.lives, "maxLives": self.rules["startLives"],
            "score": self.score, "best": self.best, "kills": self.kills, "leaked": self.leaked,
            "nextEnemyId": self.next_enemy_id, "selectedPlot": self.selected_plot,
            "selectedBuild": self.selected_build, "towers": towers, "enemies": enemies,
            "plots": plots, "lastEvent": self.last_event,
        }
