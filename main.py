"""Peaceful War — Integrated Build.

Architecture:
    one window  ->  one Canvas  ->  our own pixels  ->  Display

Static background (sky, distant mountains, clouds, sun, 2D terrain) is cached
in `background` and restored per frame in one copy; `rebuild_background` runs
once per crater/laser cut.

Run:        .venv/bin/python main.py
Screenshot: .venv/bin/python main.py --shot out/screen.png [--screen title|play|help]
"""

import math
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
    PauseOverlay,
    TitleScreen,
)
from world.terrain import Terrain


# --- static background ----------------------------------------------------
def draw_sky(cv):
    """Paint multi-band sunset valley sky gradient matching the Menu Key Art."""
    for y in range(cv.h):
        t = y / float(cv.h - 1)
        if t < 0.30:
            col = lerp_color(C.SKY_TOP, C.SKY_MID, t / 0.30)
        elif t < 0.65:
            col = lerp_color(C.SKY_MID, C.SKY_PEACH, (t - 0.30) / 0.35)
        else:
            col = lerp_color(C.SKY_PEACH, C.SKY_BOTTOM, (t - 0.65) / 0.35)
        cv.hline(0, cv.w - 1, y, col)


def draw_distant_mountains(cv):
    """Paint two hazy sunset mountain silhouettes behind the destructible terrain."""
    w, h = cv.w, cv.h
    far_col = (152, 128, 152)
    mid_col = (146, 102, 114)

    for x in range(w):
        u = (x / float(w)) * math.tau
        fy = int(h * 0.56 - math.sin(u * 1.4 + 0.5) * 24 - math.sin(u * 3.1) * 10)
        for y in range(max(0, fy), h):
            cv.blend_pixel(x, y, far_col, 145)

        my = int(h * 0.65 - math.cos(u * 1.8 + 0.2) * 18 - math.sin(u * 4.2 + 1.0) * 7)
        for y in range(max(0, my), h):
            cv.blend_pixel(x, y, mid_col, 170)


def draw_clouds(cv):
    """Draw soft sunset clouds with warm sunlit undersides and twilight tops."""
    clusters = (
        (110, 66, 20), (134, 60, 24), (162, 67, 18),
        (332, 54, 18), (358, 48, 22), (384, 55, 16),
        (548, 86, 16), (572, 81, 21), (596, 88, 15),
    )
    alpha_map = {}
    for cx, cy, r in clusters:
        r2 = float(r * r)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                d2 = dx * dx + dy * dy
                if d2 <= r2:
                    a = int(130 * min(1.0, (1.0 - d2 / r2) * 2.1))
                    v_norm = (dy + r) / float(2 * r)
                    key = (cx + dx, cy + dy)
                    prev = alpha_map.get(key)
                    if prev is None or a > prev[0]:
                        alpha_map[key] = (a, v_norm)
    cloud_top = (176, 144, 160)
    cloud_bot = (248, 190, 134)
    for (px, py), (a, v_norm) in alpha_map.items():
        col = lerp_color(cloud_top, cloud_bot, v_norm)
        cv.blend_pixel(px, py, col, a)


def draw_sun(cv, cx=524, cy=74, r=15):
    """Draw sunset sun glow and Midpoint Disc core cleanly above the right ridge."""
    halo_r = r + 18
    halo_r2 = float(halo_r * halo_r)
    for dy in range(-halo_r, halo_r + 1):
        for dx in range(-halo_r, halo_r + 1):
            d2 = dx * dx + dy * dy
            if d2 <= halo_r2:
                d = math.sqrt(d2) / halo_r
                a = int(115 * (1.0 - d) ** 2.1)
                cv.blend_pixel(cx + dx, cy + dy, C.MOON_RING, a)
    disc_midpoint(cv, cx, cy, r, C.MOON)
    circle_midpoint(cv, cx, cy, r, C.MOON_RING)


def build_sky(cv):
    """Render static daytime sky, distant mountains, clouds, and sun layer."""
    draw_sky(cv)
    draw_distant_mountains(cv)
    draw_clouds(cv)
    draw_sun(cv)


