"""Peaceful War — Turn-based artillery game core (Task 3).

Architecture:
    one window  ->  one Canvas  ->  our own pixels  ->  Display

Static background (sky, stars, terrain) is cached in `background` and restored
per frame in one copy; `rebuild_background` runs once per crater explosion.

Controls:
  LEFT / RIGHT : Aim angle        UP / DOWN : Power
  SPACE        : Fire weapon      TAB       : Switch weapon (Shell / Laser)
  R            : Restart match    ESC       : Pause / Resume
  F11          : Fullscreen       ENTER     : Start from menu

Run:        .venv/bin/python main.py
Screenshot: .venv/bin/python main.py --shot out/slice1.png
"""

import os
import random
import sys

import pygame

import config as C
from core.canvas import Canvas
from core.display import Display
from core.util import lerp_color
from game import GameState, read_input
from world.terrain import Terrain


# --- static background ----------------------------------------------------
def draw_sky(cv):
    """Paint vertical night-desert sky gradient."""
    for y in range(cv.h):
        t = (y / (cv.h - 1)) ** 1.35
        cv.hline(0, cv.w - 1, y, lerp_color(C.SKY_TOP, C.SKY_BOTTOM, t))


def draw_stars(cv, count=90, seed=3):
    """Scatter alpha-blended stars across the upper sky."""
    rng = random.Random(seed)
    for _ in range(count):
        x = rng.randrange(cv.w)
        y = rng.randrange(int(cv.h * 0.62))
        cv.blend_pixel(x, y, C.STAR, rng.randrange(60, 220))


def build_sky(cv):
    """Render static sky layer."""
    draw_sky(cv)
    draw_stars(cv)


def rebuild_background(cv, terrain, sky):
    """Rebuild the cached background after the terrain changed.

    Restoring the sky first matters: without it the old terrain would still be
    underneath and painting the new one on top would leave a ghost of the
    crater. Called once per explosion, never per frame (~45 ms).
    """
    cv.restore(sky)
    terrain.render(cv)
    return cv.snapshot()


def main(argv):
    """Entry point for Peaceful War."""
    shot = None
    if "--shot" in argv:
        shot = argv[argv.index("--shot") + 1]

    display = Display("Peaceful War", C.WIDTH, C.HEIGHT, C.WINDOW_SCALE)
    canvas = Canvas(C.WIDTH, C.HEIGHT)
    terrain = Terrain(C.WIDTH, C.HEIGHT)

    build_sky(canvas)
    sky = canvas.snapshot()
    background = rebuild_background(canvas, terrain, sky)

    def _on_terrain_changed():
        nonlocal background
        background = rebuild_background(canvas, terrain, sky)

    initial_phase = "aim" if shot else "menu"
    state = GameState(
        terrain,
        seed=7,
        on_terrain_changed=_on_terrain_changed,
        initial_phase=initial_phase,
    )

    if shot:
        canvas.restore(background)
        state.draw(canvas)
        display.present(canvas, state.hud_texts())
        os.makedirs(os.path.dirname(shot) or ".", exist_ok=True)
        display.save(shot)
        display.close()
        print("saved", shot)
        return 0

    print("LEFT/RIGHT aim · UP/DOWN power · SPACE fire · TAB weapon · R restart · ESC pause · F11 fullscreen")
    clock = pygame.time.Clock()
    running = True

    while running:
        events = pygame.event.get()
        pressed = pygame.key.get_pressed()
        inp = read_input(events, pressed, pygame)

        if inp.quit_requested:
            running = False
            continue
        if inp.fullscreen_toggle:
            display.toggle_fullscreen()

        state.update(inp, dt=1.0)

        canvas.restore(background)
        state.draw(canvas)
        display.present(canvas, state.hud_texts())
        clock.tick(C.FPS)

    display.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
