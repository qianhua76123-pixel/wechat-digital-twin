"""
蒸馏前女友 - Step 2: clean one selected WeChat contact's messages.

Outputs:
  1. contact_messages.txt         — The selected contact's text messages
  2. conversation_pairs.jsonl     — "I said" → target reply pairs
  3. contact_style_profile.json   — The selected contact's style statistics
  4. distillation_input.md        — Raw material for digital-twin generation

Usage:
  python scripts/clean_chat_data.py --contact "联系人备注名"
  python scripts/clean_chat_data.py --contact wxid_xxx --input-dir /path/to/exported_chats
"""
import argparse
import glob
import json
import os
import re
from collections import Counter
from datetime import datetime


EXCLUDED_MESSAGE_TYPES = {
    "image",
    "video",
    "voice",
    "sticker",
    "system",
    "call",
    "location",
    "contact_card",
    "transfer",
}


class ContactSelectionError(ValueError):
    """Raised when a private WeChat contact cannot be selected uniquely."""


def discover_chat_files(chat_dir):
    """Prefer the latest export index so stale files do not pollute a rerun."""
    index_path = os.path.join(chat_dir, "_export_index.json")
    try:
        with open(index_path, "r", encoding="utf-8") as index_file:
            index = json.load(index_file)
    except (OSError, json.JSONDecodeError):
        index = {}

    indexed_files = index.get("files", [])
    if isinstance(indexed_files, list):
        chat_files = []
        for filename in indexed_files:
            if not isinstance(filename, str):
                continue
            # Export indexes contain basenames only. Reject path traversal from
            # hand-edited or untrusted index files.
            if (
                filename != os.path.basename(filename)
                or not filename.endswith(".json")
            ):
                continue
            path = os.path.join(chat_dir, filename)
            if os.path.isfile(path):
                chat_files.append(path)
        if chat_files:
            return chat_files

    chat_files = glob.glob(os.path.join(chat_dir, "*.json"))
    return sorted(
        path
        for path in chat_files
        if os.path.basename(path) != "_export_index.json"
    )


def _chat_aliases(chat):
    aliases = []
    for key in ("contact_remark", "contact_nick_name", "chat", "username"):
        value = str(chat.get(key, "") or "").strip()
        if value and value not in aliases:
            aliases.append(value)
    return aliases


def _contact_name(chat):
    aliases = _chat_aliases(chat)
    return aliases[0] if aliases else "未命名联系人"


def _contact_description(chat):
    name = _contact_name(chat)
    username = str(chat.get("username", "") or chat.get("chat", "") or "").strip()
    return f"{name} ({username})" if username and username != name else name


def select_contact_chat(chat_files, contact_query):
    """Return one private chat matching a display name, remark, or wxid.

    Exact matches win. A unique partial match is accepted for convenience.
    Group chats are deliberately excluded because they do not represent one
    contact and would mix multiple people's language patterns.
    """
    query = str(contact_query or "").strip()
    if not query:
        raise ContactSelectionError("联系人不能为空，请通过 --contact 指定备注名或 wxid。")

    candidates = []
    for path in chat_files:
        try:
            with open(path, "r", encoding="utf-8") as chat_file:
                chat = json.load(chat_file)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(chat, dict):
            continue
        aliases = _chat_aliases(chat)
        is_group = (
            bool(chat.get("is_group"))
            or str(chat.get("chat_type", "")).lower() == "group"
            or any(alias.endswith("@chatroom") for alias in aliases)
        )
        if is_group or not aliases:
            continue
        candidates.append({"path": path, "chat": chat, "aliases": aliases})

    folded_query = query.casefold()
    exact_matches = [
        candidate
        for candidate in candidates
        if any(alias.casefold() == folded_query for alias in candidate["aliases"])
    ]
    matches = exact_matches
    if not matches:
        matches = [
            candidate
            for candidate in candidates
            if any(folded_query in alias.casefold() for alias in candidate["aliases"])
        ]

    if len(matches) == 1:
        return matches[0]["chat"], matches[0]["path"]

    if len(matches) > 1:
        descriptions = "、".join(
            _contact_description(candidate["chat"]) for candidate in matches[:10]
        )
        raise ContactSelectionError(
            f"联系人“{query}”匹配到多个私聊：{descriptions}。请改用完整 wxid。"
        )

    available = "、".join(
        _contact_description(candidate["chat"]) for candidate in candidates[:10]
    )
    suffix = f" 可选联系人示例：{available}。" if available else ""
    raise ContactSelectionError(
        f"没有找到私聊联系人“{query}”。请先完成导出，或检查备注名/wxid。{suffix}"
    )


