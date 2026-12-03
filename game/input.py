"""Centralized input state for Peaceful War."""

from dataclasses import dataclass


@dataclass
class InputState:
    """Normalized per-frame input snapshot consumed by GameState."""

    aim_delta: float = 0.0
    power_delta: int = 0
    move_delta: float = 0.0
    fire: bool = False
    switch_weapon: bool = False
    confirm: bool = False
    restart: bool = False
    pause_toggle: bool = False
    quit_requested: bool = False
    fullscreen_toggle: bool = False


def read_input(events, pressed_keys, pygame_mod):
    """Translate pygame events and held keys into an InputState."""
    state = InputState()

    for event in events:
        if event.type == pygame_mod.QUIT:
            state.quit_requested = True
        elif event.type == pygame_mod.KEYDOWN:
            key = event.key
            if key == pygame_mod.K_F11:
                state.fullscreen_toggle = True
            elif key == pygame_mod.K_ESCAPE:
                state.pause_toggle = True
            elif key == pygame_mod.K_SPACE:
                state.fire = True
                state.confirm = True
            elif key == pygame_mod.K_RETURN:
                state.confirm = True
            elif key == pygame_mod.K_TAB:
                state.switch_weapon = True
            elif key == pygame_mod.K_r:
                state.restart = True

    if pressed_keys[pygame_mod.K_LEFT]:
        state.aim_delta += 1.0
    if pressed_keys[pygame_mod.K_RIGHT]:
        state.aim_delta -= 1.0
    if pressed_keys[pygame_mod.K_UP]:
        state.power_delta += 1
    if pressed_keys[pygame_mod.K_DOWN]:
        state.power_delta -= 1
    if pressed_keys[pygame_mod.K_a]:
        state.move_delta -= 1.0
    if pressed_keys[pygame_mod.K_d]:
        state.move_delta += 1.0

    return state
