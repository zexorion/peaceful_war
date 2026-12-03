"""Terrain — full 2D destructible pixel terrain backed by Hermite spline + Flood-Fill collapse (Ch4 & Ch5).

Task 2 + Gameplay Upgrades:
  * Procedural terrain curve generated via cubic Hermite / Catmull-Rom spline (Ch4),
  * 2D solid mask allowing full-map destruction, tunnels, overhangs, and crater scorch rims,
  * Laser terrain cutting + Chapter 5 scanline Flood-Fill collapse so disconnected upper
    terrain chunks fall down onto the ground beneath.
"""

from collections import deque
import math
import random

from algo.curves import hermite
from config import (
    TERRAIN_DEEP,
    TERRAIN_EDGE,
    TERRAIN_NEAR,
    TERRAIN_SCORCH,
    TERRAIN_SOIL,
)
from core.util import clamp, lerp_color


TERRAIN_STYLES = ("hills", "mountain", "canyon", "terraces")


def terrain_style_for_seed(seed=7):
    """Deterministically pick a terrain archetype for the given seed."""
    rng = random.Random(seed)
    return TERRAIN_STYLES[rng.randrange(len(TERRAIN_STYLES))]


def generate_spline_heights(width, height, seed=7):
    """Generate varied smooth heightmaps using Hermite splines across distinct terrain shapes (Ch4)."""
    rng = random.Random(seed)
    style = TERRAIN_STYLES[rng.randrange(len(TERRAIN_STYLES))]
    num_points = 9

    xs = [int(round(i * (width - 1) / (num_points - 1))) for i in range(num_points)]
    for i in range(1, num_points - 1):
        jitter_x = int(round(rng.uniform(-width * 0.018, width * 0.018)))
        xs[i] = int(clamp(xs[i] + jitter_x, xs[i - 1] + 12, xs[i + 1] - 12))

    if style == "mountain":
        base = [0.71, 0.72, 0.70, 0.56, 0.46, 0.57, 0.71, 0.74, 0.70]
        if rng.random() < 0.5:
            base[3], base[4], base[5] = base[4], base[5], base[3]
    elif style == "canyon":
        base = [0.58, 0.59, 0.64, 0.79, 0.83, 0.78, 0.65, 0.60, 0.59]
    elif style == "terraces":
        base = [0.56, 0.57, 0.62, 0.60, 0.71, 0.68, 0.77, 0.76, 0.79]
        if rng.random() < 0.5:
            base.reverse()
    else:  # "hills"
        base = [0.69, 0.63, 0.73, 0.61, 0.74, 0.62, 0.72, 0.65, 0.70]
        if rng.random() < 0.5:
            base.reverse()

    ys = [
        int(round(clamp(b + rng.uniform(-0.045, 0.045), 0.45, 0.85) * height))
        for b in base
    ]
    control_points = list(zip(xs, ys))

    tension = rng.uniform(0.45, 0.75)
    tangents = []
    for i in range(num_points):
        if i == 0:
            tx = (control_points[1][0] - control_points[0][0]) * 0.8
            ty = (control_points[1][1] - control_points[0][1]) * 0.8
        elif i == num_points - 1:
            tx = (control_points[num_points - 1][0] - control_points[num_points - 2][0]) * 0.8
            ty = (control_points[num_points - 1][1] - control_points[num_points - 2][1]) * 0.8
        else:
            tx = (control_points[i + 1][0] - control_points[i - 1][0]) * tension
            ty = (control_points[i + 1][1] - control_points[i - 1][1]) * tension
        tangents.append((tx, ty))

    heights = [0] * width
    for i in range(num_points - 1):
        p0 = control_points[i]
        p1 = control_points[i + 1]
        t0 = tangents[i]
        t1 = tangents[i + 1]

        seg_width = max(1, p1[0] - p0[0])
        pts = hermite(p0, p1, t0, t1, steps=seg_width)

        for px, py in pts:
            if 0 <= px < width:
                clamped_y = int(clamp(py, height * 0.44, height - 34))
                heights[px] = clamped_y

    for x in range(1, width):
        if heights[x] == 0:
            heights[x] = heights[x - 1]

    return heights


