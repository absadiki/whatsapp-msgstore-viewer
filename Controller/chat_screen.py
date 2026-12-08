import importlib
import os
import traceback

import multitasking
from kivy.clock import mainthread
from kivymd.app import MDApp

import Model.chat_screen
import View.ChatScreen.chat_screen
from Utility.Utils import resolve_media_path, is_image_file, make_thumbnail, fix_emojis

# We have to manually reload the view module in order to apply the
# changes made to the code on a subsequent hot reload.
# If you no longer need a hot reload, you can delete this instruction.
importlib.reload(View.ChatScreen.chat_screen)


class ChatScreenController:
    # How many image previews to build before the chat is shown. The rest are
    # cached afterwards, in the background, newest first.
    PRELOAD_MEDIA = 25

    def __init__(self, model):
        self.model: Model.chat_screen.ChatScreenModel = model
        self.view = View.ChatScreen.chat_screen.ChatScreenView(controller=self, model=self.model)
        self.view.bind(on_enter=self.on_enter)
        self._thumb_token = 0

    def get_view(self) -> View.ChatScreen.chat_screen:
        return self.view

    @mainthread
    def task_finished(self, chat_messages):
        self.view.show_chat_messages(chat_messages)
        self.view.hide_dialog()

    @multitasking.task
    def get_chat(self, chat_id):
        try:
            chat_messages = self.model.get_chat(chat_id)
        except Exception:
            traceback.print_exc()
            chat_messages = []

        self._thumb_token += 1
        token = self._thumb_token
        media_paths = [row['file_path'] for row in reversed(chat_messages)
                       if row.get('file_path')]

        try:
            index = self.cache_media(media_paths, 0, token, stop_after=self.PRELOAD_MEDIA)
        except Exception:
            traceback.print_exc()
            index = 0

        # Chat can be shown now: the latest previews are ready
        self.task_finished(chat_messages)

        try:
            # ... and the rest keeps caching in the background (still newest
            # first), until the user opens another chat
            self.cache_media(media_paths, index, token, stop_after=None)
        except Exception:
            traceback.print_exc()

    def cache_media(self, media_paths, start, token, stop_after=None):
        """Build previews for `media_paths` starting at `start`.

        Returns the index it stopped at. Cancels silently when a newer chat has
        been opened in the meantime (token changed).
        """
        app = MDApp.get_running_app()
        wp_dir = getattr(app, 'wp_dir', None)
        if not wp_dir:
            return start
        cache_dir = os.path.join(app.user_data_dir, 'thumbnails')

        index = start
        warmed = 0
        while index < len(media_paths):
            if token != self._thumb_token:
                return index
            if stop_after is not None and warmed >= stop_after:
                return index

            path = resolve_media_path(wp_dir, media_paths[index])
            if path and is_image_file(path):
                make_thumbnail(path, cache_dir)
                warmed += 1
            index += 1
        return index

    def on_enter(self, *args):
        chat_id = self.view.app.selected_chat_id
        self.view.selected_user = fix_emojis(self.view.app.selected_user,
                                             self.view.app.emojis_font)
        self.view.status = fix_emojis(self.view.app.status,
                                      self.view.app.emojis_font)
        self.view.show_dialog(msg='Loading chat ...', title='Please wait', auto_dismiss=False)
        self.get_chat(chat_id)

    def previous_screen(self):
        self.view.app.screens_manager.current = self.view.app.screens_manager.previous()