"""Ballistic & Bezier projectile physics, sub-stepping collision, and short aim preview."""

from dataclasses import dataclass, field
import math

import config as C
from algo.curves import bezier


@dataclass
class Projectile:
    """Flying artillery projectile (ballistic shell or Bezier-guided rocket)."""

    x: float
    y: float
    vx: float
    vy: float
    kind: str = "shell"
    alive: bool = True
    owner: int = 0
    age: int = 0
    trail: list = field(default_factory=list)
    bezier_path: list = field(default_factory=list)
    bezier_idx: int = 0


def step_projectile(p, wind=0, dt=1.0):
    """Advance projectile velocity and position by one frame under gravity (and optional wind)."""
    p.vx += wind * C.WIND_ACC * dt
    p.vy += C.GRAVITY * dt
    p.x += p.vx * dt
    p.y += p.vy * dt


def hits_terrain(p, terrain):
    """Return True if projectile (x, y) is inside solid 2D terrain."""
    if p.x < 0 or p.x >= terrain.w or p.y < 0 or p.y >= terrain.h:
        return False
    return terrain.is_solid(p.x, p.y)


def hits_tank(px, py, tank):
    """Return True if point (px, py) is within the tank's hit radius."""
    if not tank.alive:
        return False
    tx, ty = tank.x, tank.y - 7
    return math.hypot(px - tx, py - ty) <= C.TANK_HIT_RADIUS


def build_bezier_rocket_path(tank, steps=56):
    """Compute Chapter 4 quadratic Bezier flight path from tank muzzle using angle and power."""
    mx, my = tank.muzzle()
    rad = math.radians(tank.angle)
    dx = math.cos(rad)
    dy = -math.sin(rad)

    dist = max(48.0, tank.power * 5.2)
    p0 = (mx, my)
    p1 = (mx + dx * dist * 0.52, my + dy * dist * 0.80 - 20.0)
    p2 = (mx + dx * dist, my + dy * dist * 0.25 + 70.0)
    return bezier(p0, p1, p2, steps)


def _substep_segment(p, target_x, target_y, terrain, tanks):
    """Move projectile from current (x, y) toward (target_x, target_y) in <=1px steps."""
    dx = target_x - p.x
    dy = target_y - p.y
    steps = max(1, math.ceil(max(abs(dx), abs(dy))))
    step_x = dx / steps
    step_y = dy / steps

    for _ in range(steps):
        p.x += step_x
        p.y += step_y

        if p.x < 0 or p.x >= terrain.w or p.y >= terrain.h:
            p.alive = False
            return "oob"

        if hits_terrain(p, terrain):
            p.alive = False
            return (int(round(p.x)), int(round(p.y)))

        for idx, tank in enumerate(tanks):
            if idx == p.owner and p.age < 4:
                continue
            if hits_tank(p.x, p.y, tank):
                p.alive = False
                return (int(round(p.x)), int(round(p.y)))

    return None


def advance_projectile(p, terrain, tanks, wind=0, dt=1.0):
    """Advance projectile one frame with <=1px collision sub-stepping."""
    if not p.alive:
        return None

    p.age += 1
    p.trail.append((int(round(p.x)), int(round(p.y))))
    if len(p.trail) > 16:
        p.trail.pop(0)

    if p.kind == "rocket" and p.bezier_path and p.bezier_idx < len(p.bezier_path):
        nx, ny = p.bezier_path[p.bezier_idx]
        p.vx = nx - p.x
        p.vy = ny - p.y
        p.bezier_idx += 1
        return _substep_segment(p, nx, ny, terrain, tanks)

    p.vx += wind * C.WIND_ACC * dt
    p.vy += C.GRAVITY * dt
    return _substep_segment(p, p.x + p.vx * dt, p.y + p.vy * dt, terrain, tanks)


def predict_trajectory(tank, wind=0, steps=C.AIM_PREVIEW_STEPS):
    """Simulate a concise aim guide directly ahead of the cannon muzzle."""
    mx, my = tank.muzzle()
    rad = math.radians(tank.angle)
    dx = math.cos(rad)
    dy = -math.sin(rad)

    if tank.weapon == "laser":
        points = []
        for s in range(0, 56, 3):
            points.append((int(round(mx + dx * s)), int(round(my + dy * s))))
        return points

    if tank.weapon == "rocket":
        full_path = build_bezier_rocket_path(tank, steps=56)
        return full_path[: max(4, min(len(full_path), steps))]

    speed = tank.power * C.POWER_SPEED
    sim = Projectile(
        x=float(mx),
        y=float(my),
        vx=dx * speed,
        vy=dy * speed,
    )
    points = [(int(round(sim.x)), int(round(sim.y)))]
    for _ in range(steps):
        step_projectile(sim, wind=0, dt=1.0)
        points.append((int(round(sim.x)), int(round(sim.y))))
    return points
