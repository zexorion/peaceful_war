"""Tank entity — position, barrel rotation via core.util, HP, and rendering."""

import math

import config as C
from algo.circles import ellipse_midpoint
from algo.lines import line_bresenham
from core.util import clamp, rotate_about


class Tank:
    """Artillery tank resting on the terrain heightmap."""

    def __init__(
        self,
        x,
        angle=C.DEFAULT_ANGLE_P1,
        power=C.DEFAULT_POWER,
        hp=C.TANK_START_HP,
        color=C.P1,
        weapon="shell",
    ):
        """Initialize tank state at horizontal position x."""
        self.x = int(x)
        self.y = 0
        self.tilt = 0.0
        self.angle = float(clamp(angle, C.ANGLE_MIN, C.ANGLE_MAX))
        self.power = int(clamp(power, C.POWER_MIN, C.POWER_MAX))
        self.hp = int(hp)
        self.color = color
        self.weapon = weapon

    @property
    def alive(self):
        """True while the tank still has positive hit points."""
        return self.hp > 0

    def sync_to_terrain(self, terrain):
        """Update tank y and surface slope tilt from terrain heights."""
        self.y = terrain.height_at(self.x)
        h_left = terrain.height_at(self.x - 3)
        h_right = terrain.height_at(self.x + 3)
        self.tilt = math.degrees(math.atan2(h_right - h_left, 6.0))

    def turret_pivot(self):
        """Return (x, y) of the cannon pivot above the tank hull."""
        return (self.x, self.y - C.TANK_TURRET_Y_OFFSET)

    def muzzle(self):
        """Return (x, y) of the cannon muzzle using Chapter 7 2D rotation."""
        px, py = self.turret_pivot()
        # Screen y grows downward, so negating angle rotates counter-clockwise up.
        return rotate_about(px + C.TANK_BARREL_LEN, py, px, py, -self.angle)

    def adjust_angle(self, delta):
        """Change barrel elevation within [ANGLE_MIN, ANGLE_MAX]."""
        self.angle = float(clamp(self.angle + delta, C.ANGLE_MIN, C.ANGLE_MAX))

    def adjust_power(self, delta):
        """Change launch power within [POWER_MIN, POWER_MAX]."""
        self.power = int(clamp(self.power + delta, C.POWER_MIN, C.POWER_MAX))

    def take_damage(self, amount):
        """Reduce HP by amount, clamped at zero."""
        dmg = max(0, int(round(amount)))
        self.hp = max(0, self.hp - dmg)
        return dmg

    def draw(self, cv, ox=0, oy=0, is_active=False):
        """Render tank body, tracks, turret, and cannon barrel onto Canvas."""
        if not self.alive:
            return

        x = int(self.x + ox)
        y = int(self.y + oy)

        # Shadow under the tank using Midpoint Ellipse (Task 1)
        ellipse_midpoint(cv, x, y, 14, 3, (16, 12, 20))

        # Tracks & wheels
        cv.rect(x - 11, y - 5, 22, 5, C.TRACK)
        for tx in range(x - 10, x + 10, 4):
            cv.set_pixel(tx, y - 4, (58, 48, 56))

        # Hull & turret
        cv.rect(x - 8, y - 9, 16, 4, self.color)
        cv.rect(x - 3, y - 12, 6, 3, self.color)

        # Active turn indicator pip above turret
        if is_active:
            cv.hline(x - 2, x + 2, y - 18, C.INK)
            cv.set_pixel(x, y - 17, C.INK)

        # Cannon barrel rotated around turret pivot
        px, py = self.turret_pivot()
        mx, my = self.muzzle()
        line_bresenham(cv, px + ox, py + oy, mx + ox, my + oy, self.color)
