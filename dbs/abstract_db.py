#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
This file describes how the database should look like and what it should return.
Because this app is only a reverse engineering attempt of the Whatsapp database, it is very likely that it might break
in case there have been any updates to the database.

The `schema` variable and the `AbstractDatabase` class are introduced to make it easy to add support to
different versions of databases.
"""

import sqlite3
from abc import ABC, abstractmethod


class AbstractDatabase(ABC):

    def __init__(self, msgstore, wa=None, schema=None):
        self.msgstore = msgstore
        self.wa = wa
        self.contacts = None
        self.schema: dict = schema  # a simple map between the (tables, attributes) used in the code and their real
        # in the database, see the `check_database_schema` method for more details

        msgstore_con = sqlite3.connect(self.msgstore, check_same_thread=False)
        msgstore_con.row_factory = lambda c, r: dict([(col[0], r[idx]) for idx, col in enumerate(c.description)])
        self.msgstore_cursor = msgstore_con.cursor()
        self.sender_column = self.detect_sender_column()
        if wa is not None:
            wa_con = sqlite3.connect(self.wa, check_same_thread=False)
            wa_con.row_factory = lambda c, r: dict([(col[0], r[idx]) for idx, col in enumerate(c.description)])
            self.wa_cursor = wa_con.cursor()
            self.load_contacts(self.wa_cursor)

    def detect_sender_column(self):
        """Which column carries the sender of a message (None for very old
        schemas without participant information)."""
        try:
            columns = {row['name'] for row in self.msgstore_cursor.execute('PRAGMA table_info(message)')}
        except Exception:
            return None
        for candidate in ('sender_jid_row_id', 'remote_resource'):
            if candidate in columns:
                return candidate
        return None

    def sender_sql(self, alias='sender_jid'):
        """SELECT / JOIN fragments exposing the message sender as
        `sender_user` (phone) and `sender_jid` (full jid)."""
        if self.sender_column == 'sender_jid_row_id':
            return (f'LEFT JOIN jid AS {alias} ON {alias}._id = message.sender_jid_row_id',
                    f'{alias}.user AS sender_user, {alias}.raw_string AS sender_jid')
        if self.sender_column == 'remote_resource':
            return ('', 'NULL AS sender_user, message.remote_resource AS sender_jid')
        return ('', 'NULL AS sender_user, NULL AS sender_jid')

    @abstractmethod
    def fetch_contact_chats(self):
        """
        This function should return a list of dicts of the available contact chat views,
        The list should look like this:
       [
            {'_id': 1,
             'user': '123456789',
             'raw_string_jid': '123456789@s.whatsapp.net',
             'text_data': 'See my last message',
             'timestamp': '2022-10-29  17:45:21'
             },
            {'_id': 2,
             'user': '123456780',
             'raw_string_jid': '123456780@s.whatsapp.net',
             'text_data': 'See my last message',
             'timestamp': '2022-04-30  17:45:21'
             },
        ]
        """
        pass

    @abstractmethod
    def fetch_group_chats(self):
        """
        This function should return a list of dicts of the available grou chats
        The list should look like this:
         [
            {'_id': 3,
             'user': 'Group 1', # usually the subject field
             'raw_string_jid': '1234567890987654321@g.us',
             'text_data': 'See my last message',
             'timestamp': '2022-10-29  17:45:21'
             },
            {'_id': 4,
             'user': 'Group 2',
             'raw_string_jid': '1234567809087654321@g.us',
             'text_data': 'See my last message',
             'timestamp': '2022-04-30  17:45:21'
             },
        ]
        """
        pass

    @abstractmethod
    def fetch_calls(self, how_many=None):
        """
        This function should return a list of dicts of the available call logs
        The list should look like this:
        [
            {'_id': 1,
             'from_me': 0,
             'user': '123456789',
             'raw_string_jid': '123456789@s.whatsapp.net',
             'duration': '00:15:12',
             'video_call': 0,
             'timestamp': '2022-10-29  17:45:21'
             },
            {'_id': 2,
             'from_me': 1,
             'user': '123456780',
             'raw_string_jid': '123456780@s.whatsapp.net',
             'duration': '00:15:12',
             'video_call': 1,
             'timestamp': '2022-10-29  17:45:21'
             }
        ]
        """
        pass

    @abstractmethod
    def search_messages(self, query, limit=200):
        """
        Search message text across all chats.

        Returns a list of dicts, newest first:
        [
            {
                'message_id': 321,
                'chat_id': 3,                       # id to pass to fetch_chat
                'raw_string_jid': '123@...',
                'user': '123456789',                # contact number or group subject
                'text_data': 'Hello bro',
                'timestamp': '2022-06-28 22:23:13',
                'from_me': 0
            },
        ]
        """
        pass

    @abstractmethod
    def fetch_chat(self, chat_id):
        """
        This function should return a list of dicts of the available chat messages related to the `chat_id` given as
        input.
        This list should look like this:
         [
                {
                    '_id': 1,
                    'key_id': '4552235ASAASDJKHASH',
                    'from_me': 1,
                    'timestamp': '2022-06-28 22:23:13',
                    'text_data': 'Hello bro, How are you ?',
                    'file_path': None,
                    'message_quoted_text_data': None,
                    'message_quoted_from_me': None,
                    'message_quoted_key_id': None
                },
                {
                    '_id': 1,
                    'key_id': '4552235ASAASDJKHASH',
                    'from_me': 0,
                    'timestamp': '2022-06-28 22:23:13',
                    'text_data': '',
                    'file_path': '/media/images/image.png',
                    'message_quoted_text_data': None,
                    'message_quoted_from_me': None,
                    'message_quoted_key_id': None
                }
        ],
        """
        pass

    def load_contacts(self, wa_cursor):
        sql_query = """
        SELECT 
            jid,
            status,
            display_name,
            number,
            given_name,
            family_name
        FROM 
            wa_contacts
        """
        contacts_list = wa_cursor.execute(sql_query).fetchall()
        self.contacts = {}
        for contact in contacts_list:
            self.contacts[contact['jid']] = contact

    def check_database_schema(self):
        """
        This method checks that the database contains the tables and attributes provided with its schema
        It will fail in case a table (or attribute) does not exist, or it has a different name
        """
        if self.schema is None:
            raise Exception('No schema has been provided!')
        for table in self.schema:
            table_name = self.schema[table]['name']
            attributes = self.schema[table]['attributes']
            sql_query = f"SELECT {','.join(attributes)} from {table_name}"
            self.msgstore_cursor.execute(sql_query).fetchone()  # this will fail if the table or the attributes do not
            # exist