class Terrain:
    """2D destructible terrain mask with synchronized surface height queries."""

    def __init__(self, width, height, seed=7):
        self.w = width
        self.h = height
        self.seed = seed
        self.style = terrain_style_for_seed(seed)
        self.heights = generate_spline_heights(width, height, seed)
        self.solid = bytearray(width * height)
        self._build_solid_from_heights()
        self._palette = [
            lerp_color(TERRAIN_NEAR, TERRAIN_DEEP, i / 31.0) for i in range(32)
        ]

    def _build_solid_from_heights(self):
        """Fill 2D solid mask from self.heights."""
        w, h = self.w, self.h
        solid = self.solid
        solid[:] = b"\x00" * (w * h)
        for x in range(w):
            top = int(clamp(self.heights[x], 0, h))
            for y in range(top, h):
                solid[y * w + x] = 1

    def set_flat(self, x0, x1, y):
        """Flatten columns [x0..x1] cleanly to surface height y (updates both heights and 2D mask)."""
        w, h = self.w, self.h
        x0 = max(0, int(x0))
        x1 = min(w - 1, int(x1))
        y = int(clamp(y, 0, h))
        solid = self.solid
        for x in range(x0, x1 + 1):
            self.heights[x] = y
            for yy in range(0, y):
                solid[yy * w + x] = 0
            for yy in range(y, h):
                solid[yy * w + x] = 1

    def _refresh_heights(self, x0=0, x1=None):
        """Update cached topmost surface y for columns [x0..x1]."""
        w, h = self.w, self.h
        if x1 is None:
            x1 = w - 1
        x0 = max(0, x0)
        x1 = min(w - 1, x1)
        solid = self.solid
        for x in range(x0, x1 + 1):
            top = h
            for y in range(h):
                if solid[y * w + x] != 0:
                    top = y
                    break
            self.heights[x] = top

    # --- queries ----------------------------------------------------------
    def height_at(self, x):
        """Topmost solid y of the column containing x (clamped at the edges)."""
        idx = int(clamp(x, 0, self.w - 1))
        return self.heights[idx]

    def floor_below(self, x, start_y):
        """Find solid surface y at or below start_y (handles tunnels/overhangs)."""
        ix = int(clamp(x, 0, self.w - 1))
        sy = max(0, int(start_y))
        w, h = self.w, self.h
        solid = self.solid
        for y in range(sy, h):
            if solid[y * w + ix] != 0:
                return y
        return h

    def is_solid(self, x, y):
        """True if the 2D point (x, y) is solid earth."""
        ix = int(clamp(x, 0, self.w - 1))
        iy = int(y)
        if iy < 0 or iy >= self.h:
            return False
        return self.solid[iy * self.w + ix] != 0

    # --- destruction ------------------------------------------------------
    def carve(self, cx, cy, r):
        """Carve a full 2D circular crater anywhere in the terrain (Ch4/Ch5).

        Entire map down to bottom row is destructible; scorches a 2px rim.
        Returns affected (x0, x1) range.
        """
        cx, cy, r = int(cx), int(cy), int(r)
        x0 = max(0, cx - r)
        x1 = min(self.w - 1, cx + r)
        y0 = max(0, cy - r - 2)
        y1 = min(self.h - 1, cy + r + 2)
        r2 = r * r
        scorch_r2 = (r + 2) * (r + 2)
        w = self.w
        solid = self.solid

        for y in range(y0, y1 + 1):
            dy = y - cy
            dy2 = dy * dy
            row = y * w
            for x in range(max(0, cx - r - 2), min(w - 1, cx + r + 2) + 1):
                dx = x - cx
                d2 = dx * dx + dy2
                if d2 <= r2:
                    solid[row + x] = 0
                elif d2 <= scorch_r2 and solid[row + x] != 0:
                    solid[row + x] = 2

        self._refresh_heights(x0, x1)
        return x0, x1

    def cut_laser_and_collapse(self, x0, y0, x1, y1, radius=4):
        """Slice a channel through terrain along (x0, y0)->(x1, y1) and drop floating chunks.

        Uses Chapter 5 scanline flood-fill from the bottom floor to identify
        any terrain islands cut free above the slice and settles them downward.
        """
        x0, y0 = int(round(x0)), int(round(y0))
        x1, y1 = int(round(x1)), int(round(y1))
        w, h = self.w, self.h
        solid = self.solid
        r2 = radius * radius
        scorch_r2 = (radius + 2) * (radius + 2)

        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy

        cx, cy = x0, y0
        while True:
            min_x = max(0, cx - radius - 2)
            max_x = min(w - 1, cx + radius + 2)
            min_y = max(0, cy - radius - 2)
            max_y = min(h - 1, cy + radius + 2)
            for py in range(min_y, max_y + 1):
                ody2 = (py - cy) ** 2
                row = py * w
                for px in range(min_x, max_x + 1):
                    d2 = (px - cx) ** 2 + ody2
                    if d2 <= r2:
                        solid[row + px] = 0
                    elif d2 <= scorch_r2 and solid[row + px] != 0:
                        solid[row + px] = 2

            if cx == x1 and cy == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                cx += sx
            if e2 <= dx:
                err += dx
                cy += sy

        collapsed = self.settle_floating_islands()
        self._refresh_heights(0, w - 1)
        return collapsed

    def settle_floating_islands(self):
        """Run Chapter 5 scanline flood-fill from bottom row; drop disconnected terrain onto ground below."""
        w, h = self.w, self.h
        solid = self.solid
        anchored = bytearray(w * h)
        queue = deque()

        # Seed bottom row (y = h - 1) as anchored earth
        bot_row = (h - 1) * w
        for x in range(w):
            if solid[bot_row + x] != 0 and not anchored[bot_row + x]:
                # Walk scanline span
                lx = x
                while lx > 0 and solid[bot_row + lx - 1] != 0:
                    lx -= 1
                rx = x
                while rx < w - 1 and solid[bot_row + rx + 1] != 0:
                    rx += 1
                for sx in range(lx, rx + 1):
                    anchored[bot_row + sx] = 1
                queue.append((lx, rx, h - 1))

        # Iterative 4-way scanline flood fill upward
        while queue:
            lx, rx, y = queue.popleft()
            for ny in (y - 1, y + 1):
                if ny < 0 or ny >= h:
                    continue
                nrow = ny * w
                x = lx
                while x <= rx:
                    if solid[nrow + x] != 0 and not anchored[nrow + x]:
                        span_l = x
                        while span_l > 0 and solid[nrow + span_l - 1] != 0 and not anchored[nrow + span_l - 1]:
                            span_l -= 1
                        span_r = x
                        while span_r < w - 1 and solid[nrow + span_r + 1] != 0 and not anchored[nrow + span_r + 1]:
                            span_r += 1
                        for sx in range(span_l, span_r + 1):
                            anchored[nrow + sx] = 1
                        queue.append((span_l, span_r, ny))
                        x = span_r + 1
                    else:
                        x += 1

        # Drop any unanchored solid pixels in each column down onto anchored ground below
        dropped_pixels = 0
        for x in range(w):
            floating = []
            for y in range(h - 1, -1, -1):
                idx = y * w + x
                if solid[idx] != 0 and not anchored[idx]:
                    floating.append(solid[idx])
                    solid[idx] = 0

            if not floating:
                continue

            dropped_pixels += len(floating)
            # Pack floating pixels down onto the highest available empty slots from bottom up
            write_y = h - 1
            for val in floating:
                while write_y >= 0 and solid[write_y * w + x] != 0:
                    write_y -= 1
                if write_y >= 0:
                    solid[write_y * w + x] = val
                    write_y -= 1

        return dropped_pixels

    # --- drawing ----------------------------------------------------------
    def render(self, cv):
        """Paint the entire 2D terrain mask into the cached background layer (Ch5).

        Uses consistent world-space vertical depth so craters never cause vertical banding.
        """
        w, h = self.w, self.h
        solid = self.solid
        palette = self._palette
        set_pixel = cv.set_pixel
        rim_color = TERRAIN_EDGE
        soil_color = TERRAIN_SOIL
        scorch_color = TERRAIN_SCORCH
        y_start = int(h * 0.46)
        y_span = max(1, h - y_start)

        for x in range(w):
            top = self.heights[x]
            if top >= h:
                continue

            # Subtle deterministic meadow tufts on intact sunlit surface
            if solid[top * w + x] == 1 and (x * 7 + self.seed) % 11 == 0 and top > 1:
                set_pixel(x, top - 1, rim_color)

            for y in range(top, h):
                val = solid[y * w + x]
                if val == 0:
                    continue
                if val == 2:
                    set_pixel(x, y, scorch_color)
                elif y == 0 or solid[(y - 1) * w + x] == 0:
                    set_pixel(x, y, rim_color)
                elif y >= 3 and (solid[(y - 2) * w + x] == 0 or solid[(y - 3) * w + x] == 0):
                    set_pixel(x, y, soil_color)
                else:
                    idx = int(clamp(((y - y_start) * 31) // y_span, 0, 31))
                    set_pixel(x, y, palette[idx])
