"""Weapons — Shell (ballistic crater), Laser (terrain cutter + flood-fill collapse), and Bezier Rocket."""

import math

import config as C
from world.physics import Projectile, build_bezier_rocket_path, hits_tank


WEAPONS = ("shell", "laser", "rocket")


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


def _fire_rocket(tank, state):
    """Spawn a guided rocket following a Chapter 4 quadratic Bezier curve."""
    path = build_bezier_rocket_path(tank, steps=56)
    mx, my = tank.muzzle()
    start_x, start_y = (float(path[0][0]), float(path[0][1])) if path else (float(mx), float(my))
    return Projectile(
        x=start_x,
        y=start_y,
        vx=0.0,
        vy=0.0,
        kind="rocket",
        alive=True,
        owner=state.turn,
        bezier_path=path[1:],
        bezier_idx=0,
    )


def _fire_laser(tank, state):
    """Slice a glowing laser beam across terrain & tanks, triggering flood-fill collapse."""
    mx, my = tank.muzzle()
    rad = math.radians(tank.angle)
    dx = math.cos(rad)
    dy = -math.sin(rad)

    x = float(mx)
    y = float(my)
    terrain = state.terrain
    max_steps = terrain.w + terrain.h
    solid_pierced = 0
    hit_tank_indices = []
    seen_tanks = set()

    for step in range(max_steps):
        x += dx
        y += dy
        if x < 0 or x >= terrain.w or y < 0 or y >= terrain.h:
            break

        if terrain.is_solid(x, y):
            solid_pierced += 1
            if solid_pierced > C.LASER_MAX_PIERCE_PX:
                break

        for idx, target in enumerate(state.tanks):
            if idx == state.turn and step < 6:
                continue
            if idx not in seen_tanks and hits_tank(x, y, target):
                seen_tanks.add(idx)
                hit_tank_indices.append(idx)

    end_pt = (int(round(x)), int(round(y)))
    state.trigger_laser(
        start=(int(round(mx)), int(round(my))),
        end=end_pt,
        hit_tank_indices=hit_tank_indices,
    )
    return None


def fire(kind, tank, state):
    """Fire the requested weapon ('shell', 'laser', or 'rocket') from tank into state."""
    if kind == "laser":
        return _fire_laser(tank, state)
    if kind == "rocket":
        return _fire_rocket(tank, state)
    return _fire_shell(tank, state)
