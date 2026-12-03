"""How to Play screen for Peaceful War.

Provides:
  - draw(cv): Canvas-only fallback (used by unit tests).
  - draw_overlay(screen, dest, scale): Frosted-glass controls screen rendered
    over a blurred version of `assets/menu_bg.png` with matching `thunderman`
    typography, floating embers, and clean Assassin's-Creed-inspired rows.
"""

import math
import os
import random

from ui.theme import (
    FONT_TITLE,
    FONT_SMALL,
    TEXT_MAIN,
    TEXT_MUTED,
    TEXT_HIGHLIGHT,
    ACCENT_P1,
    ACCENT_P2,
    ACCENT_GOLD,
    SURFACE_CARD,
    SURFACE_DARK,
    BORDER_MUTED,
    draw_box,
    draw_panel,
)


_BG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets",
    "menu_bg.png",
)


class _Ember:
    """Lightweight ambient particle drifting across the backdrop."""

    __slots__ = ("nx", "ny", "vy", "vx", "size", "alpha", "phase")

    def __init__(self, rng):
        self.nx = rng.random()
        self.ny = rng.random()
        self.vy = -rng.uniform(0.0004, 0.0014)
        self.vx = rng.uniform(-0.0003, 0.0005)
        self.size = rng.uniform(1.0, 2.4)
        self.alpha = rng.randint(55, 160)
        self.phase = rng.uniform(0.0, math.tau)

    def step(self, tick):
        self.ny += self.vy
        self.nx += self.vx + math.sin(tick * 0.03 + self.phase) * 0.0002
        if self.ny < -0.02:
            self.ny = 1.02
            self.nx = (self.nx + 0.37) % 1.0
        if self.nx < -0.02:
            self.nx = 1.02
        elif self.nx > 1.02:
            self.nx = -0.02


