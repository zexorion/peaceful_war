"""Ballistic projectile physics, sub-stepping collision, and trajectory preview."""

from dataclasses import dataclass
import math

import config as C


@dataclass
class Projectile:
    """Flying artillery projectile with position, velocity, and weapon type."""

    x: float
    y: float
    vx: float
    vy: float
    kind: str = "shell"
    alive: bool = True
    owner: int = 0


def step_projectile(p, wind, dt=1.0):
    """Advance projectile velocity and position by one frame under gravity and wind."""
    p.vx += wind * C.WIND_ACC * dt
    p.vy += C.GRAVITY * dt
    p.x += p.vx * dt
    p.y += p.vy * dt


def hits_terrain(p, terrain):
    """Return True if projectile (x, y) is inside solid terrain within screen x bounds."""
    if p.x < 0 or p.x >= terrain.w:
        return False
    if p.y < 0:
        return False
    return terrain.is_solid(p.x, p.y)


def hits_tank(px, py, tank):
    """Return True if point (px, py) is within the tank's hit radius."""
    if not tank.alive:
        return False
    tx, ty = tank.x, tank.y - 6
    return math.hypot(px - tx, py - ty) <= C.TANK_HIT_RADIUS


def advance_projectile(p, terrain, tanks, wind, dt=1.0):
    """Sub-step projectile at <=1px increments to prevent tunneling through terrain.

    Returns (impact_x, impact_y) on collision, "oob" if off-screen, or None if still flying.
    """
    if not p.alive:
        return None

    p.vx += wind * C.WIND_ACC * dt
    p.vy += C.GRAVITY * dt

    dx = p.vx * dt
    dy = p.vy * dt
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
            if idx != p.owner and hits_tank(p.x, p.y, tank):
                p.alive = False
                return (int(round(p.x)), int(round(p.y)))

    return None


def predict_trajectory(tank, wind, steps=C.AIM_PREVIEW_STEPS):
    """Simulate future trajectory points without collision for dotted aim preview."""
    mx, my = tank.muzzle()
    rad = math.radians(tank.angle)
    speed = tank.power * C.POWER_SPEED
    sim = Projectile(
        x=float(mx),
        y=float(my),
        vx=math.cos(rad) * speed,
        vy=-math.sin(rad) * speed,
    )
    points = [(int(round(sim.x)), int(round(sim.y)))]
    for _ in range(steps):
        step_projectile(sim, wind, dt=1.0)
        points.append((int(round(sim.x)), int(round(sim.y))))
    return points
