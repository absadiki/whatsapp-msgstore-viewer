#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Chat Screen
"""

import os
import time
from typing import NoReturn
from PIL import Image
from kivy.uix.behaviors import ButtonBehavior
from kivy.properties import OptionProperty, StringProperty, DictProperty, NumericProperty, ObjectProperty, BooleanProperty
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.dialog import MDDialog
from kivymd.uix.behaviors import RectangularRippleBehavior, CommonElevationBehavior
from kivymd.uix.spinner import MDSpinner
from Utility.Utils import (fix_emojis, check_path, resolve_media_path, is_image_file,
                           make_thumbnail, is_audio_file, audio_duration, format_duration)
from View.MainScreen.main_screen import MLabel
from View.base_screen import BaseScreenView
import webbrowser
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivymd.toast import toast

# One voice note plays at a time, app-wide.
_ACTIVE_AUDIO = {'path': None, 'sound': None, 'event': None, 'widget': None}

# Deterministic per-sender colours for group chats.
SENDER_COLORS = [
    [0.85, 0.25, 0.2, 1],
    [0.13, 0.47, 0.78, 1],
    [0.11, 0.53, 0.28, 1],
    [0.68, 0.42, 0.09, 1],
    [0.5, 0.28, 0.7, 1],
    [0.0, 0.48, 0.48, 1],
]

_PENDING_COPY = {'widget': None, 'event': None}


def _cancel_pending_copy(*args):
    """Cancel any scheduled long-press copy (a release or a new gesture wins)."""
    event = _PENDING_COPY['event']
    if event is not None:
        event.cancel()
    _PENDING_COPY['widget'] = None
    _PENDING_COPY['event'] = None


def stop_active_audio():
    state = _ACTIVE_AUDIO
    stopped_path = state['path']
    if state['event'] is not None:
        state['event'].cancel()
    sound = state['sound']
    if sound is not None:
        try:
            sound.stop()
            sound.unload()
        except Exception:
            pass
    widget = state['widget']
    state.update(path=None, sound=None, event=None, widget=None)
    # Only reset the icon if the row still shows the note we just stopped.
    if widget is not None and getattr(widget, 'audio_path', None) == stopped_path:
        try:
            widget.audio_icon = 'play'
        except Exception:
            pass

class RV(RecycleView):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)


class Attachment(ButtonBehavior, RectangularRippleBehavior, CommonElevationBehavior, MLabel):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)


class Quote(MLabel):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)


class ChatMessage(RecycleDataViewBehavior, MDBoxLayout):
    index = 0
    txt_data = StringProperty()
    raw_text = StringProperty()
    from_me = NumericProperty()  # 1 -> me;
    timestamp = StringProperty()
    media_filename = StringProperty()
    file_path = ObjectProperty(allownone=True)
    text_width = NumericProperty()
    msg_quoted_text_data = StringProperty()
    message_quoted_from_me = NumericProperty(allownone=True)
    thumbnail_source = StringProperty('')
    thumb_width = NumericProperty(0)
    thumb_height = NumericProperty(0)
    media_path = StringProperty('')
    audio_path = StringProperty('')
    audio_label = StringProperty('')
    audio_icon = StringProperty('play')
    highlighted = BooleanProperty(False)
    sender_name = StringProperty('')
    show_sender = BooleanProperty(False)
    sender_color = ObjectProperty([0.85, 0.25, 0.2, 1])
    dialog = None

    # Copy gestures (right click, long press, double click)
    _last_tap = 0.0
    _window_bound = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not ChatMessage._window_bound:
            Window.bind(on_touch_up=_cancel_pending_copy)
            ChatMessage._window_bound = True

    def copy_message_text(self):
        """Copy the message's plain text (no markup, emojis preserved)."""
        text = (self.raw_text or '').strip()
        if not text:
            toast('Nothing to copy')
            return
        Clipboard.copy(text)
        toast('Message copied')

    def _long_press_copy(self, dt):
        if _PENDING_COPY['widget'] is not self:
            return
        _cancel_pending_copy()
        self.copy_message_text()

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)

        if touch.button == 'right':
            self.copy_message_text()
            return True

        now = time.time()
        if now - self._last_tap < 0.4:
            self._last_tap = 0.0
            _cancel_pending_copy()
            self.copy_message_text()
            return True
        self._last_tap = now

        _cancel_pending_copy()
        _PENDING_COPY['widget'] = self
        _PENDING_COPY['event'] = Clock.schedule_once(self._long_press_copy, 0.6)
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        # a scroll/drag is not a long press
        if _PENDING_COPY['widget'] is self and (abs(touch.dy) > 5 or abs(touch.dx) > 5):
            _cancel_pending_copy()
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if _PENDING_COPY['widget'] is self:
            _cancel_pending_copy()
        return super().on_touch_up(touch)

    def dialog_dismiss(self):
        del self.dialog

    def hide_dialog(self):
        self.dialog.dismiss()

    def show_dialog(self, msg, title=None, auto_dismiss=True) -> NoReturn:
        """Displays a wait dialog while the model is processing data."""
        self.dialog = MDDialog(title='Login', radius=[20, 7, 20, 7])
        self.dialog.bind(on_dismiss=lambda x: self.dialog_dismiss())
        self.dialog.auto_dismiss = auto_dismiss
        if title:
            self.dialog.title = title + '\n'
        self.dialog.text = msg
        if not auto_dismiss:
            progress = MDSpinner(determinate=False, size_hint=(None, None), size=(48, 48), pos_hint={'right: 1'})
            self.dialog.add_widget(progress)
        self.dialog.open()

    def open_media(self, file_path):
        print(f'Opening {file_path}')
        app = MDApp.get_running_app()
        if app.wp_dir is None and not os.path.isabs(file_path):
            self.show_dialog(msg='No Whatsapp directory has been provided.\n'
                                 'To View this file, provide the `Whatsapp directory path` in the login screen', title='Error')
            return
        if os.path.isabs(file_path):
            path = file_path
        else:
            wp_dir = os.path.normpath(app.wp_dir)
            if not check_path(wp_dir):
                self.show_dialog(msg=f'The Whatsapp media directory\n`{wp_dir}`\n'
                                     'is currently not reachable. If it is on a network share (NAS), '
                                     'check that the share is online, then try again.',
                                 title='Media unavailable')
                return
            path = resolve_media_path(wp_dir, file_path)
        if path is None or not check_path(path):
            self.show_dialog(msg=f'{path or file_path}\n'
                                 'Does not exist, Maybe the file was removed or you provided an incorrect'
                                 '`Whatsapp directory path`',
                             title='Error')
            return
        try:
            # Windows: hand the file to its registered default application
            # (Photos, Media Player, ...). Also works for UNC/network paths.
            os.startfile(path)
        except AttributeError:
            # not on Windows
            webbrowser.open(path)
        except OSError:
            webbrowser.open(path)

    def get_msg_widget(self):
        return self.ids['msg_content']

    def load_thumbnail(self, file_path, max_size=220):
        """Resolve `file_path` and prepare the inline preview: a small picture
        for images, a duration badge for voice notes."""
        self.thumbnail_source = ''
        self.thumb_width = 0
        self.thumb_height = 0
        self.media_path = ''
        self.audio_path = ''
        self.audio_label = ''
        self.audio_icon = 'play'

        app = MDApp.get_running_app()
        wp_dir = getattr(app, 'wp_dir', None)
        if not wp_dir or not file_path:
            return
        path = resolve_media_path(wp_dir, file_path)
        if not path:
            return
        self.media_path = path

        if is_audio_file(path):
            self.audio_path = path
            duration = audio_duration(path)
            label = format_duration(duration)
            self.audio_label = f'Voice note ({label})' if label else 'Voice note'
            if _ACTIVE_AUDIO['path'] == path:
                self.audio_icon = 'pause'
            return

        if not is_image_file(path):
            return

        cache_dir = os.path.join(app.user_data_dir, 'thumbnails')
        thumb = make_thumbnail(path, cache_dir)
        if thumb is None:
            return
        thumb_path, width, height = thumb
        scale = min(float(max_size) / width, float(max_size) / height, 1.0)
        self.thumb_width = width * scale
        self.thumb_height = height * scale
        self.thumbnail_source = thumb_path

    def toggle_audio(self):
        """Play/pause this voice note inside the app. The filename link below
        still opens it with the Windows default player."""
        if not self.audio_path:
            return
        if _ACTIVE_AUDIO['path'] == self.audio_path:
            stop_active_audio()
            return

        stop_active_audio()
        sound = SoundLoader.load(self.audio_path)
        if sound is None:
            self.show_dialog(msg=f'{self.audio_path}\nCould not be played inside the app. '
                                 'Click the file name to open it with the default player.',
                             title='Audio')
            return

        sound.play()
        length = sound.length if sound.length and sound.length > 0 else 0
        event = Clock.schedule_once(lambda dt: stop_active_audio(), length + 0.1)
        _ACTIVE_AUDIO.update(path=self.audio_path, sound=sound, event=event, widget=self)
        self.audio_icon = 'pause'

    def refresh_view_attrs(self, rv, index, data):
        self.index = index
        self._last_tap = 0.0
        if _PENDING_COPY['widget'] is self:
            _cancel_pending_copy()
        self.raw_text = data.get('text_data') or ''
        self.txt_data = fix_emojis(data['text_data'], MDApp.get_running_app().emojis_font)
        self.sender_name = data.get('sender_name') or ''
        self.show_sender = bool(data.get('show_sender') and self.sender_name)
        if self.show_sender:
            self.sender_color = SENDER_COLORS[hash(self.sender_name) % len(SENDER_COLORS)]
        if data['file_path'] is not None:
            self.media_filename = data['file_path'].split('/')[-1]
            self.load_thumbnail(data['file_path'])
        else:
            self.media_filename = ''
            self.load_thumbnail(None)

        if data['message_quoted_text_data'] is not None:
            self.msg_quoted_text_data = fix_emojis(data['message_quoted_text_data'], MDApp.get_running_app().emojis_font)
        else:
            self.msg_quoted_text_data = ''

        return super().refresh_view_attrs(rv, index, data)

    def refresh_view_layout(self, rv, index, layout, viewport):
        return super().refresh_view_layout(rv, index, layout, viewport)


