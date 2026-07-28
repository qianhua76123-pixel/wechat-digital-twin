import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import deep_analysis


class LoadConversationPairsTests(unittest.TestCase):
    def test_loads_target_reply_schema(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "pairs.jsonl"
            input_path.write_text(
                json.dumps(
                    {
                        "contact": "张三",
                        "context": ["[我说] 在吗"],
                        "target_reply": "在",
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )

            pairs = deep_analysis.load_conversation_pairs(str(input_path))

            self.assertEqual(pairs[0]["target_reply"], "在")

    def test_accepts_legacy_my_reply_schema(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "pairs.jsonl"
            input_path.write_text(
                json.dumps({"chat": "旧数据", "my_reply": "兼容"})
                + "\n",
                encoding="utf-8",
            )

            pairs = deep_analysis.load_conversation_pairs(str(input_path))

            self.assertEqual(pairs[0]["target_reply"], "兼容")

    def test_rejects_pair_without_reply(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "pairs.jsonl"
            input_path.write_text("{}\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "target_reply"):
                deep_analysis.load_conversation_pairs(str(input_path))


class DeepAnalysisMainTests(unittest.TestCase):
    def test_analysis_writes_selected_contact_identity(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "pairs.jsonl"
            records = [
                {
                    "contact": "张三",
                    "contact_username": "wxid_zhangsan",
                    "context": ["[我说] 在吗"],
                    "target_reply": "在",
                    "timestamp": 100,
                },
                {
                    "contact": "张三",
                    "contact_username": "wxid_zhangsan",
                    "context": ["[我说] 吃饭了吗"],
                    "target_reply": "吃了哈哈",
                    "timestamp": 200,
                },
            ]
            input_path.write_text(
                "\n".join(
                    json.dumps(record, ensure_ascii=False)
                    for record in records
                )
                + "\n",
                encoding="utf-8",
            )
            argv = [
                "deep_analysis.py",
                "--input",
                str(input_path),
                "--output-dir",
                temp_dir,
            ]

            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(
                io.StringIO()
            ):
                deep_analysis.main()

            result = json.loads(
                (Path(temp_dir) / "deep_analysis.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(
                result["target_contact"],
                {
                    "display_name": "张三",
                    "username": "wxid_zhangsan",
                },
            )
            self.assertEqual(result["reply_stats"]["total_pairs"], 2)
            self.assertEqual(result["style_patterns"]["humor"], 1)


if __name__ == "__main__":
    unittest.main()