class HowToPlayScreen:
    """Explains game mechanics, controls, and turns."""

    CONTROLS = [
        ("Move Tank  (Uses Fuel)", "A / D"),
        ("Aim Angle  (360°)", "Left / Right"),
        ("Launch Power  /  Menu", "Up / Down"),
        ("Fire Weapon", "Space"),
        ("Switch  (Shell / Laser / Rocket)", "Tab"),
        ("Restart Match  (New Map)", "R"),
        ("Confirm Menu", "Enter / Space"),
        ("Fullscreen", "F11"),
        ("Pause / Back", "Esc"),
    ]

    def __init__(self):
        self.tick = 0
        self._font_cache = {}
        self._last_scale = None
        self._bg_raw = None
        self._bg_blur = None
        self._bg_blur_size = None
        self._ember_cache = {}
        self._divider_cache = {}

        rng = random.Random(77)
        self._embers = [_Ember(rng) for _ in range(30)]

    def update(self, dt=1.0):
        self.tick += 1
        for p in self._embers:
            p.step(self.tick)

    def _get_font(self, pygame_mod, name, px, bold=False):
        key = (name, px, bold)
        font = self._font_cache.get(key)
        if font is None:
            font = pygame_mod.font.SysFont(name, px, bold=bold)
            self._font_cache[key] = font
        return font

    def _get_blurred_bg(self, pygame_mod, target_size):
        """Load Key Art and cache a smooth frosted-blur version at target_size."""
        if self._bg_raw is None and os.path.exists(_BG_PATH):
            self._bg_raw = pygame_mod.image.load(_BG_PATH)
            if pygame_mod.display.get_surface() is not None:
                self._bg_raw = self._bg_raw.convert()
        if self._bg_raw is None:
            return None

        if self._bg_blur is None or self._bg_blur_size != target_size:
            tw, th = target_size
            # Two-pass downscale + upscale creates a creamy Gaussian-like blur
            tiny = pygame_mod.transform.smoothscale(
                self._bg_raw, (max(16, tw // 14), max(9, th // 14))
            )
            blurred = pygame_mod.transform.smoothscale(tiny, (tw, th))
            # Atmospheric dark-plum veil so the frosted glass UI pops cleanly
            veil = pygame_mod.Surface((tw, th), pygame_mod.SRCALPHA)
            veil.fill((16, 12, 26, 130))
            blurred.blit(veil, (0, 0))
            self._bg_blur = blurred
            self._bg_blur_size = target_size
        return self._bg_blur

    def _get_ember_sprite(self, pygame_mod, radius):
        """Build cached smooth radial-gradient ash/ember glow sprite."""
        r = max(4, int(radius))
        surf = self._ember_cache.get(r)
        if surf is not None:
            return surf

        size = r * 2 + 1
        buf = bytearray(size * size * 4)
        idx = 0
        for py in range(size):
            dy = py - r
            for px in range(size):
                dx = px - r
                d = math.hypot(dx, dy) / float(r)
                if d < 1.0:
                    falloff = (1.0 - d) ** 2.6
                    a = int(235 * falloff)
                    buf[idx] = 255
                    buf[idx + 1] = int(235 - d * 55)
                    buf[idx + 2] = int(190 - d * 95)
                    buf[idx + 3] = a
                idx += 4
        surf = pygame_mod.image.frombuffer(bytes(buf), (size, size), "RGBA")
        if pygame_mod.display.get_surface() is not None:
            surf = surf.convert_alpha()
        self._ember_cache[r] = surf
        return surf

    def _get_fading_line(self, pygame_mod, w, color=(255, 240, 210), max_alpha=120):
        """Cached horizontal divider fading cleanly from center to both ends."""
        key = (w, color, max_alpha)
        surf = self._divider_cache.get(key)
        if surf is not None:
            return surf

        surf = pygame_mod.Surface((w, 1), pygame_mod.SRCALPHA)
        for x in range(w):
            dist = abs((2.0 * x / max(1, w - 1)) - 1.0)
            a = int(max_alpha * ((1.0 - dist) ** 1.6))
            pygame_mod.draw.line(surf, (*color, a), (x, 0), (x, 0))
        self._divider_cache[key] = surf
        return surf

    def _render_shadowed(self, pygame_mod, font, text, color):
        """Render crisp text with subtle dark drop shadow."""
        fg = font.render(text, True, color)
        bg = font.render(text, True, (8, 10, 18))
        bg.set_alpha(155)
        out = pygame_mod.Surface((fg.get_width() + 3, fg.get_height() + 3), pygame_mod.SRCALPHA)
        out.blit(bg, (2, 2))
        out.blit(fg, (0, 0))
        return out

    def draw_overlay(self, screen, dest, scale):
        """Render frosted-glass How To Play screen over blurred Key Art."""
        import pygame

        if self._last_scale != round(scale, 3):
            self._font_cache.clear()
            self._ember_cache.clear()
            self._divider_cache.clear()
            self._last_scale = round(scale, 3)

        def sx(x):
            return dest.x + int(round(x * scale))

        def sy(y):
            return dest.y + int(round(y * scale))

        def sc(v):
            return max(1, int(round(v * scale)))

        prev_clip = screen.get_clip()
        screen.set_clip(dest)

        # 1. Blurred Key Art backdrop
        bg = self._get_blurred_bg(pygame, dest.size)
        if bg is not None:
            screen.blit(bg, dest.topleft)

        # 2. Gentle floating ash/embers
        for p in self._embers:
            px = dest.x + int(p.nx * dest.width)
            py = dest.y + int(p.ny * dest.height)
            r = max(4, int(round(p.size * scale * 1.3)))
            twinkle = 0.55 + 0.45 * math.sin(self.tick * 0.08 + p.phase)
            a = int(p.alpha * twinkle)
            sprite = self._get_ember_sprite(pygame, r).copy()
            sprite.fill((255, 255, 255, a), special_flags=pygame.BLEND_RGBA_MULT)
            half = sprite.get_width() // 2
            screen.blit(sprite, (px - half, py - half))

        # 3. Fonts (consistent with TitleScreen)
        f_title = self._get_font(pygame, "thunderman,fragilebombers,fraunces,montserrat", max(18, sc(22)), bold=False)
        f_item = self._get_font(pygame, "thunderman,fragilebombers,fraunces,montserrat", max(11, sc(11)), bold=False)
        f_key = self._get_font(pygame, "gabarito,rubik,inter", max(10, sc(9)), bold=True)
        f_note = self._get_font(pygame, "gabarito,inter", max(10, sc(9)), bold=False)
        f_small = self._get_font(pygame, "alegreya,cormorant,gabarito,inter", max(10, sc(5.5)), bold=False)

        # 4. Header: Back hint on top-left, Title centered
        back_surf = self._render_shadowed(pygame, f_key, "←  ESC  Back", (220, 216, 212))
        back_surf.set_alpha(200)
        screen.blit(back_surf, (sx(28), sy(22)))

        t_how = self._render_shadowed(pygame, f_title, "HOW TO ", (254, 251, 245))
        t_play = self._render_shadowed(pygame, f_title, "PLAY", (255, 212, 120))
        title_w = t_how.get_width() + t_play.get_width()
        title_x = dest.centerx - title_w // 2
        title_y = sy(18)
        screen.blit(t_how, (title_x, title_y))
        screen.blit(t_play, (title_x + t_how.get_width(), title_y))

        top_line = self._get_fading_line(pygame, sc(320), (255, 232, 178), max_alpha=115)
        screen.blit(top_line, top_line.get_rect(midtop=(dest.centerx, title_y + t_how.get_height() + sc(4))))

        # 5. Frosted Glass Container Card
        card_w = sc(404)
        card_h = sc(242)
        card_rect = pygame.Rect(
            dest.centerx - card_w // 2,
            sy(68),
            card_w,
            card_h,
        )
        glass = pygame.Surface(card_rect.size, pygame.SRCALPHA)
        radius = sc(10)
        pygame.draw.rect(glass, (18, 14, 28, 150), glass.get_rect(), border_radius=radius)
        pygame.draw.rect(glass, (255, 236, 198, 52), glass.get_rect(), width=max(1, sc(1)), border_radius=radius)
        screen.blit(glass, card_rect.topleft)

        # 6. Clean Controls Rows inside Glass Card
        pad_x = sc(24)
        row_y = card_rect.y + sc(13)
        row_h = sc(24)
        row_line = self._get_fading_line(pygame, card_w - pad_x * 2, (255, 255, 255), max_alpha=42)

        for idx, (action, key_label) in enumerate(self.CONTROLS):
            act_surf = self._render_shadowed(pygame, f_item, action, (242, 238, 232))
            screen.blit(act_surf, (card_rect.x + pad_x, row_y + (row_h - act_surf.get_height()) // 2))

            # Frosted key badge on the right
            k_txt = f_key.render(key_label, True, (255, 218, 132))
            kw = max(sc(64), k_txt.get_width() + sc(18))
            kh = sc(17)
            k_rect = pygame.Rect(
                card_rect.right - pad_x - kw,
                row_y + (row_h - kh) // 2,
                kw,
                kh,
            )
            k_pill = pygame.Surface(k_rect.size, pygame.SRCALPHA)
            pygame.draw.rect(k_pill, (255, 255, 255, 20), k_pill.get_rect(), border_radius=sc(5))
            pygame.draw.rect(k_pill, (255, 218, 132, 95), k_pill.get_rect(), width=max(1, sc(1)), border_radius=sc(5))
            screen.blit(k_pill, k_rect.topleft)
            screen.blit(k_txt, k_txt.get_rect(center=k_rect.center))

            if idx < len(self.CONTROLS) - 1:
                screen.blit(row_line, (card_rect.x + pad_x, row_y + row_h - 1))
            row_y += row_h

        # 7. Bottom-right credit matching TitleScreen
        ver_surf = self._render_shadowed(pygame, f_small, "Ver. 1.0", (238, 234, 226))
        team_surf = self._render_shadowed(pygame, f_small, "© 2026 8pixs team", (238, 234, 226))
        ver_surf.set_alpha(200)
        team_surf.set_alpha(200)
        mr, mb = sc(16), sc(10)
        screen.blit(team_surf, (dest.right - team_surf.get_width() - mr, dest.bottom - team_surf.get_height() - mb))
        screen.blit(ver_surf, (dest.right - ver_surf.get_width() - mr, dest.bottom - team_surf.get_height() - ver_surf.get_height() - mb - sc(1)))

        screen.set_clip(prev_clip)

    def draw(self, cv):
        """Render Canvas fallback (used by unit tests)."""
        texts = []
        center_x = cv.w // 2

        draw_panel(cv, 80, 20, cv.w - 160, 42, bg_color=SURFACE_DARK, border_color=ACCENT_GOLD, alpha=220)
        texts.append(("HOW TO PLAY", center_x, 26, TEXT_MAIN, FONT_TITLE, "midtop"))
        texts.append(("MASTER THE ARTILLERY AND DESTROY ENEMY TERRAIN", center_x, 48, ACCENT_P1, FONT_SMALL, "midtop"))

        box_w = 480
        box_h = 236
        box_x = center_x - box_w // 2
        box_y = 68
        draw_panel(cv, box_x, box_y, box_w, box_h, bg_color=SURFACE_CARD, border_color=BORDER_MUTED, alpha=225)

        controls = [
            ("A / D", "Move Tank Horizontally (Uses Fuel)"),
            ("LEFT / RIGHT", "Adjust Aim Angle (0 to 360 degrees)"),
            ("UP / DOWN", "Adjust Launch Power (10 to 100%) / Menu"),
            ("SPACEBAR", "Fire Active Weapon"),
            ("TAB", "Switch Weapon: Shell / Laser / Rocket"),
            ("R", "Restart Match with New Terrain"),
            ("ENTER / SPACE", "Confirm Menu Selection"),
            ("F11", "Toggle Fullscreen (Pixel-Perfect Scaling)"),
            ("ESC", "Pause Game / Return to Menu"),
        ]

        row_y = box_y + 12
        for key_name, action in controls:
            tag_w = 136
            tag_h = 18
            draw_box(cv, box_x + 20, row_y, tag_w, tag_h, fill=(36, 26, 52), border=ACCENT_GOLD)
            texts.append((key_name, box_x + 20 + tag_w // 2, row_y + 3, TEXT_HIGHLIGHT, FONT_SMALL, "midtop"))
            texts.append((action, box_x + 170, row_y + 3, TEXT_MAIN, FONT_SMALL, "topleft"))
            row_y += 20

        cv.hline(box_x + 16, box_x + box_w - 16, box_y + box_h - 38, BORDER_MUTED)
        texts.append(
            ("Turn-based: Each hit creates craters in the terrain. Drop enemy HP to 0 to win!",
             center_x, box_y + box_h - 26, ACCENT_P2, FONT_SMALL, "midtop")
        )
        texts.append(("Press ESC or ENTER to return to Menu", center_x, cv.h - 26, TEXT_MUTED, FONT_SMALL, "midtop"))

        return texts
