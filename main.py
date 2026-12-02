"""Peaceful War — Integrated Build (Tasks 1 + 2 + 3 + 4).

Architecture:
    one window  ->  one Canvas  ->  our own pixels  ->  Display

Combines:
  - Task 1: Direct, DDA, Bresenham, Midpoint Circle/Disc/Ellipse, Polar & Lab benchmarks
  - Task 2: Hermite spline terrain, procedural fill, live crater carving & refill
  - Task 3: GameState state machine, sub-stepped physics, weapons, damage, turns
  - Task 4: Title, How To Play, Algorithms Lab, HUD, Pause, Game Over screens

Run:        .venv/bin/python main.py
Screenshot: .venv/bin/python main.py --shot out/screen.png [--screen title|play|lab|help]
"""

import os
import random
import sys

import pygame

import config as C
from algo.circles import circle_midpoint, disc_midpoint
from core.canvas import Canvas
from core.display import Display
from core.util import lerp_color
from game import GameState, read_input
from ui import (
    GameOverScreen,
    HUD,
    HowToPlayScreen,
    LabScreen,
    PauseOverlay,
    TitleScreen,
)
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


def draw_moon(cv, cx=520, cy=65, r=22):
    """Draw the moon and its outer ring using Task 1 midpoint algorithms."""
    disc_midpoint(cv, cx, cy, r, C.MOON)
    circle_midpoint(cv, cx, cy, r + 2, C.MOON_RING)


def build_sky(cv):
    """Render static sky, stars, and moon layer."""
    draw_sky(cv)
    draw_stars(cv)
    draw_moon(cv)


def rebuild_background(cv, terrain, sky):
    """Rebuild the cached background after terrain changes (called once per crater)."""
    cv.restore(sky)
    terrain.render(cv)
    return cv.snapshot()


def _hud_data_from_state(state):
    """Build Task 4 HUD dictionary from Task 3 GameState."""
    active = state.active_tank
    return {
        "turn": state.turn,
        "p1_hp": state.tanks[0].hp,
        "p2_hp": state.tanks[1].hp,
        "angle": active.angle,
        "power": active.power,
        "wind": state.wind,
        "weapon": active.weapon.upper(),
    }


