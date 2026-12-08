from Model.base_model import BaseScreenModel
from dbs.abstract_db import AbstractDatabase


class ChatScreenModel(BaseScreenModel):
    """
    Implements the logic of the
    :class:`~View.main_screen.ChatScreen.ChatScreenView` class.
    """
    def __init__(self, base):
        self.base: AbstractDatabase = base

    def get_chat(self, chat_id):
        messages = self.base.fetch_chat(chat_id)
        for message in messages:
            message['sender_name'] = self.sender_name(message)
        return messages

    def sender_name(self, message):
        """Display name of a group message's sender ('' when unknown)."""
        raw_jid = message.get('sender_jid') or ''
        if not raw_jid or raw_jid.endswith('@g.us'):
            return ''
        contact = (self.base.contacts or {}).get(raw_jid)
        if contact:
            name = contact.get('display_name') or contact.get('given_name')
            if name:
                return name
            number = contact.get('number')
            if number:
                return number
        user = message.get('sender_user') or raw_jid.split('@')[0]
        return user or ''
