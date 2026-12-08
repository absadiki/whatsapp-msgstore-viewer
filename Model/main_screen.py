from Model.base_model import BaseScreenModel
from dbs.abstract_db import AbstractDatabase


class MainScreenModel(BaseScreenModel):
    """
    Implements the logic of the
    :class:`~View.main_screen.MainScreen.MainScreenView` class.
    """

    def __init__(self, base):
        self.base: AbstractDatabase = base

    def set_base(self, base):
        self.base = base

    def get_contact_chats(self):
        contact_chat_list = self.base.fetch_contact_chats()
        if self.base.contacts is not None:
            for contact_chat in contact_chat_list:
                raw_jid = contact_chat.get('raw_string_jid')
                if raw_jid in self.base.contacts:
                    display_name = self.base.contacts[raw_jid].get('display_name', '')
                    if display_name:
                        contact_chat['user'] = f"{display_name} <{contact_chat['user']}>"
                    else:
                        contact_chat['user'] = f"{contact_chat['user']}"
                else:
                    print(f"Contact {raw_jid} does not exist")
        return contact_chat_list

    def get_group_chats(self):
        group_chat_list = self.base.fetch_group_chats()
        return group_chat_list

    def get_calls(self, how_many=None):
        calls = self.base.fetch_calls(how_many)
        contacts = self.base.contacts or {}
        # show contact names (with their number) instead of bare numbers
        for call in calls:
            jid = call.get('raw_string_jid')
            contact = contacts.get(jid)
            number = call.get('user') or ''
            if not contact:
                continue
            name = (contact.get('display_name')
                    or ' '.join(filter(None, (contact.get('given_name'), contact.get('family_name'))))
                    or '')
            display_number = contact.get('number') or ''
            if len(''.join(ch for ch in display_number if ch.isdigit())) < 10:
                # some contacts carry a truncated legacy number
                display_number = number or display_number
            if name and display_number:
                call['user'] = f'{name} <{display_number}>'
            elif name:
                call['user'] = name
            elif display_number:
                call['user'] = display_number
        return calls

    def get_status(self, jid):
        try:
            st = self.base.contacts[jid]['status']
            if st is not None:
                return st
            else:
                raise KeyError
        except Exception:
            return "<No Status>"

    def search_messages(self, query, limit=200):
        """Search message text across all chats, with contact display names."""
        query = (query or '').strip()
        if not query:
            return []
        results = self.base.search_messages(query, limit)
        if self.base.contacts is not None:
            for result in results:
                jid = result.get('raw_string_jid') or ''
                if jid.endswith('@g.us'):
                    continue  # group results already show the subject
                contact = self.base.contacts.get(jid)
                if contact:
                    display_name = contact.get('display_name') or ''
                    if display_name and display_name != result['user']:
                        result['user'] = f"{display_name} <{result['user']}>"
        return results
