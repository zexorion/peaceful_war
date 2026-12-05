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


_held_scancodes = set()


def read_input(events, pressed_keys, pygame_mod):
    """Translate pygame events and held keys into an InputState."""
    state = InputState()
    kscan_a = getattr(pygame_mod, "KSCAN_A", 4)
    kscan_d = getattr(pygame_mod, "KSCAN_D", 7)
    kscan_r = getattr(pygame_mod, "KSCAN_R", 21)

    for event in events:
        if event.type == pygame_mod.QUIT:
            state.quit_requested = True
        elif event.type == pygame_mod.KEYDOWN:
            key = event.key
            scancode = getattr(event, "scancode", None)
            if scancode is not None:
                _held_scancodes.add(scancode)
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
            elif key == pygame_mod.K_r or scancode == kscan_r:
                state.restart = True
        elif event.type == getattr(pygame_mod, "KEYUP", -1):
            scancode = getattr(event, "scancode", None)
            if scancode is not None:
                _held_scancodes.discard(scancode)

    if pressed_keys[pygame_mod.K_LEFT]:
        state.aim_delta += 1.0
    if pressed_keys[pygame_mod.K_RIGHT]:
        state.aim_delta -= 1.0
    if pressed_keys[pygame_mod.K_UP]:
        state.power_delta += 1
    if pressed_keys[pygame_mod.K_DOWN]:
        state.power_delta -= 1
    if pressed_keys[pygame_mod.K_a] or kscan_a in _held_scancodes:
        state.move_delta -= 1.0
    if pressed_keys[pygame_mod.K_d] or kscan_d in _held_scancodes:
        state.move_delta += 1.0

    return state
