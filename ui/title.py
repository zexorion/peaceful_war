"""Title screen for Peaceful War.

Provides:
  - draw(cv): Canvas-only fallback (used by unit tests).
  - draw_overlay(screen, dest, scale): Borderless AAA-style menu overlay
    rendered over custom Key Art (`assets/menu_bg.png`), ambient embers,
    smooth lerp gradient highlight bar, and drop-shadowed typography.
"""

import math
import os
import random

from algo.lines import line_bresenham
from ui.theme import (
    FONT_TITLE,
    FONT_MED,
    FONT_SMALL,
    TEXT_MAIN,
    TEXT_MUTED,
    TEXT_HIGHLIGHT,
    ACCENT_P1,
    ACCENT_GOLD,
    SURFACE_CARD,
    BORDER_MUTED,
    BORDER_ACTIVE,
    draw_box,
    draw_panel,
)


_BG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets",
    "menu_bg.png",
)


class _Ember:
    """Lightweight ambient particle drifting across the title scene."""

    __slots__ = ("nx", "ny", "vy", "vx", "size", "alpha", "phase")

    def __init__(self, rng):
        self.nx = rng.random()
        self.ny = rng.random()
        self.vy = -rng.uniform(0.0005, 0.0018)
        self.vx = rng.uniform(-0.0004, 0.0006)
        self.size = rng.uniform(1.0, 2.6)
        self.alpha = rng.randint(70, 195)
        self.phase = rng.uniform(0.0, math.tau)

    def step(self, tick):
        self.ny += self.vy
        self.nx += self.vx + math.sin(tick * 0.03 + self.phase) * 0.00025
        if self.ny < -0.02:
            self.ny = 1.02
            self.nx = (self.nx + 0.37) % 1.0
        if self.nx < -0.02:
            self.nx = 1.02
        elif self.nx > 1.02:
            self.nx = -0.02


