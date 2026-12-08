#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Colour emoji support.

Kivy's text rendering only fills glyphs with a single colour, so colour fonts
(COLR/CPAL, like Segoe UI Emoji) lose their colours and fall back to the
monochrome outline. The app runs Kivy with the PIL text provider, and Pillow
can draw the embedded colour layers - we just have to ask it to.
"""

import os

# Windows ships a proper colour emoji font built into the OS.
WINDOWS_EMOJI_FONTS = [
    r"C:\Windows\Fonts\seguiemj.ttf",
    r"C:\Windows\Fonts\SegoeUIEmoji.ttf",
]

# Used only when no system colour emoji font is found.
FALLBACK_EMOJI_FONT = 'assets/fonts/EmojiOneColor.otf'


def find_color_emoji_font():
    for path in WINDOWS_EMOJI_FONTS:
        if os.path.isfile(path):
            return path
    return FALLBACK_EMOJI_FONT


def enable_color_emoji():
    """Teach Kivy's PIL text provider to draw embedded colour glyphs.

    Returns True when the patch is in place. Safe to call more than once.
    """
    try:
        from kivy.core.text import text_pil
    except Exception:
        return False

    label = text_pil.LabelPIL
    if getattr(label, '_color_emoji_patched', False):
        return True

    def _render_text(self, text, x, y):
        font = self._select_font()
        if not font:
            return

        color = tuple([int(c * 255) for c in self.options['color']])

        # Adjust x and y position to avoid text cutoff
        if self.options['limit_render_to_text_bbox']:
            bbox = font.getbbox(text)
            x -= bbox[0]
            y -= bbox[1]

        try:
            self._pil_draw.text((int(x), int(y)), text, font=font, fill=color,
                                embedded_color=True)
        except Exception:
            # Fonts without a colour table, or a Pillow build without colour
            # glyph support: draw the plain, single-colour glyph.
            self._pil_draw.text((int(x), int(y)), text, font=font, fill=color)

    label._render_text = _render_text
    label._color_emoji_patched = True
    return True