def main(argv):
    """Entry point for the integrated Peaceful War game."""
    shot = None
    target_screen = "play"
    if "--shot" in argv:
        shot = argv[argv.index("--shot") + 1]
    if "--screen" in argv:
        target_screen = argv[argv.index("--screen") + 1].lower()

    display = Display("Peaceful War", C.WIDTH, C.HEIGHT, C.WINDOW_SCALE)
    canvas = Canvas(C.WIDTH, C.HEIGHT)
    terrain = Terrain(C.WIDTH, C.HEIGHT, seed=7)

    build_sky(canvas)
    sky = canvas.snapshot()
    background = rebuild_background(canvas, terrain, sky)

    def _on_terrain_changed():
        nonlocal background
        background = rebuild_background(canvas, terrain, sky)

    state = GameState(
        terrain,
        seed=7,
        on_terrain_changed=_on_terrain_changed,
        initial_phase="aim",
    )

    title_screen = TitleScreen()
    how_to_play_screen = HowToPlayScreen()
    lab_screen = LabScreen()
    hud_overlay = HUD()
    pause_overlay = PauseOverlay()
    game_over_screen = None

    ui_mode = "TITLE"  # TITLE | HOW_TO_PLAY | LAB | MATCH | PAUSE | OVER

    if shot:
        if target_screen == "title":
            canvas.restore(background)
            texts = title_screen.draw(canvas)
        elif target_screen == "help":
            canvas.restore(background)
            texts = how_to_play_screen.draw(canvas)
        elif target_screen == "lab":
            canvas.restore(background)
            texts = lab_screen.draw(canvas)
        else:
            canvas.restore(background)
            state.draw(canvas)
            texts = hud_overlay.draw(canvas, _hud_data_from_state(state))

        display.present(canvas, texts)
        os.makedirs(os.path.dirname(shot) or ".", exist_ok=True)
        display.save(shot)
        display.close()
        print("saved", shot)
        return 0

    clock = pygame.time.Clock()
    running = True

    while running:
        events = pygame.event.get()
        pressed = pygame.key.get_pressed()

        if ui_mode == "MATCH":
            inp = read_input(events, pressed, pygame)
            if inp.quit_requested:
                running = False
                continue
            if inp.fullscreen_toggle:
                display.toggle_fullscreen()
            if inp.pause_toggle:
                ui_mode = "PAUSE"
            else:
                state.update(inp, dt=1.0)
                if state.phase == "over":
                    game_over_screen = GameOverScreen(
                        winner=state.winner or 0,
                        total_turns=state.total_turns,
                    )
                    ui_mode = "OVER"
        else:
            for event in events:
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_F11:
                        display.toggle_fullscreen()
                    elif ui_mode == "TITLE":
                        if event.key == pygame.K_UP:
                            title_screen.prev_option()
                        elif event.key == pygame.K_DOWN:
                            title_screen.next_option()
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            chosen = title_screen.OPTIONS[title_screen.selected][0]
                            if chosen == "PLAY":
                                state.reset_match()
                                ui_mode = "MATCH"
                            elif chosen == "HOW TO PLAY":
                                ui_mode = "HOW_TO_PLAY"
                            elif chosen == "ALGORITHMS LAB":
                                ui_mode = "LAB"
                            elif chosen == "QUIT":
                                running = False
                        elif event.key == pygame.K_ESCAPE:
                            running = False
                    elif ui_mode in ("HOW_TO_PLAY", "LAB"):
                        if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                            ui_mode = "TITLE"
                    elif ui_mode == "PAUSE":
                        if event.key == pygame.K_UP:
                            pause_overlay.prev_option()
                        elif event.key == pygame.K_DOWN:
                            pause_overlay.next_option()
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            chosen = pause_overlay.OPTIONS[pause_overlay.selected]
                            if chosen == "RESUME MATCH":
                                ui_mode = "MATCH"
                            elif chosen == "RESTART MATCH":
                                state.reset_match()
                                ui_mode = "MATCH"
                            elif chosen == "MAIN MENU":
                                ui_mode = "TITLE"
                        elif event.key == pygame.K_ESCAPE:
                            ui_mode = "MATCH"
                    elif ui_mode == "OVER" and game_over_screen is not None:
                        if event.key == pygame.K_UP:
                            game_over_screen.prev_option()
                        elif event.key == pygame.K_DOWN:
                            game_over_screen.next_option()
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            chosen = game_over_screen.options[game_over_screen.selected]
                            if chosen == "PLAY AGAIN":
                                state.reset_match()
                                ui_mode = "MATCH"
                            elif chosen == "RETURN TO MENU":
                                ui_mode = "TITLE"
                        elif event.key == pygame.K_ESCAPE:
                            ui_mode = "TITLE"

        if ui_mode == "TITLE":
            canvas.restore(background)
            title_screen.update()
            texts = title_screen.draw(canvas)
            display.present(canvas, texts)
        elif ui_mode == "HOW_TO_PLAY":
            canvas.restore(background)
            texts = how_to_play_screen.draw(canvas)
            display.present(canvas, texts)
        elif ui_mode == "LAB":
            canvas.restore(background)
            texts = lab_screen.draw(canvas)
            display.present(canvas, texts)
        elif ui_mode == "MATCH":
            canvas.restore(background)
            state.draw(canvas)
            texts = hud_overlay.draw(canvas, _hud_data_from_state(state))
            display.present(canvas, texts)
        elif ui_mode == "PAUSE":
            canvas.restore(background)
            state.draw(canvas)
            hud_texts = hud_overlay.draw(canvas, _hud_data_from_state(state))
            pause_texts = pause_overlay.draw(canvas)
            display.present(canvas, hud_texts + pause_texts)
        elif ui_mode == "OVER" and game_over_screen is not None:
            canvas.restore(background)
            state.draw(canvas)
            texts = game_over_screen.draw(canvas)
            display.present(canvas, texts)

        clock.tick(C.FPS)

    display.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