class TitleScreen:
    """Main menu and title screen."""

    OPTIONS = [
        ("PLAY", "Start 2-Player Match"),
        ("HOW TO PLAY", "Controls & Mechanics"),
        ("QUIT", "Exit Game"),
    ]

    def __init__(self):
        self.selected = 0
        self.tick = 0
        self._highlight_idx = 0.0
        self._font_cache = {}
        self._last_scale = None
        self._bg_raw = None
        self._bg_scaled = None
        self._bg_scaled_size = None
        self._streak_cache = {}
        self._ember_cache = {}
        self._icon_cache = {}

        rng = random.Random(42)
        self._embers = [_Ember(rng) for _ in range(42)]

    def next_option(self):
        self.selected = (self.selected + 1) % len(self.OPTIONS)

    def prev_option(self):
        self.selected = (self.selected - 1) % len(self.OPTIONS)

    def update(self, dt=1.0):
        self.tick += 1
        self._highlight_idx += (self.selected - self._highlight_idx) * 0.24
        if abs(self.selected - self._highlight_idx) < 0.005:
            self._highlight_idx = float(self.selected)
        for p in self._embers:
            p.step(self.tick)

    def _get_font(self, pygame_mod, name, px, bold=False):
        key = (name, px, bold)
        font = self._font_cache.get(key)
        if font is None:
            font = pygame_mod.font.SysFont(name, px, bold=bold)
            self._font_cache[key] = font
        return font

    def _get_bg(self, pygame_mod, target_size):
        """Load and cache Key Art matched 1:1 to target_size (avoids extra blur)."""
        if self._bg_raw is None and os.path.exists(_BG_PATH):
            self._bg_raw = pygame_mod.image.load(_BG_PATH)
            if pygame_mod.display.get_surface() is not None:
                self._bg_raw = self._bg_raw.convert()
        if self._bg_raw is None:
            return None

        if self._bg_raw.get_size() == target_size:
            return self._bg_raw
        if self._bg_scaled is None or self._bg_scaled_size != target_size:
            self._bg_scaled = pygame_mod.transform.smoothscale(self._bg_raw, target_size)
            self._bg_scaled_size = target_size
        return self._bg_scaled

    def _get_ember_sprite(self, pygame_mod, radius):
        """Build cached smooth radial-gradient ash/ember glow sprite (no stepped rings)."""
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
                    a = int(245 * falloff)
                    # Warm golden-amber ember fading smoothly to soft warm ash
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

    def _get_aim_icon(self, pygame_mod, size_px):
        """Build cached 4x supersampled anti-aliased crosshair icon with soft glow."""
        s = max(10, int(size_px))
        cached = self._icon_cache.get(s)
        if cached is not None:
            return cached

        ss = 4
        big = s * ss
        surf = pygame_mod.Surface((big, big), pygame_mod.SRCALPHA)
        cx = cy = big // 2
        r_outer = int(big * 0.27)
        ring_w = max(2, int(big * 0.065))

        # Soft warm radial glow behind the crosshair
        glow_r = int(big * 0.46)
        for rad in range(glow_r, r_outer, -2):
            k = (rad - r_outer) / float(max(1, glow_r - r_outer))
            a = int(38 * (1.0 - k) ** 2.2)
            pygame_mod.draw.circle(surf, (255, 214, 120, a), (cx, cy), rad)

        # Outer ring & center dot
        col_gold = (255, 216, 128, 240)
        col_core = (255, 250, 236, 250)
        pygame_mod.draw.circle(surf, col_gold, (cx, cy), r_outer, ring_w)
        pygame_mod.draw.circle(surf, col_core, (cx, cy), max(2, int(big * 0.065)))

        # Rounded pill ticks on 4 cardinal sides
        tick_len = int(big * 0.14)
        tick_w = max(2, int(big * 0.06))
        gap = int(r_outer * 0.78)
        rad_cap = max(1, tick_w // 2)
        rects = (
            (cx - tick_w // 2, cy - gap - tick_len, tick_w, tick_len),  # top
            (cx - tick_w // 2, cy + gap, tick_w, tick_len),             # bottom
            (cx - gap - tick_len, cy - tick_w // 2, tick_len, tick_w),  # left
            (cx + gap, cy - tick_w // 2, tick_len, tick_w),             # right
        )
        for rx, ry, rw, rh in rects:
            pygame_mod.draw.rect(surf, col_gold, (rx, ry, rw, rh), border_radius=rad_cap)

        out = pygame_mod.transform.smoothscale(surf, (s, s))
        self._icon_cache[s] = out
        return out

    def _get_gradient_streak(self, pygame_mod, w, h):
        """Build cached horizontal brush/fade streak fading from left to right."""
        key = (w, h)
        surf = self._streak_cache.get(key)
        if surf is not None:
            return surf

        surf = pygame_mod.Surface((w, h), pygame_mod.SRCALPHA)
        for x in range(w):
            t = x / float(max(1, w - 1))
            lead = min(1.0, t / 0.08)
            fade = (1.0 - t) ** 1.75
            alpha = int(145 * lead * fade)
            pygame_mod.draw.line(surf, (20, 14, 28, alpha), (x, 0), (x, h - 1))

        self._streak_cache[key] = surf
        return surf

    def _render_spaced(self, pygame_mod, font, text, color, spacing_px, shadow=True):
        """Render uppercase text with explicit letter spacing and soft drop shadow."""
        chars = list(text)
        glyphs = [font.render(ch, True, color) for ch in chars]
        total_w = sum(g.get_width() for g in glyphs) + max(0, len(glyphs) - 1) * spacing_px
        max_h = max((g.get_height() for g in glyphs), default=1)
        pad = 4 if shadow else 0
        out = pygame_mod.Surface((total_w + pad, max_h + pad), pygame_mod.SRCALPHA)

        if shadow:
            s_glyphs = [font.render(ch, True, (8, 10, 18)) for ch in chars]
            sx = 2
            for sg in s_glyphs:
                sg.set_alpha(150)
                out.blit(sg, (sx, 2))
                sx += sg.get_width() + spacing_px

        cx = 0
        for g in glyphs:
            out.blit(g, (cx, 0))
            cx += g.get_width() + spacing_px
        return out

    def draw_overlay(self, screen, dest, scale):
        """Render borderless AAA-style Main Menu over Key Art and floating embers."""
        import pygame

        if self._last_scale != round(scale, 3):
            self._font_cache.clear()
            self._streak_cache.clear()
            self._ember_cache.clear()
            self._icon_cache.clear()
            self._last_scale = round(scale, 3)

        def sx(x):
            return dest.x + int(round(x * scale))

        def sy(y):
            return dest.y + int(round(y * scale))

        def sc(v):
            return max(1, int(round(v * scale)))

        prev_clip = screen.get_clip()
        screen.set_clip(dest)

        # 1. Key Art background fitted 1:1 to dest.size
        bg = self._get_bg(pygame, dest.size)
        if bg is not None:
            screen.blit(bg, dest.topleft)

        # 2. Smooth radial-gradient floating ash / ember particles
        for p in self._embers:
            px = dest.x + int(p.nx * dest.width)
            py = dest.y + int(p.ny * dest.height)
            r = max(4, int(round(p.size * scale * 1.4)))
            twinkle = 0.55 + 0.45 * math.sin(self.tick * 0.08 + p.phase)
            a = int(p.alpha * twinkle)
            sprite = self._get_ember_sprite(pygame, r).copy()
            sprite.fill((255, 255, 255, a), special_flags=pygame.BLEND_RGBA_MULT)
            half = sprite.get_width() // 2
            screen.blit(sprite, (px - half, py - half))

        # 3. Fonts (matching hand-crafted thunderman style for logo & menu)
        f_title = self._get_font(pygame, "thunderman,fragilebombers,fraunces,montserrat", max(22, sc(36)), bold=False)
        f_item = self._get_font(pygame, "thunderman,fragilebombers,fraunces,montserrat", max(12, sc(12.5)), bold=False)
        f_foot = self._get_font(pygame, "alegreya,cormorant,gabarito,inter", max(10, sc(5.5)), bold=False)

        left_x = sx(44)

        # 4. Expressive Hand-Crafted Hero Title (no subtitle)
        t_peace = self._render_spaced(pygame, f_title, "PEACEFUL", (254, 251, 245), sc(1))
        t_war = self._render_spaced(pygame, f_title, "WAR", (255, 212, 120), sc(1))
        title_y = sy(52)
        screen.blit(t_peace, (left_x, title_y))
        screen.blit(t_war, (left_x + t_peace.get_width() + sc(10), title_y))

        # 5. Clean Menu Items + Smooth 4x Supersampled Crosshair Icon
        menu_y0 = sy(126)
        row_step = sc(25)
        bar_h = sc(21)

        # Subtle soft dark gradient backing behind active item
        streak_w = sc(175)
        streak_y = menu_y0 + int(round(self._highlight_idx * row_step))
        streak = self._get_gradient_streak(pygame, streak_w, bar_h)
        screen.blit(streak, (left_x - sc(6), streak_y))

        icon_surf = self._get_aim_icon(pygame, sc(16))
        icon_x = left_x - sc(1)
        icon_y = streak_y + (bar_h - icon_surf.get_height()) // 2
        screen.blit(icon_surf, (icon_x, icon_y))

        display_labels = {
            "PLAY": "New Game",
            "HOW TO PLAY": "How to Play",
            "QUIT": "Quit",
        }
        text_x = left_x + sc(22)
        for i, (label, _desc) in enumerate(self.OPTIONS):
            iy = menu_y0 + i * row_step
            is_active = (i == self.selected)
            pretty = display_labels.get(label, label.title())
            color = (255, 255, 255) if is_active else (228, 224, 222)
            lbl_surf = self._render_spaced(pygame, f_item, pretty, color, sc(0.5))
            if not is_active:
                lbl_surf.set_alpha(205)
            ty = iy + (bar_h - lbl_surf.get_height()) // 2
            screen.blit(lbl_surf, (text_x, ty))

        # 5. Subtle Zelda-style Corner Version & Team Credit (bottom-right)
        ver_surf = self._render_spaced(pygame, f_foot, "Ver. 1.0", (238, 234, 226), 0)
        team_surf = self._render_spaced(pygame, f_foot, "© 2026 8pixs team", (238, 234, 226), 0)
        ver_surf.set_alpha(210)
        team_surf.set_alpha(210)
        margin_r = sc(16)
        margin_b = sc(10)
        screen.blit(team_surf, (dest.right - team_surf.get_width() - margin_r, dest.bottom - team_surf.get_height() - margin_b))
        screen.blit(ver_surf, (dest.right - ver_surf.get_width() - margin_r, dest.bottom - team_surf.get_height() - ver_surf.get_height() - margin_b - sc(1)))

        screen.set_clip(prev_clip)

    def draw(self, cv):
        """Render title screen graphics onto cv and return text tuples (Canvas fallback)."""
        texts = []
        center_x = cv.w // 2

        cv.hline(16, cv.w - 17, 16, BORDER_MUTED)
        cv.hline(16, cv.w - 17, cv.h - 17, BORDER_MUTED)
        cv.vline(16, 16, cv.h - 17, BORDER_MUTED)
        cv.vline(cv.w - 17, 16, cv.h - 17, BORDER_MUTED)

        card_w = 420
        card_h = 60
        card_x = center_x - card_w // 2
        card_y = 36
        draw_panel(cv, card_x, card_y, card_w, card_h, bg_color=(18, 12, 32), border_color=ACCENT_GOLD, alpha=210)

        texts.append(("PEACEFUL WAR", center_x, card_y + 12, TEXT_MAIN, FONT_TITLE, "midtop"))
        texts.append(("TURNS  *  ARTILLERY  *  DESTRUCTIBLE TERRAIN", center_x, card_y + 42, ACCENT_P1, FONT_SMALL, "midtop"))

        menu_y_start = 130
        item_h = 32
        item_w = 280
        item_x = center_x - item_w // 2
        pulse = int(math.sin(self.tick * 0.1) * 25)

        for i, (label, desc) in enumerate(self.OPTIONS):
            iy = menu_y_start + i * (item_h + 8)
            is_active = (i == self.selected)
            if is_active:
                border_col = (
                    min(255, BORDER_ACTIVE[0] + pulse),
                    min(255, BORDER_ACTIVE[1] + pulse),
                    min(255, BORDER_ACTIVE[2] + pulse),
                )
                draw_panel(cv, item_x, iy, item_w, item_h, bg_color=SURFACE_CARD, border_color=border_col, alpha=230)
                arrow_x = item_x + 12
                arrow_y = iy + item_h // 2
                line_bresenham(cv, arrow_x, arrow_y - 4, arrow_x + 6, arrow_y, ACCENT_GOLD)
                line_bresenham(cv, arrow_x, arrow_y + 4, arrow_x + 6, arrow_y, ACCENT_GOLD)
                texts.append((label, item_x + 28, iy + 6, TEXT_HIGHLIGHT, FONT_MED, "topleft"))
                texts.append((desc, item_x + 28, iy + 19, TEXT_MUTED, FONT_SMALL, "topleft"))
            else:
                draw_box(cv, item_x, iy, item_w, item_h, fill=(20, 14, 30), border=BORDER_MUTED)
                texts.append((label, item_x + 28, iy + 9, TEXT_MAIN, FONT_MED, "topleft"))

        footer_y = cv.h - 32
        texts.append(("UP/DOWN: Navigate   ENTER/SPACE: Select   ESC: Back", center_x, footer_y, TEXT_MUTED, FONT_SMALL, "midtop"))
        return texts
