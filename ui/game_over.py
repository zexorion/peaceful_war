"""Game Over / Match Results screen.

Provides:
  - draw(cv): Canvas-only fallback (used by unit tests).
  - draw_overlay(screen, dest, scale): Frosted-glass victory modal matching
    Title & How To Play visual style (`thunderman`, gliding crosshair icon).
"""

from ui.theme import (
    FONT_TITLE,
    FONT_MED,
    FONT_SMALL,
    TEXT_MAIN,
    TEXT_MUTED,
    TEXT_HIGHLIGHT,
    ACCENT_P1,
    ACCENT_P2,
    ACCENT_GOLD,
    SURFACE_CARD,
    BORDER_MUTED,
    BORDER_ACTIVE,
    draw_box,
    draw_panel,
)


class GameOverScreen:
    """Displays victory outcome and match stats."""

    _DISPLAY = {
        "PLAY AGAIN": "Play Again",
        "RETURN TO MENU": "Main Menu",
    }

    def __init__(self, winner=0, total_turns=12):
        self.winner = winner
        self.total_turns = total_turns
        self.selected = 0
        self._highlight_idx = 0.0
        self.options = ["PLAY AGAIN", "RETURN TO MENU"]
        self._font_cache = {}
        self._icon_cache = {}
        self._last_scale = None

    def next_option(self):
        self.selected = (self.selected + 1) % len(self.options)

    def prev_option(self):
        self.selected = (self.selected - 1) % len(self.options)

    def update(self, dt=1.0):
        self._highlight_idx += (self.selected - self._highlight_idx) * 0.24
        if abs(self.selected - self._highlight_idx) < 0.005:
            self._highlight_idx = float(self.selected)

    def _get_font(self, pygame_mod, name, px, bold=False):
        key = (name, px, bold)
        font = self._font_cache.get(key)
        if font is None:
            font = pygame_mod.font.SysFont(name, px, bold=bold)
            self._font_cache[key] = font
        return font

    def _get_aim_icon(self, pygame_mod, size_px):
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

        glow_r = int(big * 0.46)
        for rad in range(glow_r, r_outer, -2):
            k = (rad - r_outer) / float(max(1, glow_r - r_outer))
            a = int(38 * (1.0 - k) ** 2.2)
            pygame_mod.draw.circle(surf, (255, 214, 120, a), (cx, cy), rad)

        col_gold = (255, 216, 128, 240)
        col_core = (255, 250, 236, 250)
        pygame_mod.draw.circle(surf, col_gold, (cx, cy), r_outer, ring_w)
        pygame_mod.draw.circle(surf, col_core, (cx, cy), max(2, int(big * 0.065)))

        tick_len = int(big * 0.14)
        tick_w = max(2, int(big * 0.06))
        gap = int(r_outer * 0.78)
        rad_cap = max(1, tick_w // 2)
        for rx, ry, rw, rh in (
            (cx - tick_w // 2, cy - gap - tick_len, tick_w, tick_len),
            (cx - tick_w // 2, cy + gap, tick_w, tick_len),
            (cx - gap - tick_len, cy - tick_w // 2, tick_len, tick_w),
            (cx + gap, cy - tick_w // 2, tick_len, tick_w),
        ):
            pygame_mod.draw.rect(surf, col_gold, (rx, ry, rw, rh), border_radius=rad_cap)

        out = pygame_mod.transform.smoothscale(surf, (s, s))
        self._icon_cache[s] = out
        return out

    def _render_shadowed(self, pygame_mod, font, text, color):
        fg = font.render(text, True, color)
        bg = font.render(text, True, (8, 10, 18))
        bg.set_alpha(160)
        out = pygame_mod.Surface((fg.get_width() + 3, fg.get_height() + 3), pygame_mod.SRCALPHA)
        out.blit(bg, (2, 2))
        out.blit(fg, (0, 0))
        return out

    def draw_overlay(self, screen, dest, scale):
        """Render frosted-glass victory modal over the match scene."""
        import pygame

        if self._last_scale != round(scale, 3):
            self._font_cache.clear()
            self._icon_cache.clear()
            self._last_scale = round(scale, 3)

        def sc(v):
            return max(1, int(round(v * scale)))

        prev_clip = screen.get_clip()
        screen.set_clip(dest)

        veil = pygame.Surface(dest.size, pygame.SRCALPHA)
        veil.fill((12, 10, 22, 155))
        screen.blit(veil, dest.topleft)

        winner_col = (76, 178, 255) if self.winner == 0 else (248, 120, 72)
        winner_name = "Player 1 Wins" if self.winner == 0 else "Player 2 Wins"

        card_w, card_h = sc(290), sc(196)
        card_rect = pygame.Rect(dest.centerx - card_w // 2, dest.centery - card_h // 2, card_w, card_h)
        glass = pygame.Surface(card_rect.size, pygame.SRCALPHA)
        pygame.draw.rect(glass, (18, 14, 28, 200), glass.get_rect(), border_radius=sc(10))
        pygame.draw.rect(glass, (*winner_col, 140), glass.get_rect(), width=max(1, sc(1.2)), border_radius=sc(10))
        screen.blit(glass, card_rect.topleft)

        f_title = self._get_font(pygame, "thunderman,fragilebombers,fraunces,montserrat", max(18, sc(25)), bold=False)
        f_sub = self._get_font(pygame, "thunderman,fragilebombers,fraunces,montserrat", max(12, sc(13)), bold=False)
        f_stat = self._get_font(pygame, "gabarito,rubik,inter", max(10, sc(9.5)), bold=True)
        f_item = self._get_font(pygame, "thunderman,fragilebombers,fraunces,montserrat", max(12, sc(12.5)), bold=False)

        v_surf = self._render_shadowed(pygame, f_title, "VICTORY", (255, 214, 124))
        screen.blit(v_surf, v_surf.get_rect(midtop=(card_rect.centerx, card_rect.y + sc(16))))

        w_surf = self._render_shadowed(pygame, f_sub, winner_name, winner_col)
        screen.blit(w_surf, w_surf.get_rect(midtop=(card_rect.centerx, card_rect.y + sc(48))))

        stat_surf = self._render_shadowed(pygame, f_stat, f"Total Turns: {self.total_turns}", (218, 214, 210))
        screen.blit(stat_surf, stat_surf.get_rect(midtop=(card_rect.centerx, card_rect.y + sc(78))))

        menu_y0 = card_rect.y + sc(114)
        row_step = sc(28)
        bar_h = sc(22)
        icon_surf = self._get_aim_icon(pygame, sc(15))
        streak_y = menu_y0 + int(round(self._highlight_idx * row_step))
        screen.blit(icon_surf, (card_rect.x + sc(66), streak_y + (bar_h - icon_surf.get_height()) // 2))

        for i, raw in enumerate(self.options):
            iy = menu_y0 + i * row_step
            is_active = (i == self.selected)
            label = self._DISPLAY.get(raw, raw.title())
            col = (255, 255, 255) if is_active else (218, 214, 210)
            lbl_surf = self._render_shadowed(pygame, f_item, label, col)
            if not is_active:
                lbl_surf.set_alpha(200)
            screen.blit(lbl_surf, (card_rect.x + sc(88), iy + (bar_h - lbl_surf.get_height()) // 2))

        screen.set_clip(prev_clip)

    def draw(self, cv):
        """Canvas fallback (used by unit tests)."""
        texts = []
        center_x = cv.w // 2
        center_y = cv.h // 2

        for y in range(0, cv.h, 2):
            for x in range(0, cv.w, 2):
                cv.blend_pixel(x, y, (10, 6, 16), 140)

        card_w, card_h = 340, 210
        card_x, card_y = center_x - card_w // 2, center_y - card_h // 2
        winner_color = ACCENT_P1 if self.winner == 0 else ACCENT_P2
        winner_name = "PLAYER 1" if self.winner == 0 else "PLAYER 2"

        draw_panel(cv, card_x, card_y, card_w, card_h, bg_color=SURFACE_CARD, border_color=winner_color, alpha=235)
        texts.append(("VICTORY!", center_x, card_y + 16, ACCENT_GOLD, FONT_TITLE, "midtop"))
        texts.append(("%s DOMINATES THE BATTLEFIELD" % winner_name, center_x, card_y + 48, winner_color, FONT_MED, "midtop"))

        stats_y = card_y + 76
        draw_box(cv, card_x + 24, stats_y, card_w - 48, 42, fill=(20, 14, 30), border=BORDER_MUTED)
        texts.append(("TOTAL TURNS: %d" % self.total_turns, center_x, stats_y + 8, TEXT_MAIN, FONT_SMALL, "midtop"))
        texts.append(("HONORABLE COMBAT CONCLUDED", center_x, stats_y + 24, TEXT_MUTED, FONT_SMALL, "midtop"))

        btn_y, btn_w, btn_h = card_y + 130, 180, 24
        btn_x = center_x - btn_w // 2
        for i, opt in enumerate(self.options):
            iy = btn_y + i * (btn_h + 8)
            if i == self.selected:
                draw_box(cv, btn_x, iy, btn_w, btn_h, fill=(50, 36, 68), border=BORDER_ACTIVE)
                texts.append((opt, center_x, iy + 5, TEXT_HIGHLIGHT, FONT_SMALL, "midtop"))
            else:
                draw_box(cv, btn_x, iy, btn_w, btn_h, fill=(24, 16, 36), border=BORDER_MUTED)
                texts.append((opt, center_x, iy + 5, TEXT_MUTED, FONT_SMALL, "midtop"))

        texts.append(("UP/DOWN: Navigate   ENTER: Select", center_x, card_y + card_h - 18, (140, 125, 150), FONT_SMALL, "midtop"))
        return texts