def rebuild_background(cv, terrain, sky):
    """Rebuild the cached background after terrain changes (called once per crater/cut)."""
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
        "fuel": active.fuel,
        "max_fuel": C.TANK_MAX_FUEL,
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

    initial_seed = 7 if shot else random.SystemRandom().randint(1, 999999)
    display = Display("Peaceful War", C.WIDTH, C.HEIGHT, C.WINDOW_SCALE)
    canvas = Canvas(C.WIDTH, C.HEIGHT)
    terrain = Terrain(C.WIDTH, C.HEIGHT, seed=initial_seed)

    build_sky(canvas)
    sky = canvas.snapshot()
    background = rebuild_background(canvas, terrain, sky)

    def _on_terrain_changed():
        nonlocal background
        background = rebuild_background(canvas, terrain, sky)

    state = GameState(
        terrain,
        seed=initial_seed,
        on_terrain_changed=_on_terrain_changed,
        initial_phase="aim",
    )

    title_screen = TitleScreen()
    how_to_play_screen = HowToPlayScreen()
    hud_overlay = HUD()
    pause_overlay = PauseOverlay()
    game_over_screen = None

    ui_mode = "TITLE"  # TITLE | HOW_TO_PLAY | MATCH | PAUSE | OVER

    if shot:
        overlay_fn = None
        if target_screen == "title":
            canvas.restore(background)
            texts = ()
            overlay_fn = title_screen.draw_overlay
        elif target_screen == "help":
            canvas.restore(background)
            texts = ()
            overlay_fn = how_to_play_screen.draw_overlay
        else:
            canvas.restore(background)
            state.draw(canvas)
            texts = state.popup_texts()
            hud_data = _hud_data_from_state(state)
            overlay_fn = lambda scr, dst, sc: hud_overlay.draw_overlay(scr, dst, sc, hud_data)

        display.present(canvas, texts, overlay_fn=overlay_fn)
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
                            elif chosen == "QUIT":
                                running = False
                        elif event.key == pygame.K_ESCAPE:
                            running = False
                    elif ui_mode == "HOW_TO_PLAY":
                        if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                            ui_mode = "TITLE"
                    elif ui_mode == "PAUSE":
                        if event.key == pygame.K_UP:
                            pause_overlay.prev_option()
                        elif event.key == pygame.K_DOWN:
                            pause_overlay.next_option()
                        elif event.key == pygame.K_r or getattr(event, "scancode", None) == pygame.KSCAN_R:
                            state.reset_match()
                            ui_mode = "MATCH"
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
                        elif event.key == pygame.K_r or getattr(event, "scancode", None) == pygame.KSCAN_R:
                            state.reset_match()
                            ui_mode = "MATCH"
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
            display.present(canvas, overlay_fn=title_screen.draw_overlay)
        elif ui_mode == "HOW_TO_PLAY":
            canvas.restore(background)
            how_to_play_screen.update()
            display.present(canvas, overlay_fn=how_to_play_screen.draw_overlay)
        elif ui_mode == "MATCH":
            canvas.restore(background)
            state.draw(canvas)
            hud_data = _hud_data_from_state(state)
            display.present(
                canvas,
                texts=state.popup_texts(),
                overlay_fn=lambda scr, dst, sc: hud_overlay.draw_overlay(scr, dst, sc, hud_data),
            )
        elif ui_mode == "PAUSE":
            canvas.restore(background)
            state.draw(canvas)
            pause_overlay.update()
            hud_data = _hud_data_from_state(state)

            def _pause_composite(scr, dst, sc):
                hud_overlay.draw_overlay(scr, dst, sc, hud_data)
                pause_overlay.draw_overlay(scr, dst, sc)

            display.present(canvas, overlay_fn=_pause_composite)
        elif ui_mode == "OVER" and game_over_screen is not None:
            canvas.restore(background)
            state.draw(canvas)
            game_over_screen.update()
            display.present(canvas, overlay_fn=game_over_screen.draw_overlay)

        clock.tick(C.FPS)

    display.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
