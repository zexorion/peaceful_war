"""Weapons — firing shell projectiles and instant laser beams."""

import math

import config as C
from world.physics import Projectile, hits_tank


WEAPONS = ("shell", "laser")


def next_weapon(current):
    """Cycle to the next available weapon name."""
    if current not in WEAPONS:
        return WEAPONS[0]
    idx = (WEAPONS.index(current) + 1) % len(WEAPONS)
    return WEAPONS[idx]


def _fire_shell(tank, state):
    """Spawn a ballistic shell projectile from the tank muzzle."""
    mx, my = tank.muzzle()
    rad = math.radians(tank.angle)
    speed = tank.power * C.POWER_SPEED
    return Projectile(
        x=float(mx),
        y=float(my),
        vx=math.cos(rad) * speed,
        vy=-math.sin(rad) * speed,
        kind="shell",
        alive=True,
        owner=state.turn,
    )


def _fire_laser(tank, state):
    """Trace an instant straight beam until terrain, enemy tank, or screen edge."""
    mx, my = tank.muzzle()
    rad = math.radians(tank.angle)
    dx = math.cos(rad)
    dy = -math.sin(rad)

    x = float(mx)
    y = float(my)
    terrain = state.terrain
    max_steps = terrain.w + terrain.h
    hit_tank_idx = None

    for _ in range(max_steps):
        x += dx
        y += dy
        if x < 0 or x >= terrain.w or y < 0 or y >= terrain.h:
            break
        if terrain.is_solid(x, y):
            break
        for idx, target in enumerate(state.tanks):
            if idx != state.turn and hits_tank(x, y, target):
                hit_tank_idx = idx
                break
        if hit_tank_idx is not None:
            break

    end_pt = (int(round(x)), int(round(y)))
    state.trigger_laser(
        start=(int(round(mx)), int(round(my))),
        end=end_pt,
        hit_tank_idx=hit_tank_idx,
    )
    return None


def fire(kind, tank, state):
    """Fire the requested weapon ('shell' or 'laser') from tank into state."""
    if kind == "laser":
        return _fire_laser(tank, state)
    return _fire_shell(tank, state)