def _text_messages(messages):
    text_messages = []
    for source_order, message in enumerate(messages):
        if not isinstance(message, dict):
            continue
        message_type = str(message.get("type", "") or "").strip().lower()
        content = str(message.get("content", "") or "").strip()
        if message_type in EXCLUDED_MESSAGE_TYPES:
            continue
        if not content or content.startswith("<") or message_type.startswith("type_"):
            continue
        normalized = dict(message)
        normalized["content"] = content
        normalized["_source_order"] = source_order
        text_messages.append(normalized)
    text_messages.sort(
        key=lambda message: (
            message.get("timestamp", 0) or 0,
            message["_source_order"],
        )
    )
    return text_messages


def build_contact_dataset(chat):
    """Build target-contact messages, reply pairs, and raw counters."""
    contact_name = _contact_name(chat)
    username = str(chat.get("username", "") or chat.get("chat", "") or "").strip()
    text_messages = _text_messages(chat.get("messages", []))

    target_messages = []
    conversation_pairs = []
    punctuation_stats = Counter()
    line_break_count = 0
    emoji_count = 0
    messages_from_me = 0
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"
        "\U0001F300-\U0001F5FF"
        "\U0001F680-\U0001F6FF"
        "\U0001F900-\U0001F9FF"
        "\U0001FA00-\U0001FA6F"
        "\U0001FA70-\U0001FAFF"
        "\U00002702-\U000027B0"
        "\U0001F1E0-\U0001F1FF"
        "]+",
        flags=re.UNICODE,
    )

    for index, message in enumerate(text_messages):
        sender = str(message.get("sender", "") or "").strip()
        content = message["content"]
        timestamp = message.get("timestamp", 0) or 0

        if sender == "me":
            messages_from_me += 1
            continue

        target_messages.append((timestamp, contact_name, content))
        punctuation_stats.update(
            [character for character in content if character in "！？。~…，、；：\"'（）【】《》"]
        )
        line_break_count += content.count("\n")
        if emoji_pattern.search(content):
            emoji_count += 1

        # Pair the target's reply with the closest preceding message from me,
        # preserving up to five messages of local conversational context.
        context_messages = []
        found_my_message = False
        for previous_index in range(index - 1, max(index - 6, -1), -1):
            previous = text_messages[previous_index]
            previous_content = previous["content"]
            previous_sender = str(previous.get("sender", "") or "").strip()
            context_messages.insert(0, (previous_sender, previous_content))
            if previous_sender == "me":
                found_my_message = True
                break

        if found_my_message:
            context_parts = [
                f"[我说] {context_content}"
                if context_sender == "me"
                else f"[TA说] {context_content}"
                for context_sender, context_content in context_messages
            ]
            conversation_pairs.append(
                {
                    "contact": contact_name,
                    "contact_username": username,
                    "context": context_parts,
                    "target_reply": content,
                    "timestamp": timestamp,
                }
            )

    target_messages.sort(key=lambda item: item[0])
    return {
        "contact_name": contact_name,
        "contact_username": username,
        "target_messages": target_messages,
        "conversation_pairs": conversation_pairs,
        "punctuation_stats": punctuation_stats,
        "line_break_count": line_break_count,
        "emoji_count": emoji_count,
        "messages_from_me": messages_from_me,
        "total_chat_text_messages": len(text_messages),
    }


