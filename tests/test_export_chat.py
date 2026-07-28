import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import export_chat


class NormalizeMessageTests(unittest.TestCase):
    def test_group_message_uses_self_wxid(self):
        session = {
            "chat": "项目群",
            "username": "group@chatroom",
            "is_group": True,
        }
        message = {
            "timestamp": 1_700_000_000_123,
            "sender": "我的群昵称",
            "sender_username": "wxid_me",
            "content": "收到",
            "type": "文本",
        }

        normalized = export_chat.normalize_message(
            message, session, self_wxid="wxid_me"
        )

        self.assertEqual(normalized["sender"], "me")
        self.assertEqual(normalized["timestamp"], 1_700_000_000)
        self.assertEqual(normalized["type"], "text")
        self.assertEqual(normalized["sender_username"], "wxid_me")

    def test_private_chat_follows_wx_cli_sender_convention(self):
        session = {
            "chat": "张三",
            "username": "wxid_friend",
            "is_group": False,
        }
        incoming = {
            "timestamp": 100,
            "sender": "",
            "content": "在吗",
            "type": "text",
        }
        outgoing = {
            "timestamp": 101,
            "sender": "我",
            "content": "在",
            "type": "text",
        }

        self.assertEqual(
            export_chat.normalize_message(incoming, session)["sender"], "other"
        )
        self.assertEqual(
            export_chat.normalize_message(outgoing, session)["sender"], "me"
        )

    def test_explicit_direction_takes_priority(self):
        session = {
            "chat": "张三",
            "username": "wxid_friend",
            "is_group": False,
        }
        message = {
            "time": "2026-07-28 10:30",
            "direction": "outgoing",
            "content": "你好",
        }

        normalized = export_chat.normalize_message(message, session)

        self.assertEqual(normalized["sender"], "me")
        self.assertGreater(normalized["timestamp"], 0)

    def test_infers_self_wxid_from_private_messages(self):
        session = {
            "chat": "张三",
            "username": "wxid_friend",
            "is_group": False,
        }
        messages = [
            {"sender_username": "wxid_friend", "content": "在吗"},
            {"sender_username": "wxid_me", "content": "在"},
            {"sender_username": "wxid_me", "content": "什么事"},
        ]

        inferred = export_chat._infer_self_wxid(messages, session)

        self.assertEqual(inferred, "wxid_me")


class WxCliExportTests(unittest.TestCase):
    def test_export_writes_normalized_chats_and_index(self):
        session_payload = {
            "sessions": [
                {
                    "chat": "项目群",
                    "username": "group@chatroom",
                    "chat_type": "group",
                },
                {
                    "chat": "订阅号",
                    "username": "official",
                    "chat_type": "official_account",
                },
            ],
            "meta": {"status": "ok"},
        }
        history_payload = {
            "messages": [
                {
                    "timestamp": 200,
                    "sender": "同事",
                    "sender_username": "wxid_other",
                    "content": "进度？",
                    "type": "text",
                },
                {
                    "timestamp": 100,
                    "sender": "我",
                    "sender_username": "wxid_me",
                    "content": "开始了",
                    "type": "text",
                },
            ],
            "meta": {"status": "ok"},
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(
                export_chat,
                "_run_json",
                side_effect=[session_payload, history_payload],
            ):
                result = export_chat.export_with_wx_cli(
                    output_dir=temp_dir,
                    wx_command=sys.executable,
                    self_wxid="wxid_me",
                )

            self.assertEqual(result["session_count"], 1)
            self.assertEqual(result["message_count"], 2)
            self.assertEqual(result["files"], [result["files"][0]])

            chat_path = Path(temp_dir) / result["files"][0]
            with chat_path.open(encoding="utf-8") as chat_file:
                chat = json.load(chat_file)
            self.assertEqual(
                [message["timestamp"] for message in chat["messages"]],
                [100, 200],
            )
            self.assertEqual(chat["messages"][0]["sender"], "me")
            self.assertEqual(chat["messages"][1]["sender"], "同事")

            with (Path(temp_dir) / export_chat.INDEX_FILENAME).open(
                encoding="utf-8"
            ) as index_file:
                index = json.load(index_file)
            self.assertEqual(index["files"], result["files"])
            self.assertEqual(index["session_meta"]["status"], "ok")

    def test_safe_filename_has_no_path_separator(self):
        filename = export_chat._safe_filename("../危险/会话", "wxid_x", 1)
        self.assertNotIn("/", filename)
        self.assertNotIn("..", filename)
        self.assertTrue(filename.endswith(".json"))


if __name__ == "__main__":
    unittest.main()
