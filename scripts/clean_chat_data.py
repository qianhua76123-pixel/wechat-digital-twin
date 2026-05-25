"""
wechat-digital-twin - Step 2: Data cleaning
Clean exported WeChat chat data into training-ready format.

Outputs:
  1. my_messages.txt       — All your messages (chronological)
  2. conversation_pairs.jsonl — Context → reply pairs
  3. chat_style_profile.json  — Style statistics
  4. nuwa_input.md            — Raw material for skill distillation

Usage:
  python scripts/clean_chat_data.py
  python scripts/clean_chat_data.py --input-dir /path/to/exported_chats --output-dir /path/to/cleaned
"""
import argparse
import glob
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime


def main():
    parser = argparse.ArgumentParser(description="Clean exported WeChat chat data")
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

    # Determine input directory
    if args.input_dir:
        chat_dir = args.input_dir
    else:
        chat_dir = os.path.join(os.path.dirname(__file__), "..", "data", "output")
    chat_dir = os.path.abspath(chat_dir)

    output_dir = os.path.abspath(args.output_dir)
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 60)
    print("wechat-digital-twin - Step 2: Data Cleaning")
    print("=" * 60)
    print(f"Input:  {chat_dir}")
    print(f"Output: {output_dir}")
    print()

    # ============================================================
    # 1. Collect all text messages
    # ============================================================
    print("[1/4] Collecting all text messages...")

    my_messages = []  # (timestamp, chat_name, content)
    conversation_pairs = []  # {chat, is_group, context, my_reply, timestamp}
    chat_stats = defaultdict(lambda: {"total": 0, "my_texts": 0, "other_texts": 0})

    punctuation_stats = Counter()
    line_break_count = 0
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
    emoji_count = 0

    chat_files = glob.glob(os.path.join(chat_dir, "*.json"))
    chat_files = [f for f in chat_files if "_export_index" not in f]
    total_files = len(chat_files)

    if total_files == 0:
        print(f"  No JSON files found in {chat_dir}")
        print("  Run Step 1 (export_chat.py) first.")
        return

    for idx, fp in enumerate(chat_files):
        if (idx + 1) % 100 == 0:
            print(f"  Processing: {idx + 1}/{total_files}")
        try:
            with open(fp, "r", encoding="utf-8") as f:
                chat = json.load(f)
        except Exception:
            continue

        msgs = chat.get("messages", [])
        chat_name = chat.get("contact_remark", "") or chat.get("contact_nick_name", "") or chat.get("chat", "")
        is_group = chat.get("is_group", False) or chat_name.endswith("@chatroom")

        # Filter text messages
        text_msgs = []
        for m in msgs:
            t = m.get("type", "")
            content = m.get("content", "").strip()
            if t in ("image", "video", "voice", "sticker", "system", "call", "location", "contact_card", "transfer"):
                continue
            if not content or content.startswith("<"):
                continue
            if t.startswith("type_"):
                continue
            text_msgs.append(m)

        chat_stats[chat_name]["total"] = len(text_msgs)

        # Extract conversation pairs
        for i, m in enumerate(text_msgs):
            sender = m.get("sender", "").strip()
            content = m.get("content", "").strip()
            timestamp = m.get("timestamp", 0)

            if not content:
                continue

            chat_stats[chat_name]["other_texts" if sender != "me" else "my_texts"] += 1

            if sender == "me":
                my_messages.append((timestamp, chat_name, content))

                # Style analysis
                punctuation_stats.update(
                    [c for c in content if c in "！？。~…，、；：""''（）【】《》"]
                )
                line_break_count += content.count("\n")
                if emoji_pattern.search(content):
                    emoji_count += 1

                # Find conversation pair: look backwards for non-me message
                context_msgs = []
                for j in range(i - 1, max(i - 6, -1), -1):
                    if j < 0:
                        break
                    prev = text_msgs[j]
                    prev_sender = prev.get("sender", "").strip()
                    prev_content = prev.get("content", "").strip()
                    if not prev_content:
                        continue
                    if prev_sender == "me":
                        context_msgs.insert(0, (prev_sender, prev_content))
                        continue
                    else:
                        context_msgs.insert(0, (prev_sender, prev_content))
                        break

                if context_msgs:
                    context_parts = []
                    for s, c in context_msgs:
                        if s == "me":
                            context_parts.append(f"[我说] {c}")
                        else:
                            context_parts.append(f"[对方] {c}")

                    conversation_pairs.append({
                        "chat": chat_name,
                        "is_group": is_group,
                        "context": context_parts,
                        "my_reply": content,
                        "timestamp": timestamp,
                    })

    # Sort by timestamp
    my_messages.sort(key=lambda x: x[0])

    print(f"  Done: {total_files} session files processed")
    print(f"  My text messages: {len(my_messages):,}")
    print(f"  Conversation pairs (other→me): {len(conversation_pairs):,}")

    # ============================================================
    # 2. Output: my_messages.txt
    # ============================================================
    print("\n[2/4] Writing my_messages.txt ...")
    with open(os.path.join(output_dir, "my_messages.txt"), "w", encoding="utf-8") as f:
        f.write(f"# My WeChat Messages\n")
        f.write(f"# Total: {len(my_messages)} text messages\n")
        f.write(f"{'=' * 60}\n\n")
        for ts, chat_name, content in my_messages:
            date_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else "unknown"
            f.write(f"[{date_str}] [{chat_name}]\n")
            f.write(f"{content}\n")
            f.write(f"{'-' * 40}\n")

    print(f"  Saved to {output_dir}/my_messages.txt")

    # ============================================================
    # 3. Output: conversation_pairs.jsonl
    # ============================================================
    print("\n[3/4] Writing conversation_pairs.jsonl ...")
    with open(os.path.join(output_dir, "conversation_pairs.jsonl"), "w", encoding="utf-8") as f:
        for pair in conversation_pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")

    print(f"  Saved to {output_dir}/conversation_pairs.jsonl")

    # ============================================================
    # 4. Output: chat_style_profile.json
    # ============================================================
    print("\n[4/4] Writing chat_style_profile.json ...")

    my_message_lengths = [len(content) for _, _, content in my_messages]
    if my_message_lengths:
        my_message_lengths.sort()
        avg_len = sum(my_message_lengths) / len(my_message_lengths)
        median_len = my_message_lengths[len(my_message_lengths) // 2]
        max_len = my_message_lengths[-1]
        min_len = my_message_lengths[0]
        short_msgs = sum(1 for l in my_message_lengths if l <= 5)
        medium_msgs = sum(1 for l in my_message_lengths if 5 < l <= 20)
        long_msgs = sum(1 for l in my_message_lengths if l > 20)
    else:
        avg_len = median_len = max_len = min_len = 0
        short_msgs = medium_msgs = long_msgs = 0

    # Common words (n-gram approach for Chinese)
    word_freq = Counter()
    for _, _, content in my_messages:
        content = re.sub(r"[^\w一-鿿]", "", content)
        for n in [1, 2]:
            for i in range(len(content) - n + 1):
                word_freq[content[i : i + n]] += 1

    top_words_2 = [w for w, c in word_freq.most_common(50) if len(w) >= 2][:30]
    top_chars = [w for w, c in word_freq.most_common(30) if len(w) == 1]
    top_punct = punctuation_stats.most_common(10)

    top_chats_by_me = sorted(
        [(name, s["my_texts"]) for name, s in chat_stats.items() if s["my_texts"] > 0],
        key=lambda x: -x[1],
    )[:20]

    profile = {
        "total_text_messages": len(my_messages),
        "total_conversation_pairs": len(conversation_pairs),
        "message_length_stats": {
            "avg": round(avg_len, 1),
            "median": median_len,
            "max": max_len,
            "min": min_len,
            "short_<=5": short_msgs,
            "medium_6-20": medium_msgs,
            "long_>20": long_msgs,
        },
        "line_breaks_used": line_break_count,
        "emoji_usage": emoji_count,
        "common_punctuation": dict(top_punct),
        "common_bigrams": top_words_2,
        "common_characters": top_chars,
        "top_20_active_chats": top_chats_by_me,
        "total_chats": len(chat_stats),
        "chats_with_my_messages": len([n for n, s in chat_stats.items() if s["my_texts"] > 0]),
    }

    with open(os.path.join(output_dir, "chat_style_profile.json"), "w", encoding="utf-8") as f:
        json.dump(profile, f, ensure_ascii=False, indent=2)

    print(f"  Saved to {output_dir}/chat_style_profile.json")

    # ============================================================
    # 5. Output: nuwa_input.md — Skill distillation raw material
    # ============================================================
    print("\n[extra] Writing nuwa_input.md (skill distillation material)...")

    with open(os.path.join(output_dir, "nuwa_input.md"), "w", encoding="utf-8") as f:
        f.write("# My WeChat Chat Data - Skill Distillation Material\n\n")
        f.write(f"## Basic Statistics\n\n")
        f.write(f"- Total text messages: {len(my_messages)}\n")
        f.write(f"- Conversation pairs (other→me): {len(conversation_pairs)}\n")
        f.write(f"- Average message length: {avg_len:.1f} chars\n")
        f.write(f"- Median length: {median_len} chars\n")
        f.write(f"- Short messages (<=5 chars): {short_msgs / len(my_messages) * 100:.1f}%\n")
        f.write(f"- Long messages (>20 chars): {long_msgs / len(my_messages) * 100:.1f}%\n")
        f.write(f"- Emoji usage: {emoji_count} messages\n")
        f.write(f"\n")

        f.write(f"## Common Expressions\n\n")
        f.write("### High-frequency bigrams\n")
        for word, count in top_words_2:
            f.write(f"- {word} ({count} times)\n")
        f.write(f"\n")

        f.write("### Common punctuation\n")
        for punct, count in top_punct:
            f.write(f"- `{punct}` ({count} times)\n")
        f.write(f"\n")

        f.write("## Most active chats\n\n")
        for name, count in top_chats_by_me:
            f.write(f"- {name}: {count} messages\n")
        f.write(f"\n")

        f.write("## Conversation examples (recent 500 pairs)\n\n")
        recent_pairs = conversation_pairs[-500:]
        for i, pair in enumerate(recent_pairs):
            context_str = "\n".join(pair["context"])
            f.write(f"### Conversation {i + 1} (in '{pair['chat']}')\n")
            f.write(f"{context_str}\n")
            f.write(f"**My reply**: {pair['my_reply']}\n\n")

        f.write("## All my messages (chronological)\n\n")
        f.write("Below are all {} messages I sent.\n".format(len(my_messages)))
        f.write("These messages reflect my language style, thinking patterns, and values.\n\n")
        f.write("<messages>\n")
        for ts, chat_name, content in my_messages:
            date_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else "unknown"
            f.write(f"[{date_str}] [{chat_name}] {content}\n")
        f.write("</messages>\n")

    print(f"  Saved to {output_dir}/nuwa_input.md")

    # ============================================================
    # Done
    # ============================================================
    print("\n" + "=" * 60)
    print("Data cleaning complete!")
    print(f"Output directory: {output_dir}")
    print(f"  - my_messages.txt          : All messages ({len(my_messages):,})")
    print(f"  - conversation_pairs.jsonl : Conversation pairs ({len(conversation_pairs):,})")
    print(f"  - chat_style_profile.json  : Style statistics")
    print(f"  - nuwa_input.md            : Skill distillation material")
    print("=" * 60)


if __name__ == "__main__":
    main()