class ChatScreenView(BaseScreenView):
    active = True
    text = 'text'
    image = 'image'
    selected_user = StringProperty()
    status = StringProperty()

    def __init__(self, **kw):
        super(ChatScreenView, self).__init__(**kw)
        self.dialog = MDDialog()
        self.dialog.bind(on_dismiss=lambda x: print('run something on dialog dismissed'))
        self.image = 'image'
        self.selected_user = self.app.selected_user

    def dialog_dismiss(self):
        del self.dialog

    def hide_dialog(self):
        self.dialog.dismiss()

    def show_dialog(self, msg, title=None, auto_dismiss=True) -> NoReturn:
        self.dialog = MDDialog(title='Login', radius=[20, 7, 20, 7])
        self.dialog.bind(on_dismiss=lambda x: self.dialog_dismiss())
        self.dialog.auto_dismiss = auto_dismiss
        if title:
            self.dialog.title = title + '\n'
        self.dialog.text = msg
        if not auto_dismiss:
            progress = MDSpinner(determinate=False, size_hint=(None, None), size=(48, 48), pos_hint={'right: 1'})
            self.dialog.add_widget(progress)
        self.dialog.open()

    def show_chat_messages(self, chat_messages):
        highlight_id = getattr(self.app, 'search_message_id', None)
        self.app.search_message_id = None
        is_group = (getattr(self.app, 'selected_jid', '') or '').endswith('@g.us')

        for message in chat_messages:
            message['highlighted'] = highlight_id is not None and message.get('_id') == highlight_id
            message['show_sender'] = bool(
                is_group and message.get('from_me') == 0 and message.get('sender_name'))

        self.ids.rvbox.clear_widgets()
        self.ids.rv.data = chat_messages

        index = None
        if highlight_id is not None:
            ids = [message.get('_id') for message in chat_messages]
            if highlight_id in ids:
                index = ids.index(highlight_id)

        if index is None:
            Clock.schedule_once(lambda dt: self.scroll_to_bottom(), 0)
            return

        total = max(len(chat_messages) - 1, 1)
        fraction = max(0.0, 1.0 - index / total)

        def scroll_to_hit(dt):
            self.ids.rv.scroll_y = fraction

        # twice: once as soon as data is applied, once after layout settles
        Clock.schedule_once(scroll_to_hit, 0.05)
        Clock.schedule_once(scroll_to_hit, 0.35)
        
    def scroll_to_bottom(self):
        self.ids.rv.scroll_y = 0 

    def model_is_changed(self) -> None:
        """
        Called whenever any change has occurred in the data model.
        The view in this method tracks these changes and updates the UI
        according to these changes.
        """
