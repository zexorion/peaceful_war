"""Turn-based match state machine with trails, explosion sparks, laser flood-fill collapse, and popups."""

import math
import random

import config as C
from algo.circles import circle_midpoint, disc_midpoint
from algo.fill import fill_polygon
from algo.lines import line_bresenham
from world.physics import advance_projectile, predict_trajectory
from world.tank import Tank
from world.weapons import fire, next_weapon


class _Spark:
    """Lightweight explosion debris/spark particle rendered on Canvas."""

    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color")

    def __init__(self, x, y, vx, vy, life, color):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.life = life
        self.max_life = max(1, life)
        self.color = color

    def step(self):
        self.vy += C.GRAVITY * 0.75
        self.x += self.vx
        self.y += self.vy
        self.life -= 1


class GameState:
    """Central game state machine owning tanks, turns, projectiles, and FX."""

    PHASES = ("menu", "aim", "flying", "boom", "over")

    def __init__(self, terrain, seed=7, on_terrain_changed=None, initial_phase="menu"):
        """Initialize match state on top of terrain."""
        self.terrain = terrain
        self.initial_seed = seed
        self.on_terrain_changed = on_terrain_changed
        self.rng = random.Random(seed)
        self._recent_styles = [getattr(terrain, "style", None)]

        self.phase = initial_phase if initial_phase in self.PHASES else "menu"
        self.paused = False
        self.turn = 0
        self.total_turns = 1
        self.wind = 0
        self.tanks = []
        self.projectile = None
        self.winner = None
        self._tick = 0

        self._boom_center = None
        self._boom_radius = C.EXPLOSION_RADIUS
        self._boom_timer = 0
        self._boom_max_frames = C.EXPLOSION_FRAMES
        self._laser_beam = None  # (x0, y0, x1, y1)
        self._shake = (0, 0)
        self._sparks = []
        self._popups = []  # [x, y, text, color, life, max_life]

        self._init_match_entities()

    def _init_match_entities(self):
        """Spawn both tanks and clear transient effects."""
        self.turn = 0
        self.total_turns = 1
        self.wind = 0
        self.projectile = None
        self.winner = None
        self._boom_center = None
        self._boom_radius = C.EXPLOSION_RADIUS
        self._boom_timer = 0
        self._laser_beam = None
        self._shake = (0, 0)
        self._sparks.clear()
        self._popups.clear()
        self.paused = False

        self.tanks = [
            Tank(
                x=C.TANK_P1_X,
                angle=C.DEFAULT_ANGLE_P1,
                power=C.DEFAULT_POWER,
                hp=C.TANK_START_HP,
                color=C.P1,
            ),
            Tank(
                x=C.TANK_P2_X,
                angle=C.DEFAULT_ANGLE_P2,
                power=C.DEFAULT_POWER,
                hp=C.TANK_START_HP,
                color=C.P2,
            ),
        ]
        self._sync_tanks()

    def _sync_tanks(self):
        """Snap tanks to current terrain heights."""
        for tank in self.tanks:
            tank.sync_to_terrain(self.terrain)

    @property
    def active_tank(self):
        """Return the Tank whose turn it currently is."""
        return self.tanks[self.turn]

    def enter_phase(self, phase):
        """Transition into a valid GameState phase."""
        if phase not in self.PHASES:
            raise ValueError(f"Invalid phase: {phase}")
        self.phase = phase
        if phase != "boom":
            self._shake = (0, 0)

    def reset_match(self):
        """Restart the match cleanly with a fresh terrain seed and enter aim phase."""
        prev_seed = getattr(self.terrain, "seed", self.initial_seed)
        avoid = [s for s in self._recent_styles[-3:] if s is not None]
        fresh = None
        for attempt in range(28):
            next_seed = self.rng.randint(1, 999999)
            if next_seed == prev_seed:
                next_seed += 1
            candidate = type(self.terrain)(self.terrain.w, self.terrain.h, seed=next_seed)
            fresh = candidate
            cand_style = getattr(candidate, "style", None)
            if cand_style is None:
                break
            # Prefer unseen style across recent matches; fallback to avoiding just previous after 20 tries
            excluded = avoid if attempt < 20 else avoid[-1:]
            if cand_style not in excluded:
                break

        self.terrain.seed = fresh.seed
        if hasattr(fresh, "style"):
            self.terrain.style = fresh.style
            self._recent_styles.append(fresh.style)
            if len(self._recent_styles) > 4:
                self._recent_styles = self._recent_styles[-4:]
        self.terrain.heights = list(fresh.heights)
        if hasattr(self.terrain, "solid") and hasattr(fresh, "solid"):
            self.terrain.solid[:] = fresh.solid
        if self.on_terrain_changed is not None:
            self.on_terrain_changed()
        self._init_match_entities()
        self.enter_phase("aim")

    def _spawn_sparks(self, cx, cy, count=18, colors=(C.BOOM_CORE, C.BOOM_MID, C.BOOM_OUTER)):
        """Burst debris sparks radially from an impact point."""
        for _ in range(count):
            ang = self.rng.uniform(0.0, math.tau)
            spd = self.rng.uniform(1.2, 4.4)
            life = self.rng.randint(12, 24)
            col = self.rng.choice(colors)
            self._sparks.append(
                _Spark(cx, cy, math.cos(ang) * spd, math.sin(ang) * spd - 1.4, life, col)
            )

    def _add_damage_popup(self, tank, dmg):
        if dmg > 0:
            self._popups.append([float(tank.x), float(tank.y - 24), f"-{dmg}", (255, 110, 96), 42, 42])

    def trigger_laser(self, start, end, hit_tank_indices=None, hit_tank_idx=None):
        """Cut terrain along laser beam, collapse floating islands via flood-fill, and apply damage."""
        self._laser_beam = (start[0], start[1], end[0], end[1])
        self._boom_center = end
        self._boom_timer = 0
        self._boom_max_frames = C.LASER_FRAMES

        if hasattr(self.terrain, "cut_laser_and_collapse"):
            self.terrain.cut_laser_and_collapse(
                start[0], start[1], end[0], end[1], radius=C.LASER_CUT_RADIUS
            )
            self._sync_tanks()
            if self.on_terrain_changed is not None:
                self.on_terrain_changed()

        targets = []
        if hit_tank_indices:
            targets.extend(hit_tank_indices)
        elif hit_tank_idx is not None:
            targets.append(hit_tank_idx)

        for idx in targets:
            tank = self.tanks[idx]
            dealt = tank.take_damage(C.LASER_DAMAGE)
            self._add_damage_popup(tank, dealt)

        self._spawn_sparks(end[0], end[1], count=14, colors=(C.LASER_CORE, C.LASER_COLOR, C.BOOM_CORE))
        self.enter_phase("boom")

    def _trigger_explosion(self, cx, cy, kind="shell"):
        """Carve terrain crater, spawn sparks, deal radial splash damage, and start boom FX."""
        radius = C.ROCKET_RADIUS if kind == "rocket" else C.EXPLOSION_RADIUS
        max_dmg = C.MAX_ROCKET_DAMAGE if kind == "rocket" else C.MAX_SHELL_DAMAGE

        self._laser_beam = None
        self._boom_center = (int(cx), int(cy))
        self._boom_radius = radius
        self._boom_timer = 0
        self._boom_max_frames = C.EXPLOSION_FRAMES

        if hasattr(self.terrain, "carve"):
            self.terrain.carve(int(cx), int(cy), radius)
            if hasattr(self.terrain, "settle_floating_islands"):
                self.terrain.settle_floating_islands()
                self.terrain._refresh_heights(0, self.terrain.w - 1)
            self._sync_tanks()
            if self.on_terrain_changed is not None:
                self.on_terrain_changed()

        for tank in self.tanks:
            if not tank.alive:
                continue
            dist = math.hypot(tank.x - cx, (tank.y - 6) - cy)
            if dist < radius:
                dmg = max_dmg * (1.0 - dist / radius)
                dealt = tank.take_damage(dmg)
                self._add_damage_popup(tank, dealt)

        self._spawn_sparks(cx, cy, count=20)
        self.enter_phase("boom")

    def _finish_turn(self):
        """Check for winner or swap turns and refill active tank movement fuel."""
        p1_alive = self.tanks[0].alive
        p2_alive = self.tanks[1].alive
        if not p1_alive or not p2_alive:
            if p1_alive and not p2_alive:
                self.winner = 0
            elif p2_alive and not p1_alive:
                self.winner = 1
            else:
                self.winner = 1 - self.turn
            self.enter_phase("over")
            return

        self.turn = 1 - self.turn
        self.total_turns += 1
        self.active_tank.power = C.DEFAULT_POWER
        self.active_tank.reset_turn_fuel()
        self.enter_phase("aim")

    def update(self, inp, dt=1.0):
        """Advance state machine by one frame based on InputState."""
        self._tick += 1

        # Update transient sparks and damage popups
        for sp in self._sparks:
            sp.step()
        self._sparks = [sp for sp in self._sparks if sp.life > 0]

        for pop in self._popups:
            pop[1] -= 0.45
            pop[4] -= 1
        self._popups = [pop for pop in self._popups if pop[4] > 0]

        if inp.restart:
            self.reset_match()
            return

        if inp.pause_toggle and self.phase in ("aim", "flying", "boom"):
            self.paused = not self.paused
            return

        if self.paused:
            return

        if self.phase == "menu":
            if inp.confirm:
                self.enter_phase("aim")
            return

        if self.phase == "aim":
            tank = self.active_tank
            if inp.move_delta != 0.0:
                tank.move(inp.move_delta, self.terrain)
                if not tank.alive:
                    self._finish_turn()
                    return
            if inp.aim_delta != 0.0:
                tank.adjust_angle(inp.aim_delta * C.ANGLE_STEP * dt)
            if inp.power_delta != 0:
                tank.adjust_power(inp.power_delta * C.POWER_STEP)
            if inp.switch_weapon:
                tank.weapon = next_weapon(tank.weapon)
            if inp.fire:
                proj = fire(tank.weapon, tank, self)
                if proj is not None:
                    self.projectile = proj
                    self.enter_phase("flying")
            return

        if self.phase == "flying":
            if self.projectile is None:
                self._finish_turn()
                return
            kind = self.projectile.kind
            result = advance_projectile(
                self.projectile, self.terrain, self.tanks, wind=0, dt=dt
            )
            if result == "oob":
                self.projectile = None
                self._finish_turn()
            elif result is not None:
                self.projectile = None
                self._trigger_explosion(result[0], result[1], kind=kind)
            return

        if self.phase == "boom":
            self._boom_timer += 1
            if self._laser_beam is None:
                progress = self._boom_timer / max(1, self._boom_max_frames)
                mag = max(0, int(round(C.SHAKE_MAX * (1.0 - progress))))
                self._shake = (
                    self.rng.randint(-mag, mag) if mag > 0 else 0,
                    self.rng.randint(-mag, mag) if mag > 0 else 0,
                )
            else:
                self._shake = (0, 0)

            if self._boom_timer >= self._boom_max_frames:
                self._boom_center = None
                self._laser_beam = None
                self._shake = (0, 0)
                self._finish_turn()
            return

        if self.phase == "over":
            if inp.confirm or inp.restart:
                self.reset_match()

    def draw(self, cv):
        """Render dynamic gameplay entities (tanks, short aim guide, trails, projectiles, boom)."""
        ox, oy = self._shake if self.phase == "boom" else (0, 0)

        for idx, tank in enumerate(self.tanks):
            tank.draw(
                cv,
                ox=ox,
                oy=oy,
                is_active=(self.phase == "aim" and idx == self.turn),
                bob_tick=self._tick,
            )

        # Short fading aim guide right ahead of muzzle
        if self.phase == "aim":
            arc = predict_trajectory(self.active_tank, wind=0, steps=C.AIM_PREVIEW_STEPS)
            total = max(1, len(arc) - 1)
            for idx, (ax, ay) in enumerate(arc):
                if idx % 2 != 0:
                    continue
                if 0 <= ax < self.terrain.w and ay >= 0 and self.terrain.is_solid(ax, ay):
                    break
                fade = 1.0 - (idx / float(total)) * 0.72
                alpha = int(235 * fade)
                cv.blend_pixel(int(ax + ox), int(ay + oy), C.AIM, alpha)

        # Flying projectile + fading smoke/ember trail
        elif self.phase == "flying" and self.projectile is not None and self.projectile.alive:
            trail = self.projectile.trail
            tlen = max(1, len(trail))
            for i, (tx, ty) in enumerate(trail):
                frac = (i + 1) / float(tlen)
                tcol = C.ROCKET_COLOR if self.projectile.kind == "rocket" else (240, 240, 245)
                cv.blend_pixel(int(tx + ox), int(ty + oy), tcol, int(175 * frac))
                if self.projectile.kind == "rocket" and i % 2 == 0:
                    cv.blend_pixel(int(tx + ox), int(ty + oy + 1), C.BOOM_OUTER, int(110 * frac))

            px = self.projectile.x + ox
            py = self.projectile.y + oy
            if self.projectile.kind == "rocket":
                vx, vy = self.projectile.vx, self.projectile.vy
                spd = math.hypot(vx, vy)
                if spd > 1e-4:
                    ux, uy = vx / spd, vy / spd
                else:
                    ux, uy = 1.0, 0.0
                nx, ny = -uy, ux
                tri = [
                    (px + ux * 6.0, py + uy * 6.0),
                    (px - ux * 4.0 + nx * 3.0, py - uy * 4.0 + ny * 3.0),
                    (px - ux * 4.0 - nx * 3.0, py - uy * 4.0 - ny * 3.0),
                ]
                fill_polygon(cv, tri, C.ROCKET_COLOR)
                cv.set_pixel(int(round(tri[0][0])), int(round(tri[0][1])), C.BOOM_CORE)
            else:
                disc_midpoint(
                    cv,
                    int(round(px)),
                    int(round(py)),
                    2,
                    C.PROJECTILE_COLOR,
                )

        # Explosion / Laser FX
        elif self.phase == "boom" and self._boom_center is not None:
            if self._laser_beam is not None:
                x0, y0, x1, y1 = self._laser_beam
                fade = 1.0 - (self._boom_timer / max(1, self._boom_max_frames))
                if fade > 0.3:
                    line_bresenham(cv, x0 + ox, y0 + oy - 1, x1 + ox, y1 + oy - 1, C.LASER_COLOR)
                    line_bresenham(cv, x0 + ox, y0 + oy + 1, x1 + ox, y1 + oy + 1, C.LASER_COLOR)
                line_bresenham(cv, x0 + ox, y0 + oy, x1 + ox, y1 + oy, C.LASER_CORE)
                circle_midpoint(cv, x1 + ox, y1 + oy, max(2, int(6 * fade)), C.LASER_COLOR)
            else:
                cx, cy = self._boom_center
                t = self._boom_timer / max(1, self._boom_max_frames)
                if self._boom_timer < 4:
                    disc_midpoint(cv, cx + ox, cy + oy, max(4, int(self._boom_radius * 0.45)), C.BOOM_CORE)
                r1 = max(2, int(self._boom_radius * t))
                r2 = max(1, int(self._boom_radius * 0.68 * t))
                r3 = max(1, int(self._boom_radius * 0.36 * t))
                circle_midpoint(cv, cx + ox, cy + oy, r1, C.BOOM_OUTER)
                circle_midpoint(cv, cx + ox, cy + oy, r2, C.BOOM_MID)
                circle_midpoint(cv, cx + ox, cy + oy, r3, C.BOOM_CORE)

        # Debris sparks rendered in any phase
        for sp in self._sparks:
            alpha = int(245 * (sp.life / float(sp.max_life)))
            cv.blend_pixel(int(round(sp.x + ox)), int(round(sp.y + oy)), sp.color, alpha)

    def popup_texts(self):
        """Return floating damage numbers as Display text tuples."""
        return [
            (text, int(round(x)), int(round(y)), col, 10, "center")
            for x, y, text, col, _life, _max in self._popups
        ]

    def hud_texts(self):
        """Return fallback text tuples (used when running without Task 4 HUD)."""
        p1 = self.tanks[0]
        p2 = self.tanks[1]
        active = self.active_tank

        p1_col = C.P1 if self.turn == 0 else C.DIM
        p2_col = C.P2 if self.turn == 1 else C.DIM

        texts = [
            (f"P1 HP:{p1.hp}", 12, 10, p1_col, 10, "topleft"),
            (f"P2 HP:{p2.hp}", C.WIDTH - 12, 10, p2_col, 10, "topright"),
            (
                f"ANG {int(round(active.angle))}  POW {active.power}  FUEL {int(round(active.fuel))}",
                12,
                C.HEIGHT - 10,
                C.INK,
                10,
                "bottomleft",
            ),
            (active.weapon.upper(), C.WIDTH - 12, C.HEIGHT - 10, C.INK, 10, "bottomright"),
        ]
        texts.extend(self.popup_texts())
        return texts
