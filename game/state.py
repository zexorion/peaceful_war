"""Turn-based match state machine (MENU -> AIM -> FLYING -> BOOM -> AIM/OVER)."""

import math
import random

import config as C
from algo.lines import line_bresenham
from world.physics import advance_projectile, predict_trajectory
from world.tank import Tank
from world.weapons import fire, next_weapon

try:
    from algo.lines import line_dda_dotted as _line_dda_dotted
except ImportError:
    _line_dda_dotted = None

try:
    from algo.circles import circle_midpoint as _circle_midpoint
    from algo.circles import disc_midpoint as _disc_midpoint
except ImportError:
    _circle_midpoint = None
    _disc_midpoint = None


def _draw_circle(cv, cx, cy, r, color):
    """Draw circle outline using Task 1 midpoint circle or rect fallback."""
    if _circle_midpoint is not None:
        _circle_midpoint(cv, cx, cy, r, color)
    elif r > 0:
        x0, y0 = int(cx - r), int(cy - r)
        x1, y1 = int(cx + r), int(cy + r)
        cv.hline(x0, x1, y0, color)
        cv.hline(x0, x1, y1, color)
        cv.vline(x0, y0, y1, color)
        cv.vline(x1, y0, y1, color)


def _draw_disc(cv, cx, cy, r, color):
    """Draw filled circle using Task 1 midpoint disc or rect fallback."""
    if _disc_midpoint is not None:
        _disc_midpoint(cv, cx, cy, r, color)
    else:
        r = max(1, int(r))
        cv.rect(int(cx - r), int(cy - r), r * 2, r * 2, color)


def _draw_dotted_segment(cv, x0, y0, x1, y1, color):
    """Draw dotted trajectory segment using Task 1 DDA or midpoint fallback."""
    if _line_dda_dotted is not None:
        _line_dda_dotted(cv, x0, y0, x1, y1, color, gap=C.AIM_PREVIEW_DOT_STEP)
    else:
        cv.set_pixel(int(x0), int(y0), color)