def _write_outputs(output_dir, dataset, source_path):
    contact_name = dataset["contact_name"]
    username = dataset["contact_username"]
    target_messages = dataset["target_messages"]
    conversation_pairs = dataset["conversation_pairs"]
    punctuation_stats = dataset["punctuation_stats"]

    message_lengths = [len(content) for _, _, content in target_messages]
    if message_lengths:
        message_lengths.sort()
        avg_len = sum(message_lengths) / len(message_lengths)
        median_len = message_lengths[len(message_lengths) // 2]
        max_len = message_lengths[-1]
        min_len = message_lengths[0]
        short_messages = sum(1 for length in message_lengths if length <= 5)
        medium_messages = sum(1 for length in message_lengths if 5 < length <= 20)
        long_messages = sum(1 for length in message_lengths if length > 20)
    else:
        avg_len = median_len = max_len = min_len = 0
        short_messages = medium_messages = long_messages = 0

    word_frequency = Counter()
    for _, _, content in target_messages:
        compact_content = re.sub(r"[^\w一-鿿]", "", content)
        for ngram_length in (1, 2):
            for index in range(len(compact_content) - ngram_length + 1):
                word_frequency[
                    compact_content[index : index + ngram_length]
                ] += 1

    top_bigrams = [
        word
        for word, _ in word_frequency.most_common(50)
        if len(word) >= 2
    ][:30]
    top_characters = [
        word for word, _ in word_frequency.most_common(30) if len(word) == 1
    ]
    top_punctuation = punctuation_stats.most_common(10)

    messages_path = os.path.join(output_dir, "contact_messages.txt")
    print("\n[2/4] Writing contact_messages.txt ...")
    with open(messages_path, "w", encoding="utf-8") as output_file:
        output_file.write(f"# WeChat Messages From: {contact_name}\n")
        output_file.write(f"# Username: {username or 'unknown'}\n")
        output_file.write(f"# Total: {len(target_messages)} text messages\n")
        output_file.write(f"{'=' * 60}\n\n")
        for timestamp, _, content in target_messages:
            date_string = (
                datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M")
                if timestamp
                else "unknown"
            )
            output_file.write(f"[{date_string}] [{contact_name}]\n")
            output_file.write(f"{content}\n")
            output_file.write(f"{'-' * 40}\n")
    print(f"  Saved to {messages_path}")

    pairs_path = os.path.join(output_dir, "conversation_pairs.jsonl")
    print("\n[3/4] Writing conversation_pairs.jsonl ...")
    with open(pairs_path, "w", encoding="utf-8") as output_file:
        for pair in conversation_pairs:
            output_file.write(json.dumps(pair, ensure_ascii=False) + "\n")
    print(f"  Saved to {pairs_path}")

    profile = {
        "target_contact": {
            "display_name": contact_name,
            "username": username,
            "source_file": os.path.basename(source_path),
        },
        "total_text_messages": len(target_messages),
        "total_conversation_pairs": len(conversation_pairs),
        "source_chat_text_messages": dataset["total_chat_text_messages"],
        "messages_from_me": dataset["messages_from_me"],
        "message_length_stats": {
            "avg": round(avg_len, 1),
            "median": median_len,
            "max": max_len,
            "min": min_len,
            "short_<=5": short_messages,
            "medium_6-20": medium_messages,
            "long_>20": long_messages,
        },
        "line_breaks_used": dataset["line_break_count"],
        "emoji_usage": dataset["emoji_count"],
        "common_punctuation": dict(top_punctuation),
        "common_bigrams": top_bigrams,
        "common_characters": top_characters,
    }
    profile_path = os.path.join(output_dir, "contact_style_profile.json")
    print("\n[4/4] Writing contact_style_profile.json ...")
    with open(profile_path, "w", encoding="utf-8") as output_file:
        json.dump(profile, output_file, ensure_ascii=False, indent=2)
    print(f"  Saved to {profile_path}")

    message_count = len(target_messages)
    short_percentage = (
        short_messages / message_count * 100 if message_count else 0
    )
    long_percentage = long_messages / message_count * 100 if message_count else 0
    distillation_path = os.path.join(output_dir, "distillation_input.md")
    print("\n[extra] Writing distillation_input.md ...")
    with open(distillation_path, "w", encoding="utf-8") as output_file:
        output_file.write(f"# {contact_name} - 数字分身蒸馏材料\n\n")
        output_file.write("## 目标联系人\n\n")
        output_file.write(f"- 显示名称：{contact_name}\n")
        output_file.write(f"- wxid：{username or 'unknown'}\n\n")
        output_file.write("## 基础统计\n\n")
        output_file.write(f"- TA 的文本消息：{message_count}\n")
        output_file.write(f"- 我说 → TA 回复的对话对：{len(conversation_pairs)}\n")
        output_file.write(f"- 平均消息长度：{avg_len:.1f} 字符\n")
        output_file.write(f"- 中位消息长度：{median_len} 字符\n")
        output_file.write(f"- 短消息（<=5 字符）：{short_percentage:.1f}%\n")
        output_file.write(f"- 长消息（>20 字符）：{long_percentage:.1f}%\n")
        output_file.write(f"- 含 Emoji 的消息：{dataset['emoji_count']}\n\n")

        output_file.write("## 高频表达\n\n### 高频二元词组\n")
        for word in top_bigrams:
            output_file.write(f"- {word}（{word_frequency[word]} 次）\n")
        output_file.write("\n### 常用标点\n")
        for punctuation, count in top_punctuation:
            output_file.write(f"- `{punctuation}`（{count} 次）\n")

        output_file.write("\n## 对话样本（最近 500 对）\n\n")
        for index, pair in enumerate(conversation_pairs[-500:], start=1):
            output_file.write(f"### 对话 {index}\n")
            output_file.write("\n".join(pair["context"]))
            output_file.write(f"\n**TA 回复**：{pair['target_reply']}\n\n")

        output_file.write("## TA 的全部文本消息（按时间顺序）\n\n")
        output_file.write(
            "以下内容仅反映该联系人在这段微信私聊中的表达习惯，不代表其完整人格。\n\n"
        )
        output_file.write("<messages>\n")
        for timestamp, _, content in target_messages:
            date_string = (
                datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d")
                if timestamp
                else "unknown"
            )
            output_file.write(f"[{date_string}] {content}\n")
        output_file.write("</messages>\n")
    print(f"  Saved to {distillation_path}")


def main():
    parser = argparse.ArgumentParser(
        description="从本地聊天导出中清洗一个指定微信联系人的数字分身材料"
    )
    parser.add_argument(
        "--contact",
        required=True,
        help="目标联系人的备注名、昵称、会话名或 wxid（只支持私聊）",
    )
    parser.add_argument(
        "--input-dir",
        default=None,
        help="Directory containing exported chat JSON files (default: data/output/)",
    )
    parser.add_argument(
        "--output-dir",
        default=os.path.join(os.path.dirname(__file__), "..", "data", "cleaned"),
        help="Directory to save cleaned data (default: data/cleaned/)",
    )
    args = parser.parse_args()

    chat_dir = os.path.abspath(
        args.input_dir
        or os.path.join(os.path.dirname(__file__), "..", "data", "output")
    )
    output_dir = os.path.abspath(args.output_dir)

    print("=" * 60)
    print("蒸馏前女友 - Step 2: 清洗目标联系人")
    print("=" * 60)
    print(f"Input:   {chat_dir}")
    print(f"Contact: {args.contact}")
    print(f"Output:  {output_dir}")
    print()

    chat_files = discover_chat_files(chat_dir)
    if not chat_files:
        parser.error(f"{chat_dir} 中没有聊天 JSON，请先运行 export_chat.py。")

    try:
        chat, source_path = select_contact_chat(chat_files, args.contact)
    except ContactSelectionError as error:
        parser.error(str(error))

    dataset = build_contact_dataset(chat)
    os.makedirs(output_dir, exist_ok=True)

    print(f"Selected: {_contact_description(chat)}")
    print(f"Target text messages: {len(dataset['target_messages']):,}")
    print(f"Conversation pairs (me→target): {len(dataset['conversation_pairs']):,}")
    _write_outputs(output_dir, dataset, source_path)

    print("\n" + "=" * 60)
    print("目标联系人数据清洗完成！")
    print(f"Output directory: {output_dir}")
    print(f"  - contact_messages.txt        : TA 的全部文本消息")
    print(f"  - conversation_pairs.jsonl    : 我说 → TA 回复")
    print(f"  - contact_style_profile.json  : TA 的表达风格统计")
    print(f"  - distillation_input.md       : 数字分身蒸馏材料")
    print("=" * 60)


if __name__ == "__main__":
    main()
