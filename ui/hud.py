"""HUD (Heads-Up Display) overlay for Peaceful War.

Provides:
  - draw(cv, state_data): Canvas-only fallback (used by unit tests).
  - draw_overlay(screen, dest, scale, state_data): Crisp frosted-glass HUD
    matching the Title & How To Play visual style (`thunderman` + `gabarito`).
"""

from algo.lines import line_bresenham
from ui.theme import (
    FONT_SMALL,
    TEXT_MAIN,
    TEXT_MUTED,
    TEXT_HIGHLIGHT,
    ACCENT_P1,
    ACCENT_P2,
    ACCENT_GOLD,
    HP_FULL,
    HP_MID,
    HP_LOW,
    BORDER_MUTED,
    draw_horizontal_bar,
    draw_panel,
)


def get_hp_color(ratio):
    """Return green, yellow, or red depending on remaining HP percentage."""
    if ratio > 0.5:
        return HP_FULL
    if ratio > 0.25:
        return HP_MID
    return HP_LOW


class HUD:
    """Renders the game HUD during match play."""

    def __init__(self):
        self._font_cache = {}
        self._last_scale = None

    def _get_font(self, pygame_mod, name, px, bold=False):
        key = (name, px, bold)
        font = self._font_cache.get(key)
        if font is None:
            font = pygame_mod.font.SysFont(name, px, bold=bold)
            self._font_cache[key] = font
        return font

    def _render_shadowed(self, pygame_mod, font, text, color):
        fg = font.render(text, True, color)
        bg = font.render(text, True, (8, 10, 18))
        bg.set_alpha(160)
        out = pygame_mod.Surface((fg.get_width() + 3, fg.get_height() + 3), pygame_mod.SRCALPHA)
        out.blit(bg, (2, 2))
        out.blit(fg, (0, 0))
        return out

    def _draw_glass_pill(self, pygame_mod, screen, rect, radius, bg_alpha=125):
        card = pygame_mod.Surface(rect.size, pygame_mod.SRCALPHA)
        pygame_mod.draw.rect(card, (16, 14, 28, bg_alpha), card.get_rect(), border_radius=radius)
        screen.blit(card, rect.topleft)

    def _draw_bar(self, pygame_mod, screen, rect, ratio, fill_col, radius, track_rgba=(255, 255, 255, 24)):
        ratio = max(0.0, min(1.0, ratio))
        bar_bg = pygame_mod.Surface(rect.size, pygame_mod.SRCALPHA)
        pygame_mod.draw.rect(bar_bg, track_rgba, bar_bg.get_rect(), border_radius=radius)
        inner_w = int(round(rect.width * ratio))
        if inner_w > 0:
            fill_rect = pygame_mod.Rect(0, 0, max(radius * 2, inner_w), rect.height)
            fill_rect.width = min(rect.width, fill_rect.width)
            pygame_mod.draw.rect(bar_bg, (*fill_col, 240), fill_rect, border_radius=radius)
        screen.blit(bar_bg, rect.topleft)

    def _draw_turn_dot(self, pygame_mod, screen, cx, cy, r, col):
        pygame_mod.draw.circle(screen, (8, 10, 18), (cx + 1, cy + 1), r)
        pygame_mod.draw.circle(screen, col, (cx, cy), r)

    def draw_overlay(self, screen, dest, scale, state_data):
        """Render clean, compact HUD over the live battlefield."""
        import pygame

        if self._last_scale != round(scale, 3):
            self._font_cache.clear()
            self._last_scale = round(scale, 3)

        def sx(x):
            return dest.x + int(round(x * scale))

        def sy(y):
            return dest.y + int(round(y * scale))

        def sc(v):
            return max(1, int(round(v * scale)))

        turn = state_data.get("turn", 0)
        p1_hp = state_data.get("p1_hp", 100)
        p2_hp = state_data.get("p2_hp", 100)
        angle = state_data.get("angle", 45.0)
        power = state_data.get("power", 55)
        fuel = state_data.get("fuel", 48)
        max_fuel = max(1, state_data.get("max_fuel", 48))
        weapon = state_data.get("weapon", "SHELL")

        f_name = self._get_font(pygame, "thunderman,fragilebombers,fraunces,montserrat", max(10, sc(9.5)), bold=False)
        f_val = self._get_font(pygame, "gabarito,rubik,inter", max(9, sc(8.5)), bold=True)
        f_small = self._get_font(pygame, "gabarito,rubik,inter", max(8, sc(7.5)), bold=True)

        p1_col = (120, 196, 255)
        p2_col = (255, 142, 92)
        gold_col = (255, 214, 124)
        rad = sc(6)

        prev_clip = screen.get_clip()
        screen.set_clip(dest)

        # ---------------------------------------------------------------------
        # 1. Top-Left: Clean Floating Player 1 (No Card / No Border Box)
        # ---------------------------------------------------------------------
        bar_w = sc(112)
        top_y = sy(10)
        p1_x = sx(14)
        dot_r = max(2, sc(2.2))

        if turn == 0:
            self._draw_turn_dot(pygame, screen, p1_x + dot_r, top_y + sc(6), dot_r, p1_col)
        p1_x_off = sc(8) if turn == 0 else 0
        p1_title = self._render_shadowed(pygame, f_name, "Player 1", p1_col if turn == 0 else (224, 220, 228))
        p1_hp_txt = self._render_shadowed(pygame, f_val, f"{int(p1_hp)}", (250, 248, 244))
        screen.blit(p1_title, (p1_x + p1_x_off, top_y))
        screen.blit(p1_hp_txt, (p1_x + bar_w - p1_hp_txt.get_width(), top_y + sc(1)))

        p1_bar = pygame.Rect(p1_x, top_y + sc(15), bar_w, max(3, sc(4)))
        self._draw_bar(
            pygame,
            screen,
            p1_bar,
            p1_hp / 100.0,
            get_hp_color(p1_hp / 100.0),
            sc(2),
            track_rgba=(14, 12, 24, 118),
        )

        # ---------------------------------------------------------------------
        # 2. Top-Right: Clean Floating Player 2 (No Card / No Border Box)
        # ---------------------------------------------------------------------
        p2_x = dest.right - sc(14) - bar_w
        if turn == 1:
            self._draw_turn_dot(pygame, screen, p2_x + bar_w - dot_r, top_y + sc(6), dot_r, p2_col)
        p2_r_off = sc(8) if turn == 1 else 0
        p2_title = self._render_shadowed(pygame, f_name, "Player 2", p2_col if turn == 1 else (224, 220, 228))
        p2_hp_txt = self._render_shadowed(pygame, f_val, f"{int(p2_hp)}", (250, 248, 244))
        screen.blit(p2_hp_txt, (p2_x, top_y + sc(1)))
        screen.blit(p2_title, (p2_x + bar_w - p2_title.get_width() - p2_r_off, top_y))

        p2_bar = pygame.Rect(p2_x, top_y + sc(15), bar_w, max(3, sc(4)))
        self._draw_bar(
            pygame,
            screen,
            p2_bar,
            p2_hp / 100.0,
            get_hp_color(p2_hp / 100.0),
            sc(2),
            track_rgba=(14, 12, 24, 118),
        )

        # ---------------------------------------------------------------------
        # 3. Bottom-Left: Combined Compact Pill (Angle · Power · Fuel)
        # ---------------------------------------------------------------------
        bot_y = dest.bottom - sc(30)
        ctrl_rect = pygame.Rect(sx(12), bot_y, sc(198), sc(20))
        self._draw_glass_pill(pygame, screen, ctrl_rect, rad, bg_alpha=128)

        ang_lbl = self._render_shadowed(pygame, f_small, "ANG", (188, 194, 208))
        ang_val = self._render_shadowed(pygame, f_val, f"{int(round(angle))}°", gold_col)
        pow_lbl = self._render_shadowed(pygame, f_small, "POW", (188, 194, 208))
        pow_val = self._render_shadowed(pygame, f_val, f"{int(power)}%", gold_col)
        fuel_lbl = self._render_shadowed(pygame, f_small, "FUEL", (188, 194, 208))

        cy = ctrl_rect.centery
        x_cur = ctrl_rect.x + sc(9)
        screen.blit(ang_lbl, (x_cur, cy - ang_lbl.get_height() // 2))
        x_cur += ang_lbl.get_width() + sc(4)
        screen.blit(ang_val, (x_cur, cy - ang_val.get_height() // 2))
        x_cur += sc(30)

        screen.blit(pow_lbl, (x_cur, cy - pow_lbl.get_height() // 2))
        x_cur += pow_lbl.get_width() + sc(4)
        screen.blit(pow_val, (x_cur, cy - pow_val.get_height() // 2))
        x_cur += sc(32)

        screen.blit(fuel_lbl, (x_cur, cy - fuel_lbl.get_height() // 2))
        x_cur += fuel_lbl.get_width() + sc(5)
        f_bar = pygame.Rect(x_cur, cy - sc(2), ctrl_rect.right - x_cur - sc(9), sc(4))
        self._draw_bar(pygame, screen, f_bar, fuel / float(max_fuel), (108, 224, 152), sc(2))

        # ---------------------------------------------------------------------
        # 4. Bottom-Right: Compact Borderless Weapon Pill
        # ---------------------------------------------------------------------
        wep_up = weapon.upper()
        if wep_up == "SHELL":
            wep_col = p1_col
        elif wep_up == "LASER":
            wep_col = (255, 112, 140)
        else:
            wep_col = (255, 168, 86)

        wep_rect = pygame.Rect(dest.right - sc(12) - sc(92), bot_y, sc(92), sc(20))
        self._draw_glass_pill(pygame, screen, wep_rect, rad, bg_alpha=128)
        wep_val = self._render_shadowed(pygame, f_name, weapon.title(), wep_col)
        wep_tab = self._render_shadowed(pygame, f_small, "Tab", (180, 186, 200))
        screen.blit(wep_val, (wep_rect.x + sc(9), wep_rect.centery - wep_val.get_height() // 2))
        screen.blit(wep_tab, (wep_rect.right - wep_tab.get_width() - sc(9), wep_rect.centery - wep_tab.get_height() // 2))

        screen.set_clip(prev_clip)

    def draw(self, cv, state_data):
        """Canvas fallback (used by unit tests)."""
        texts = []
        turn = state_data.get("turn", 0)
        p1_hp = state_data.get("p1_hp", 100)
        p2_hp = state_data.get("p2_hp", 100)
        angle = state_data.get("angle", 45.0)
        power = state_data.get("power", 55)
        wind = state_data.get("wind", 0)
        weapon = state_data.get("weapon", "SHELL")

        p1_bar_w, p1_bar_h = 110, 10
        p1_x, p1_y = 16, 12
        p1_border = ACCENT_P1 if turn == 0 else BORDER_MUTED
        draw_panel(cv, p1_x - 4, p1_y - 3, p1_bar_w + 38, p1_bar_h + 16, bg_color=(18, 12, 28), border_color=p1_border, alpha=180)
        texts.append(("P1 [ACTIVE]" if turn == 0 else "P1", p1_x, p1_y, ACCENT_P1 if turn == 0 else TEXT_MUTED, FONT_SMALL, "topleft"))
        texts.append(("%d HP" % p1_hp, p1_x + p1_bar_w + 28, p1_y + 11, TEXT_MAIN, FONT_SMALL, "topright"))
        draw_horizontal_bar(cv, p1_x, p1_y + 12, p1_bar_w, p1_bar_h, p1_hp / 100.0, get_hp_color(p1_hp / 100.0))

        p2_bar_w, p2_bar_h = 110, 10
        p2_x, p2_y = cv.w - 16 - p2_bar_w, 12
        p2_border = ACCENT_P2 if turn == 1 else BORDER_MUTED
        draw_panel(cv, p2_x - 34, p2_y - 3, p2_bar_w + 38, p2_bar_h + 16, bg_color=(18, 12, 28), border_color=p2_border, alpha=180)
        texts.append(("P2 [ACTIVE]" if turn == 1 else "P2", cv.w - 16, p2_y, ACCENT_P2 if turn == 1 else TEXT_MUTED, FONT_SMALL, "topright"))
        texts.append(("%d HP" % p2_hp, p2_x - 28, p2_y + 11, TEXT_MAIN, FONT_SMALL, "topleft"))
        draw_horizontal_bar(cv, p2_x, p2_y + 12, p2_bar_w, p2_bar_h, p2_hp / 100.0, get_hp_color(p2_hp / 100.0))

        center_x = cv.w // 2
        wind_card_w, wind_card_h = 100, 24
        wind_x, wind_y = center_x - wind_card_w // 2, 10
        draw_panel(cv, wind_x, wind_y, wind_card_w, wind_card_h, bg_color=(20, 14, 32), border_color=BORDER_MUTED, alpha=190)

        arrow_cy = wind_y + 16
        if wind != 0:
            arrow_len = min(28, int(abs(wind) * 2.8))
            if wind > 0:
                ax0, ax1 = center_x - arrow_len // 2, center_x + arrow_len // 2
                line_bresenham(cv, ax0, arrow_cy, ax1, arrow_cy, ACCENT_GOLD)
                line_bresenham(cv, ax1 - 4, arrow_cy - 3, ax1, arrow_cy, ACCENT_GOLD)
                line_bresenham(cv, ax1 - 4, arrow_cy + 3, ax1, arrow_cy, ACCENT_GOLD)
            else:
                ax0, ax1 = center_x + arrow_len // 2, center_x - arrow_len // 2
                line_bresenham(cv, ax0, arrow_cy, ax1, arrow_cy, ACCENT_GOLD)
                line_bresenham(cv, ax1 + 4, arrow_cy - 3, ax1, arrow_cy, ACCENT_GOLD)
                line_bresenham(cv, ax1 + 4, arrow_cy + 3, ax1, arrow_cy, ACCENT_GOLD)
            wind_desc = "WIND %s%d" % ("+" if wind > 0 else "", wind)
        else:
            wind_desc = "WIND CALM"
            cv.set_pixel(center_x, arrow_cy, ACCENT_GOLD)
        texts.append((wind_desc, center_x, wind_y + 3, TEXT_MAIN, FONT_SMALL, "midtop"))

        bot_y = cv.h - 26
        draw_panel(cv, 16, bot_y - 2, 85, 20, bg_color=(20, 14, 32), border_color=BORDER_MUTED, alpha=190)
        texts.append(("ANG: %d°" % int(angle), 22, bot_y + 2, TEXT_HIGHLIGHT, FONT_SMALL, "topleft"))

        power_box_w = 140
        power_x = center_x - power_box_w // 2
        draw_panel(cv, power_x, bot_y - 2, power_box_w, 20, bg_color=(20, 14, 32), border_color=BORDER_MUTED, alpha=190)
        draw_horizontal_bar(cv, power_x + 8, bot_y + 11, power_box_w - 16, 5, power / 100.0, ACCENT_GOLD)
        texts.append(("POW: %d%%" % int(power), center_x, bot_y + 1, TEXT_MAIN, FONT_SMALL, "midtop"))

        draw_panel(cv, cv.w - 106, bot_y - 2, 90, 20, bg_color=(20, 14, 32), border_color=BORDER_MUTED, alpha=190)
        texts.append(("WEAPON: %s" % weapon, cv.w - 100, bot_y + 2, ACCENT_P1 if weapon == "SHELL" else ACCENT_P2, FONT_SMALL, "topleft"))
        return texts
