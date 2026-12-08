#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Main Screen
"""

from typing import NoReturn
from kivy.properties import StringProperty, NumericProperty, ObjectProperty
from kivy.clock import Clock
from kivymd.uix.card import MDCard
from kivymd.uix.dialog import MDDialog
from kivymd.uix.floatlayout import MDFloatLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.tab import MDTabsBase
from Utility.Utils import fix_emojis
from View.base_screen import BaseScreenView

from kivy.uix.recycleview.views import RecycleDataViewBehavior


class Tab(MDFloatLayout, MDTabsBase):
    pass


class MLabel(MDLabel):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)


class ChatListItem(RecycleDataViewBehavior, MDCard):
    controller = ObjectProperty()
    id = ObjectProperty()
    jid = StringProperty()
    contact_name = StringProperty()
    last_message = StringProperty()
    timestamp = StringProperty()


class CallListItem(RecycleDataViewBehavior, MDCard):
    # controller = ObjectProperty()
    id = ObjectProperty()
    jid = StringProperty()
    user = StringProperty()
    from_me = NumericProperty()
    timestamp = StringProperty()
    video_call = NumericProperty()
    duration = StringProperty()


class SearchResultItem(RecycleDataViewBehavior, MDCard):
    controller = ObjectProperty()
    chat_id = NumericProperty()
    message_id = NumericProperty()
    jid = StringProperty()
    user = StringProperty()
    snippet = StringProperty()
    timestamp = StringProperty()


class MainScreenView(BaseScreenView):

    search_status = StringProperty('')

    def __init__(self, **kw):
        super(MainScreenView, self).__init__(**kw)
        self.dialog = MDDialog()
        self._search_event = None

    def show_dialog_wait(self) -> NoReturn:
        """Displays a wait dialog while the model is processing data."""
        self.dialog.auto_dismiss = True
        self.dialog.text = "Loading ..."
        self.dialog.open()

    def model_is_changed(self) -> None:
        """
        Called whenever any change has occurred in the data model.
        The view in this method tracks these changes and updates the UI
        according to these changes.
        """
        pass

    def show_chats_list(self, contact_chats):
        self.ids.contact_chat_list.data = [{
            'controller': self.controller,
            'id': chat['_id'],
            'contact_name': chat["user"],
            'last_message': fix_emojis(chat['text_data'], self.app.emojis_font) if chat['text_data'] else '',
            'timestamp': '\n'.join(chat['timestamp'].split(' ')),
            'jid': chat['raw_string_jid'],
        } for chat in contact_chats]

    def build_group_chat_list(self, group_chats):
        self.ids.group_chat_list.data = [{
            'id': chat['_id'],
            'jid': chat.get('raw_string_jid', ''),
            'contact_name': fix_emojis(chat['user'], self.app.emojis_font),
            'last_message': fix_emojis(chat['text_data'], self.app.emojis_font) if chat['text_data'] else '',
            'timestamp': '\n'.join(chat['timestamp'].split(' ')),
            'controller': self.controller,
        } for chat in group_chats]

    def build_calls_list(self, calls):
        self.ids.calls.data = [{
            'id': call['_id'],
            'jid': call['raw_string_jid'],
            'user': fix_emojis(call['user'], self.app.emojis_font),
            'from_me': call['from_me'],
            'video_call': call['video_call'],
            'timestamp': call['timestamp'],
            'duration': str(call['duration']),
        } for call in calls]

    def on_search_text(self, text):
        """Debounced, so typing does not run one database scan per keystroke."""
        if self._search_event is not None:
            self._search_event.cancel()
            self._search_event = None
        text = (text or '').strip()
        if not text:
            self.ids.search_results.data = []
            self.search_status = 'Type to search across all chats'
            return
        self.search_status = 'Searching ...'
        self._search_event = Clock.schedule_once(
            lambda dt: self.controller.search(text), 0.35)

    def show_search_results(self, results, query, limit=200):
        self.ids.search_results.data = [{
            'controller': self.controller,
            'chat_id': result['chat_id'],
            'message_id': result['message_id'],
            'jid': result.get('raw_string_jid') or '',
            'user': fix_emojis(result.get('user') or '', self.app.emojis_font),
            'snippet': fix_emojis((result.get('text_data') or '').strip(), self.app.emojis_font),
            'timestamp': result.get('timestamp') or '',
        } for result in results]
        if results:
            more = '+' if len(results) >= limit else ''
            self.search_status = f'{len(results)}{more} message(s) found for "{query}"'
        else:
            self.search_status = f'No messages found for "{query}"'
