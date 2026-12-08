#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Helper functions

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version.
This program is distributed in the hope that it will be useful, but WITHOUT
ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
FOR A PARTICULAR PURPOSE. See the GNU General Public License for more details.
You should have received a copy of the GNU General Public License along with
this program. If not, see <http://www.gnu.org/licenses/>.
"""

import os
import hashlib
import shutil
import time
import emoji

_RESOLVE_CACHE = {}
_RESOLVE_MISS_TTL = 60.0  # seconds before an unresolved path is retried
_AUDIO_DURATION_CACHE = {}


def fix_emojis(text, font):
    def add_font(chars, data_dict):
        return f"[font={font}]{chars}[/font]"

    res = emoji.replace_emoji(text, replace=add_font)
    return res

def strip_quotes(path):
    if path.startswith('"') and path.endswith('"'):
        return path[1:-1]
    return path

def check_path(path=None):
    if path is None:
        return True
    else:
        return os.path.exists(path)


def resolve_media_path(wp_dir, file_path):
    """Resolve a `message_media.file_path` value (e.g. 'Media/WhatsApp Images/x.jpg')
    against the Whatsapp directory chosen by the user.

    The directory may be given either as the Whatsapp root
    (.../com.whatsapp) or as its Media sub-folder (.../com.whatsapp/Media), and
    the stored path may or may not start with 'Media/'. Both are handled.
    Returns the existing absolute path, or None.
    """
    if not wp_dir or not file_path:
        return None
    wp_dir = os.path.normpath(strip_quotes(wp_dir))

    # Cache lookups: the media folder may live on a network share, and checking
    # it for every (recycled) chat row would make scrolling crawl / hang.
    key = (os.path.normcase(wp_dir), file_path)
    now = time.time()
    cached = _RESOLVE_CACHE.get(key)
    if cached is not None:
        path, ts = cached
        if path is not None or now - ts < _RESOLVE_MISS_TTL:
            return path

    parts = [p for p in file_path.replace('\\', '/').split('/') if p and p != '.']

    bases = [wp_dir]
    parent = os.path.dirname(wp_dir)
    if os.path.basename(wp_dir).lower() == 'media':
        # user pointed at the Media folder itself
        bases.append(parent)
        bases.append(os.path.dirname(parent))

    candidates = []
    for base in bases:
        if not base:
            continue
        candidates.append(os.path.join(base, *parts))
        if parts and parts[0].lower() == 'media':
            candidates.append(os.path.join(base, 'Media', *parts[1:]))

    for path in candidates:
        if os.path.isfile(path):
            _RESOLVE_CACHE[key] = (path, now)
            return path

    _RESOLVE_CACHE[key] = (None, now)
    return None


IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp'}


def is_image_file(path):
    return bool(path) and os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS


_THUMB_CACHE = {}


def make_thumbnail(path, cache_dir, max_size=256):
    """Create (or reuse) a small PNG preview of an image so chat rows do not
    load multi-megapixel originals from disk/network.

    Results are memoized in-process, so recycled chat rows do not even need a
    stat() on the media folder.

    Returns (thumbnail_path, width, height), or None when the image cannot be
    read (unsupported format, gone, offline share, ...).
    """
    memo_key = (os.path.normcase(os.path.abspath(path)), max_size)
    if memo_key in _THUMB_CACHE:
        return _THUMB_CACHE[memo_key]

    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None
    try:
        stat = os.stat(path)
    except OSError:
        return None

    key = hashlib.md5(
        f'{os.path.normcase(os.path.abspath(path))}|{stat.st_mtime}|{max_size}'.encode('utf-8')
    ).hexdigest()
    target = os.path.join(cache_dir, key + '.png')

    try:
        if not os.path.isfile(target):
            os.makedirs(cache_dir, exist_ok=True)
            with Image.open(path) as image:
                image = ImageOps.exif_transpose(image)
                image.thumbnail((max_size, max_size))
                if image.mode not in ('RGB', 'RGBA'):
                    image = image.convert('RGBA')
                image.save(target, 'PNG')
        with Image.open(target) as thumb:
            result = (target, thumb.width, thumb.height)
    except Exception:
        return None

    _THUMB_CACHE[memo_key] = result
    return result


AUDIO_EXTENSIONS = {'.opus', '.ogg', '.oga', '.m4a', '.mp3', '.aac', '.wav', '.amr', '.flac', '.weba'}


def is_audio_file(path):
    return bool(path) and os.path.splitext(path)[1].lower() in AUDIO_EXTENSIONS


def _register_audio_extensions():
    """Kivy's ffpyplayer audio provider advertises ffmpeg *container* names as
    extensions, so `.opus` (a codec inside an OGG container) is never matched.
    Register a subclass that also accepts the extensions we care about."""
    try:
        from kivy.core.audio import SoundLoader
        from kivy.core.audio.audio_ffpyplayer import SoundFFPy

        class ExtendedSoundFFPy(SoundFFPy):
            @staticmethod
            def extensions():
                return list(SoundFFPy.extensions()) + ['opus', 'oga', 'weba']

        SoundLoader.register(ExtendedSoundFFPy)
    except Exception:
        # ffpyplayer not installed: SDL2 fallback still handles wav/mp3
        pass


def _ogg_opus_duration(path):
    """Read the duration of an OGG/Opus file from its granule positions,
    without decoding it. WhatsApp voice notes (.opus) are OGG containers, and
    Opus always counts at 48 kHz."""
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError:
        return None
    if not data.startswith(b'OggS'):
        return None
    head = data.find(b'OpusHead')
    if head == -1:
        return None
    preskip = int.from_bytes(data[head + 10:head + 12], 'little')
    last = data.rfind(b'OggS')
    if last == -1 or last + 14 > len(data):
        return None
    granule = int.from_bytes(data[last + 6:last + 14], 'little')
    if granule <= 0:
        return None
    return max(0.0, (granule - preskip) / 48000.0)


def audio_duration(path):
    """Length of an audio file in seconds (cached), or None if unreadable."""
    if not path:
        return None
    if path in _AUDIO_DURATION_CACHE:
        return _AUDIO_DURATION_CACHE[path]

    duration = None
    if os.path.splitext(path)[1].lower() in ('.opus', '.ogg', '.oga'):
        duration = _ogg_opus_duration(path)

    if duration is None:
        # fallback for containers we cannot read by hand: ask the decoder.
        # Only done on the UI thread, where Kivy's event loop is running.
        try:
            from kivy.core.audio import SoundLoader
            sound = SoundLoader.load(path)
            if sound is not None:
                duration = sound.length
                sound.unload()
        except Exception:
            duration = None

    _AUDIO_DURATION_CACHE[path] = duration
    return duration


def format_duration(seconds):
    if not seconds or seconds <= 0:
        return ''
    seconds = int(round(seconds))
    return f'{seconds // 60}:{seconds % 60:02d}'


def clear_media_cache(user_data_dir):
    """Remove generated previews so nothing keeps growing in the user profile.
    Called on app start and exit; the cache only needs to live for one session."""
    for name in ('thumbnails', 'media_cache'):
        target = os.path.join(user_data_dir, name)
        if os.path.isdir(target):
            shutil.rmtree(target, ignore_errors=True)
    _THUMB_CACHE.clear()
    _AUDIO_DURATION_CACHE.clear()


_register_audio_extensions()


if __name__ == '__main__':
    pass
