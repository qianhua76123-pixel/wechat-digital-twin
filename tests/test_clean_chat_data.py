import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import clean_chat_data


class DiscoverChatFilesTests(unittest.TestCase):
    def test_export_index_is_authoritative(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            first = Path(temp_dir) / "first.json"
            stale = Path(temp_dir) / "stale.json"
            first.write_text("{}", encoding="utf-8")
            stale.write_text("{}", encoding="utf-8")
            (Path(temp_dir) / "_export_index.json").write_text(
                json.dumps({"files": ["first.json"]}), encoding="utf-8"
            )

            files = clean_chat_data.discover_chat_files(temp_dir)

            self.assertEqual(files, [str(first)])

    def test_index_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            valid = Path(temp_dir) / "valid.json"
            valid.write_text("{}", encoding="utf-8")
            (Path(temp_dir) / "_export_index.json").write_text(
                json.dumps({"files": ["../outside.json"]}), encoding="utf-8"
            )

            files = clean_chat_data.discover_chat_files(temp_dir)

            self.assertEqual(files, [str(valid)])


class ContactSelectionTests(unittest.TestCase):
    def test_exact_wxid_match_wins_over_partial_name(self):
        with tempfile.TemporaryDirectory() as input_dir:
            chats = [
                {
                    "contact_remark": "小张",
                    "username": "wxid_first",
                    "is_group": False,
                    "messages": [],
                },
                {
                    "contact_remark": "小张同事",
                    "username": "wxid_second",
                    "is_group": False,
                    "messages": [],
                },
            ]
            paths = []
            for index, chat in enumerate(chats):
                path = Path(input_dir) / f"{index}.json"
                path.write_text(
                    json.dumps(chat, ensure_ascii=False), encoding="utf-8"
                )
                paths.append(str(path))

            selected, path = clean_chat_data.select_contact_chat(paths, "小张")

            self.assertEqual(selected["username"], "wxid_first")
            self.assertEqual(path, paths[0])

    def test_ambiguous_display_name_requires_wxid(self):
        with tempfile.TemporaryDirectory() as input_dir:
            paths = []
            for index in range(2):
                chat = {
                    "contact_remark": "小张",
                    "username": f"wxid_{index}",
                    "is_group": False,
                    "messages": [],
                }
                path = Path(input_dir) / f"{index}.json"
                path.write_text(
                    json.dumps(chat, ensure_ascii=False), encoding="utf-8"
                )
                paths.append(str(path))

            with self.assertRaisesRegex(
                clean_chat_data.ContactSelectionError, "完整 wxid"
            ):
                clean_chat_data.select_contact_chat(paths, "小张")

    def test_group_chat_cannot_be_selected_as_contact(self):
        with tempfile.TemporaryDirectory() as input_dir:
            path = Path(input_dir) / "group.json"
            path.write_text(
                json.dumps(
                    {
                        "contact_remark": "朋友群",
                        "username": "friends@chatroom",
                        "is_group": True,
                        "messages": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(
                clean_chat_data.ContactSelectionError, "没有找到私聊联系人"
            ):
                clean_chat_data.select_contact_chat([str(path)], "朋友群")


class ContactDatasetTests(unittest.TestCase):
    def test_cleaner_extracts_target_messages_and_me_to_target_pair(self):
        with (
            tempfile.TemporaryDirectory() as input_dir,
            tempfile.TemporaryDirectory() as output_dir,
        ):
            chat = {
                "contact_remark": "张三",
                "username": "wxid_zhangsan",
                "is_group": False,
                "messages": [
                    {
                        "timestamp": 100,
                        "sender": "张三",
                        "content": "先说一句",
                        "type": "text",
                    },
                    {
                        "timestamp": 101,
                        "sender": "me",
                        "content": "在吗",
                        "type": "text",
                    },
                    {
                        "timestamp": 102,
                        "sender": "张三",
                        "content": "在",
                        "type": "text",
                    },
                ],
            }
            chat_name = "chat.json"
            (Path(input_dir) / chat_name).write_text(
                json.dumps(chat, ensure_ascii=False), encoding="utf-8"
            )
            (Path(input_dir) / "_export_index.json").write_text(
                json.dumps({"files": [chat_name]}), encoding="utf-8"
            )
            argv = [
                "clean_chat_data.py",
                "--input-dir",
                input_dir,
                "--output-dir",
                output_dir,
                "--contact",
                "张三",
            ]

            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(
                io.StringIO()
            ):
                clean_chat_data.main()

            profile = json.loads(
                (Path(output_dir) / "contact_style_profile.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(profile["target_contact"]["username"], "wxid_zhangsan")
            self.assertEqual(profile["total_text_messages"], 2)
            self.assertEqual(profile["messages_from_me"], 1)

            message_text = (Path(output_dir) / "contact_messages.txt").read_text(
                encoding="utf-8"
            )
            self.assertIn("先说一句", message_text)
            self.assertIn("[张三]", message_text)

            pair = json.loads(
                (Path(output_dir) / "conversation_pairs.jsonl")
                .read_text(encoding="utf-8")
                .strip()
            )
            self.assertEqual(pair["target_reply"], "在")
            self.assertEqual(pair["context"], ["[我说] 在吗"])
            self.assertNotIn("my_reply", pair)

            distillation = (
                Path(output_dir) / "distillation_input.md"
            ).read_text(encoding="utf-8")
            self.assertIn("# 张三 - 数字分身蒸馏材料", distillation)
            self.assertIn("短消息（<=5 字符）：100.0%", distillation)


if __name__ == "__main__":
    unittest.main()