class GameState:
    """Central game state machine owning tanks, turns, wind, projectile, and boom FX."""

    PHASES = ("menu", "aim", "flying", "boom", "over")

    def __init__(self, terrain, seed=7, on_terrain_changed=None, initial_phase="menu"):
        """Initialize match state on top of terrain."""
        self.terrain = terrain
        self.initial_seed = seed
        self.on_terrain_changed = on_terrain_changed
        self.rng = random.Random(seed)

        self.phase = initial_phase if initial_phase in self.PHASES else "menu"
        self.paused = False
        self.turn = 0
        self.total_turns = 1
        self.wind = 0
        self.tanks = []
        self.projectile = None
        self.winner = None

        self._boom_center = None
        self._boom_timer = 0
        self._boom_max_frames = C.EXPLOSION_FRAMES
        self._laser_beam = None  # (x0, y0, x1, y1)
        self._shake = (0, 0)

        self._init_match_entities()

    def _init_match_entities(self):
        """Spawn both tanks, reset wind, and clear transient effects."""
        self.turn = 0
        self.total_turns = 1
        self.projectile = None
        self.winner = None
        self._boom_center = None
        self._boom_timer = 0
        self._laser_beam = None
        self._shake = (0, 0)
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
        self.wind = self.rng.randint(C.WIND_MIN, C.WIND_MAX)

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
        """Restart the match cleanly and enter the aim phase."""
        if hasattr(self.terrain, "__init__"):
            # Re-generate fresh terrain heights if possible, preserving dimensions
            fresh = type(self.terrain)(self.terrain.w, self.terrain.h, seed=self.initial_seed)
            self.terrain.heights = list(fresh.heights)
            if self.on_terrain_changed is not None:
                self.on_terrain_changed()
        self._init_match_entities()
        self.enter_phase("aim")

    def trigger_laser(self, start, end, hit_tank_idx=None):
        """Apply immediate laser hit and enter the boom display phase."""
        self._laser_beam = (start[0], start[1], end[0], end[1])
        self._boom_center = end
        self._boom_timer = 0
        self._boom_max_frames = C.LASER_FRAMES

        if hit_tank_idx is not None:
            self.tanks[hit_tank_idx].take_damage(C.LASER_DAMAGE)

        self.enter_phase("boom")

    def _trigger_explosion(self, cx, cy):
        """Carve terrain crater, deal radial splash damage, and start boom FX."""
        self._laser_beam = None
        self._boom_center = (int(cx), int(cy))
        self._boom_timer = 0
        self._boom_max_frames = C.EXPLOSION_FRAMES

        if hasattr(self.terrain, "carve"):
            self.terrain.carve(int(cx), int(cy), C.EXPLOSION_RADIUS)
            self._sync_tanks()
            if self.on_terrain_changed is not None:
                self.on_terrain_changed()

        for tank in self.tanks:
            if not tank.alive:
                continue
            dist = math.hypot(tank.x - cx, (tank.y - 6) - cy)
            if dist < C.EXPLOSION_RADIUS:
                dmg = C.MAX_SHELL_DAMAGE * (1.0 - dist / C.EXPLOSION_RADIUS)
                tank.take_damage(dmg)

        self.enter_phase("boom")

    def _finish_turn(self):
        """Check for winner or swap turns and randomize wind."""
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
        self.wind = self.rng.randint(C.WIND_MIN, C.WIND_MAX)
        self.enter_phase("aim")

    def update(self, inp, dt=1.0):
        """Advance state machine by one frame based on InputState."""
        if inp.restart and self.phase in ("aim", "over", "paused"):
            self.reset_match()
            return

        if inp.pause_toggle and self.phase in ("aim", "flying", "boom"):
            self.paused = not self.paused
            return

        if self.paused:
            if inp.restart:
                self.reset_match()
            return

        if self.phase == "menu":
            if inp.confirm:
                self.enter_phase("aim")
            return

        if self.phase == "aim":
            tank = self.active_tank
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
            result = advance_projectile(
                self.projectile, self.terrain, self.tanks, self.wind, dt=dt
            )
            if result == "oob":
                self.projectile = None
                self._finish_turn()
            elif result is not None:
                self.projectile = None
                self._trigger_explosion(result[0], result[1])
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
        """Render dynamic gameplay entities (tanks, aim arc, projectile, boom) onto Canvas."""
        ox, oy = self._shake if self.phase == "boom" else (0, 0)

        for idx, tank in enumerate(self.tanks):
            tank.draw(cv, ox=ox, oy=oy, is_active=(self.phase == "aim" and idx == self.turn))

        if self.phase == "aim":
            arc = predict_trajectory(self.active_tank, self.wind, steps=C.AIM_PREVIEW_STEPS)
            for i in range(0, len(arc) - 1, 2):
                x0, y0 = arc[i]
                x1, y1 = arc[i + 1]
                _draw_dotted_segment(cv, x0 + ox, y0 + oy, x1 + ox, y1 + oy, C.AIM)

        elif self.phase == "flying" and self.projectile is not None and self.projectile.alive:
            _draw_disc(
                cv,
                int(round(self.projectile.x + ox)),
                int(round(self.projectile.y + oy)),
                2,
                C.PROJECTILE_COLOR,
            )

        elif self.phase == "boom" and self._boom_center is not None:
            if self._laser_beam is not None:
                x0, y0, x1, y1 = self._laser_beam
                line_bresenham(cv, x0 + ox, y0 + oy, x1 + ox, y1 + oy, C.LASER_COLOR)
                _draw_circle(cv, x1 + ox, y1 + oy, 4, C.BOOM_CORE)
            else:
                cx, cy = self._boom_center
                t = self._boom_timer / max(1, self._boom_max_frames)
                r1 = max(2, int(C.EXPLOSION_RADIUS * t))
                r2 = max(1, int(C.EXPLOSION_RADIUS * 0.65 * t))
                r3 = max(1, int(C.EXPLOSION_RADIUS * 0.35 * t))
                _draw_circle(cv, cx + ox, cy + oy, r1, C.BOOM_OUTER)
                _draw_circle(cv, cx + ox, cy + oy, r2, C.BOOM_MID)
                _draw_circle(cv, cx + ox, cy + oy, r3, C.BOOM_CORE)

    def hud_texts(self):
        """Return display text tuples for the current phase (unaffected by screen shake)."""
        p1 = self.tanks[0]
        p2 = self.tanks[1]
        active = self.active_tank

        p1_col = C.P1 if self.turn == 0 else C.DIM
        p2_col = C.P2 if self.turn == 1 else C.DIM

        if self.wind > 0:
            wind_str = f"WIND +{self.wind} >"
        elif self.wind < 0:
            wind_str = f"< WIND {self.wind}"
        else:
            wind_str = "WIND 0"

        texts = [
            (f"P1 HP:{p1.hp}", 12, 10, p1_col, 10, "topleft"),
            (f"P2 HP:{p2.hp}", C.WIDTH - 12, 10, p2_col, 10, "topright"),
            (wind_str, C.WIDTH // 2, 10, C.INK, 10, "midtop"),
            (
                f"ANG {int(round(active.angle))}  POW {active.power}",
                12,
                C.HEIGHT - 10,
                C.INK,
                10,
                "bottomleft",
            ),
            (active.weapon.upper(), C.WIDTH - 12, C.HEIGHT - 10, C.INK, 10, "bottomright"),
        ]

        if self.phase == "menu":
            texts.extend([
                ("PEACEFUL WAR", C.WIDTH // 2, C.HEIGHT // 2 - 24, C.INK, 20, "center"),
                ("PRESS ENTER OR SPACE TO PLAY", C.WIDTH // 2, C.HEIGHT // 2 + 8, C.P1, 12, "center"),
            ])
        elif self.paused:
            texts.extend([
                ("PAUSED", C.WIDTH // 2, C.HEIGHT // 2 - 14, C.INK, 18, "center"),
                ("ESC: RESUME  R: RESTART", C.WIDTH // 2, C.HEIGHT // 2 + 12, C.DIM, 10, "center"),
            ])
        elif self.phase == "over":
            win_label = f"PLAYER {self.winner + 1} WINS!"
            win_col = C.P1 if self.winner == 0 else C.P2
            texts.extend([
                (win_label, C.WIDTH // 2, C.HEIGHT // 2 - 16, win_col, 18, "center"),
                (
                    f"TURNS: {self.total_turns}  -  PRESS R OR ENTER TO PLAY AGAIN",
                    C.WIDTH // 2,
                    C.HEIGHT // 2 + 12,
                    C.INK,
                    10,
                    "center",
                ),
            ])

        return texts
