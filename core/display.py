"""Display — the only file that talks to pygame's window.

It does three things and nothing else:
  1. owns the window (resizable windowed or fullscreen, aspect-preserving scale),
  2. shows a Canvas on it (nearest-neighbour upscale, crisp pixels),
  3. draws text and optional hi-res UI overlays at display resolution.

Everything in the game world is still our own pixels from `core/canvas.py`.
"""

import pygame


class Display:
    def __init__(self, title, width, height, scale=2):
        pygame.init()
        pygame.display.set_caption(title)
        self.w = width
        self.h = height
        self.window_scale = scale
        self.fullscreen = False
        self.scale = float(scale)
        self.dest = pygame.Rect(0, 0, width * scale, height * scale)
        self.screen = None
        self._scaled = None
        self._fonts = {}
        self._last_screen_size = (0, 0)
        self._apply_mode()

    # --- window -----------------------------------------------------------
    def _sync_layout(self):
        """Recalculate aspect-preserving dest rect and scale for current window size."""
        sw, sh = self.screen.get_size()
        self._last_screen_size = (sw, sh)
        fit = min(sw / self.w, sh / self.h) if sw > 0 and sh > 0 else 1.0
        self.scale = max(0.25, fit)
        dw = max(1, int(round(self.w * self.scale)))
        dh = max(1, int(round(self.h * self.scale)))
        self.dest = pygame.Rect((sw - dw) // 2, (sh - dh) // 2, dw, dh)
        self._scaled = None
        self._fonts.clear()

    def _apply_mode(self):
        if self.fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode(
                (self.w * self.window_scale, self.h * self.window_scale),
                pygame.RESIZABLE,
            )
        self._sync_layout()
        self.screen.fill((0, 0, 0))

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self._apply_mode()

    # --- frame ------------------------------------------------------------
    def present(self, canvas, texts=(), overlay_fn=None):
        """Show the canvas, optional hi-res overlay, then any text tuples on top."""
        if self.screen.get_size() != self._last_screen_size:
            self._sync_layout()

        if self.dest.size != self.screen.get_size():
            self.screen.fill((0, 0, 0))

        frame = pygame.image.frombuffer(canvas.buf, (canvas.w, canvas.h), "RGB")
        if self.dest.size == (canvas.w, canvas.h):
            self.screen.blit(frame, self.dest.topleft)
        else:
            if self._scaled is None or self._scaled.get_size() != self.dest.size:
                self._scaled = pygame.Surface(self.dest.size).convert(frame)
            pygame.transform.scale(frame, self.dest.size, self._scaled)
            self.screen.blit(self._scaled, self.dest.topleft)

        if overlay_fn is not None:
            overlay_fn(self.screen, self.dest, self.scale)

        for item in texts:
            self._draw_text(*item)
        pygame.display.flip()

    def _font(self, px):
        font = self._fonts.get(px)
        if font is None:
            font = pygame.font.SysFont("dejavusansmono,monospace", px)
            self._fonts[px] = font
        return font

    def _draw_text(self, text, x, y, color, size=10, anchor="topleft"):
        px = max(8, int(size * self.scale))
        surf = self._font(px).render(str(text), True, color)
        px_x = self.dest.x + int(x * self.scale)
        px_y = self.dest.y + int(y * self.scale)
        rect = surf.get_rect(**{anchor: (px_x, px_y)})
        self.screen.blit(surf, rect)

    def save(self, path):
        pygame.image.save(self.screen, path)

    def close(self):
        pygame.quit()
