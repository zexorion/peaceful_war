"""Tank entity — slope-tilted chassis via Ch7 rotation, soft shadow, movement, fuel, and 360 aim."""

import math

import config as C
from algo.circles import disc_midpoint, ellipse_midpoint
from algo.fill import fill_polygon
from algo.lines import line_bresenham
from core.util import clamp, lerp_color, rotate_about


class Tank:
    """Artillery tank resting and tilting along the 2D destructible terrain."""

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
        self.angle = float(angle) % 360.0
        self.power = int(clamp(power, C.POWER_MIN, C.POWER_MAX))
        self.hp = int(hp)
        self.color = color
        self.weapon = weapon
        self.fuel = C.TANK_MAX_FUEL

    @property
    def alive(self):
        """True while the tank still has positive hit points."""
        return self.hp > 0

    def reset_turn_fuel(self):
        """Refill movement fuel at the start of this tank's turn."""
        self.fuel = C.TANK_MAX_FUEL

    def _compute_tilt(self, terrain):
        """Compute ground slope angle in degrees beneath the tank treads."""
        start_y = max(0, self.y - 10)
        if hasattr(terrain, "floor_below"):
            hl = terrain.floor_below(self.x - 7, start_y)
            hr = terrain.floor_below(self.x + 7, start_y)
            # Ignore sheer drop-offs when computing chassis angle
            if hl >= terrain.h:
                hl = self.y
            if hr >= terrain.h:
                hr = self.y
        else:
            hl = terrain.height_at(self.x - 7)
            hr = terrain.height_at(self.x + 7)
        raw_deg = math.degrees(math.atan2(hr - hl, 14.0))
        return float(clamp(raw_deg, -42.0, 42.0))

    def sync_to_terrain(self, terrain):
        """Snap tank to solid ground below turret and match local slope tilt."""
        start_y = max(0, self.y - 8) if self.y > 0 else 0
        if hasattr(terrain, "floor_below"):
            ny = terrain.floor_below(self.x, start_y)
        else:
            ny = terrain.height_at(self.x)

        if ny >= terrain.h:
            self.y = terrain.h
            self.hp = 0
            return

        self.y = ny
        self.tilt = self._compute_tilt(terrain)

    def move(self, dx, terrain):
        """Move horizontally along terrain while fuel remains and slope is climbable."""
        if not self.alive or self.fuel <= 0 or dx == 0:
            return False

        step = C.TANK_MOVE_SPEED * (1 if dx > 0 else -1)
        nx = int(round(clamp(self.x + step, 16, terrain.w - 16)))
        if nx == self.x:
            return False

        start_y = max(0, self.y - 8)
        new_y = terrain.floor_below(nx, start_y) if hasattr(terrain, "floor_below") else terrain.height_at(nx)
        if self.y - new_y > 8:
            return False

        self.x = nx
        self.y = min(terrain.h, new_y)
        if self.y >= terrain.h:
            self.hp = 0
        self.fuel = max(0, self.fuel - abs(step))
        self.tilt = self._compute_tilt(terrain)
        return True

    def turret_pivot(self):
        """Return (x, y) of the cannon pivot rotated with tank ground tilt."""
        return rotate_about(self.x, self.y - C.TANK_TURRET_Y_OFFSET, self.x, self.y, self.tilt)

    def muzzle(self):
        """Return (x, y) of the cannon muzzle using Chapter 7 2D rotation."""
        px, py = self.turret_pivot()
        return rotate_about(px + C.TANK_BARREL_LEN, py, px, py, -self.angle)

    def adjust_angle(self, delta):
        """Rotate cannon barrel freely across 360 degrees."""
        self.angle = (self.angle + delta) % 360.0

    def adjust_power(self, delta):
        """Change launch power within [POWER_MIN, POWER_MAX]."""
        self.power = int(clamp(self.power + delta, C.POWER_MIN, C.POWER_MAX))

    def take_damage(self, amount):
        """Reduce HP by amount, clamped at zero."""
        dmg = max(0, int(round(amount)))
        self.hp = max(0, self.hp - dmg)
        return dmg

    def _rot(self, ox, oy, dx, dy):
        """Rotate local offset (dx, dy) around tank ground contact (x+ox, y+oy)."""
        cx = self.x + ox
        cy = self.y + oy
        return rotate_about(cx + dx, cy + dy, cx, cy, self.tilt)

    def _poly(self, ox, oy, pts):
        return [self._rot(ox, oy, dx, dy) for dx, dy in pts]

    def _draw_soft_shadow(self, cv, cx, cy):
        """Render soft alpha-blended ground shadow using Midpoint Ellipse bounds."""
        rx, ry = 15, 3
        rx2, ry2 = float(rx * rx), float(ry * ry)
        for dy in range(-ry, ry + 1):
            for dx in range(-rx, rx + 1):
                d2 = (dx * dx) / rx2 + (dy * dy) / ry2
                if d2 <= 1.0:
                    alpha = int(115 * (1.0 - d2) ** 1.4)
                    cv.blend_pixel(cx + dx, cy + dy, (12, 16, 14), alpha)
        ellipse_midpoint(
            _BlendEllipseProxy(cv, alpha=45),
            cx,
            cy,
            rx - 2,
            ry - 1,
            (10, 14, 12),
        )

    def draw(self, cv, ox=0, oy=0, is_active=False, bob_tick=0):
        """Render slope-tilted tank treads, wheels, sloped hull, turret, and barrel."""
        if not self.alive:
            return

        x = int(self.x + ox)
        y = int(self.y + oy)

        base_col = self.color
        light_col = lerp_color(base_col, (255, 255, 255), 0.32)
        dark_col = lerp_color(base_col, (14, 16, 22), 0.48)

        # 1. Soft ground shadow
        self._draw_soft_shadow(cv, x, y + 1)

        # 2. Rotated Treads housing (Ch5 fill_polygon + Ch7 rotate_about)
        tread_pts = self._poly(ox, oy, [(-11, -5), (11, -5), (12, -2), (10, 0), (-10, 0), (-12, -2)])
        fill_polygon(cv, tread_pts, C.TRACK)
        p_t0 = self._rot(ox, oy, -11, -5)
        p_t1 = self._rot(ox, oy, 11, -5)
        line_bresenham(cv, p_t0[0], p_t0[1], p_t1[0], p_t1[1], dark_col)

        # Circular road wheels rotated with chassis
        for lwx in (-8, -3, 3, 8):
            wx, wy = self._rot(ox, oy, lwx, -3)
            ix, iy = int(round(wx)), int(round(wy))
            disc_midpoint(cv, ix, iy, 2, (96, 102, 110))
            cv.set_pixel(ix, iy, (32, 36, 40))

        # 3. Rotated sloped armored hull
        hull_pts = self._poly(ox, oy, [(-12, -6), (-9, -11), (9, -11), (12, -6)])
        fill_polygon(cv, hull_pts, base_col)
        hl0, hl1 = self._rot(ox, oy, -9, -11), self._rot(ox, oy, 9, -11)
        line_bresenham(cv, hl0[0], hl0[1], hl1[0], hl1[1], light_col)
        hb0, hb1 = self._rot(ox, oy, -12, -6), self._rot(ox, oy, 12, -6)
        line_bresenham(cv, hb0[0], hb0[1], hb1[0], hb1[1], dark_col)

        # 4. Rotated rounded turret dome & commander cupola
        turret_pts = self._poly(ox, oy, [(-6, -11), (-4, -15), (4, -15), (6, -11)])
        fill_polygon(cv, turret_pts, base_col)
        tl0, tl1 = self._rot(ox, oy, -4, -15), self._rot(ox, oy, 4, -15)
        line_bresenham(cv, tl0[0], tl0[1], tl1[0], tl1[1], light_col)
        c0, c1 = self._rot(ox, oy, -2, -16), self._rot(ox, oy, 2, -16)
        line_bresenham(cv, c0[0], c0[1], c1[0], c1[1], dark_col)

        # 5. Thick 2-tone cannon barrel rotated from tilted turret pivot
        px, py = self.turret_pivot()
        mx, my = self.muzzle()
        line_bresenham(cv, px + ox, py + oy + 1, mx + ox, my + oy + 1, dark_col)
        line_bresenham(cv, px + ox, py + oy, mx + ox, my + oy, base_col)
        line_bresenham(cv, px + ox, py + oy - 1, mx + ox, my + oy - 1, light_col)
        disc_midpoint(cv, int(round(mx + ox)), int(round(my + oy)), 1, dark_col)

        # 6. Bobbing active-turn marker above tilted turret
        if is_active:
            bob = int(round(math.sin(bob_tick * 0.14) * 2.0))
            ax_f, ay_f = self._rot(ox, oy, 0, -22 + bob)
            ax, ay = int(round(ax_f)), int(round(ay_f))
            line_bresenham(cv, ax - 3, ay - 3, ax, ay, (255, 224, 130))
            line_bresenham(cv, ax + 3, ay - 3, ax, ay, (255, 224, 130))
            cv.hline(ax - 3, ax + 3, ay - 3, (255, 245, 200))


class _BlendEllipseProxy:
    """Lightweight Canvas adapter so ellipse_midpoint writes softly via blend_pixel."""

    def __init__(self, cv, alpha=50):
        self.cv = cv
        self.alpha = alpha

    def set_pixel(self, x, y, color):
        self.cv.blend_pixel(x, y, color, self.alpha)

    def hline(self, x0, x1, y, color):
        for x in range(int(x0), int(x1) + 1):
            self.cv.blend_pixel(x, y, color, self.alpha)

    def vline(self, x, y0, y1, color):
        for y in range(int(y0), int(y1) + 1):
            self.cv.blend_pixel(x, y, color, self.alpha)
