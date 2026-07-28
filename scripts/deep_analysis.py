"""
蒸馏前女友 - Step 3: analyze one selected WeChat contact.

Input: conversation_pairs.jsonl produced by clean_chat_data.py
Output: deep_analysis.json

The current schema uses ``target_reply``. Older ``my_reply`` records are still
accepted so existing local datasets fail gracefully during migration.
"""
import argparse
import json
import os
import re
from collections import Counter
from datetime import datetime


def load_conversation_pairs(input_path):
    pairs = []
    with open(input_path, "r", encoding="utf-8") as input_file:
        for line_number, line in enumerate(input_file, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                pair = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON on line {line_number}: {error}"
                ) from error
            if not isinstance(pair, dict):
                raise ValueError(
                    f"Conversation pair on line {line_number} must be an object"
                )
            reply = pair.get("target_reply")
            if reply is None:
                reply = pair.get("my_reply")
            if reply is None:
                raise ValueError(
                    f"Conversation pair on line {line_number} has no "
                    "target_reply (or legacy my_reply)"
                )
            pair["target_reply"] = str(reply)
            pairs.append(pair)
    return pairs


def main():
    parser = argparse.ArgumentParser(
        description="Analyze a selected WeChat contact's language patterns"
    )
    parser.add_argument(
        "--input",
        default=None,
        help="Path to conversation_pairs.jsonl (default: data/cleaned/conversation_pairs.jsonl)",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directory to save analysis results (default: same directory as input file)",
    )
    args = parser.parse_args()

    input_path = os.path.abspath(
        args.input
        or os.path.join(
            os.path.dirname(__file__),
            "..",
            "data",
            "cleaned",
            "conversation_pairs.jsonl",
        )
    )
    output_dir = (
        os.path.abspath(args.output_dir)
        if args.output_dir
        else os.path.dirname(input_path)
    )

    print("=" * 60)
    print("蒸馏前女友 - Step 3: 目标联系人深度分析")
    print("=" * 60)
    print(f"Input:  {input_path}")
    print(f"Output: {output_dir}")
    print()

    try:
        pairs = load_conversation_pairs(input_path)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print(f"Total conversation pairs: {len(pairs)}")
    if not pairs:
        print("No conversation pairs found. Run Step 2 with --contact first.")
        return

    replies = [pair["target_reply"] for pair in pairs]
    reply_lengths = [len(reply) for reply in replies]
    average_reply_length = sum(reply_lengths) / len(reply_lengths)
    sorted_reply_lengths = sorted(reply_lengths)
    median_reply_length = sorted_reply_lengths[len(sorted_reply_lengths) // 2]

    question_count = sum(
        1 for reply in replies if "?" in reply or "？" in reply
    )
    acknowledgment_words = [
        "好的",
        "ok",
        "OK",
        "收到",
        "嗯",
        "嗯嗯",
        "是啊",
        "是的",
        "对",
        "对的",
        "没错",
        "可以",
        "行",
        "好",
    ]
    acknowledgment_count = sum(
        1
        for reply in replies
        if any(reply.startswith(word) for word in acknowledgment_words)
    )
    doubt_words = [
        "不一定",
        "未必",
        "其实",
        "我觉得",
        "感觉",
        "可能",
        "好像",
        "应该",
        "大概",
        "一般",
        "还行",
        "还好",
        "一般般",
        "还好吧",
    ]
    doubt_count = sum(
        1 for reply in replies if any(word in reply for word in doubt_words)
    )
    humor_patterns = ["哈哈", "嘿嘿", "呵呵", "捂脸", "笑死", "hhh", "233"]
    humor_count = sum(
        1 for reply in replies if any(word in reply for word in humor_patterns)
    )
    support_patterns = [
        "没事",
        "别",
        "加油",
        "辛苦了",
        "好好",
        "注意",
        "照顾好",
        "别太",
        "早点",
        "休息",
    ]
    support_count = sum(
        1 for reply in replies if any(word in reply for word in support_patterns)
    )
    action_patterns = [
        "去",
        "买",
        "做",
        "弄",
        "搞",
        "发",
        "叫",
        "让",
        "带",
        "给",
        "找",
        "约",
        "吃",
        "喝",
    ]
    action_count = sum(
        1 for reply in replies if reply.startswith(tuple(action_patterns))
    )
    emoji_replies = [
        reply
        for reply in replies
        if re.search(r"[\U0001F600-\U0001F9FF]", reply)
    ]

    tech_keywords = [
        "AI",
        "agent",
        "模型",
        "Claude",
        "GPT",
        "OpenAI",
        "Cursor",
        "RPA",
        "IDE",
        "code",
        "代码",
        "训练",
        "prompt",
        "微调",
        "部署",
        "API",
        "LLM",
        "大模型",
        "效率",
        "工具",
    ]
    tech_replies = [
        reply
        for reply in replies
        if any(keyword in reply for keyword in tech_keywords)
    ]

    active_hours = Counter()
    for pair in pairs:
        try:
            active_hours[datetime.fromtimestamp(pair["timestamp"]).hour] += 1
        except (KeyError, TypeError, ValueError, OSError):
            pass

    multiline_replies = [reply for reply in replies if "\n" in reply]
    data_replies = [reply for reply in replies if re.search(r"\d{2,}", reply)]
    short_replies = [reply for reply in replies if len(reply) <= 3]
    long_replies = [reply for reply in replies if len(reply) > 50]

    positive_words = [
        "好",
        "棒",
        "赞",
        "喜欢",
        "开心",
        "爽",
        "厉害",
        "可以",
        "不错",
        "挺好",
        "好吃",
    ]
    negative_words = [
        "烦",
        "累",
        "困",
        "难受",
        "糟糕",
        "差",
        "不行",
        "不要",
        "不想",
        "懒得",
    ]
    positive_count = sum(
        1 for reply in replies if any(word in reply for word in positive_words)
    )
    negative_count = sum(
        1 for reply in replies if any(word in reply for word in negative_words)
    )

    frequent_replies = Counter(
        reply.strip() for reply in replies if len(reply.strip()) <= 20
    )
    context_started_by_target = 0
    context_started_by_me = 0
    for pair in pairs:
        context = pair.get("context", [])
        if not context:
            continue
        first_context = str(context[0])
        if "[TA说]" in first_context or "[对方]" in first_context:
            context_started_by_target += 1
        elif "[我说]" in first_context:
            context_started_by_me += 1

    tech_topics = Counter()
    for reply in tech_replies:
        for keyword in tech_keywords:
            if keyword in reply:
                tech_topics[keyword] += 1

    pair_count = len(pairs)
    target_name = str(
        pairs[0].get("contact") or pairs[0].get("chat") or "未命名联系人"
    )
    target_username = str(pairs[0].get("contact_username") or "")
    results = {
        "target_contact": {
            "display_name": target_name,
            "username": target_username,
        },
        "reply_stats": {
            "avg_length": round(average_reply_length, 1),
            "median_length": median_reply_length,
            "max_length": max(reply_lengths),
            "total_pairs": pair_count,
        },
        "style_patterns": {
            "question_pct": round(question_count / pair_count * 100, 1),
            "acknowledgment": acknowledgment_count,
            "acknowledgment_pct": round(
                acknowledgment_count / pair_count * 100, 1
            ),
            "skepticism_hedge": doubt_count,
            "skepticism_pct": round(doubt_count / pair_count * 100, 1),
            "humor": humor_count,
            "humor_pct": round(humor_count / pair_count * 100, 1),
            "support_empathy": support_count,
            "support_pct": round(support_count / pair_count * 100, 1),
            "action_oriented": action_count,
            "action_pct": round(action_count / pair_count * 100, 1),
            "emoji_usage": len(emoji_replies),
            "emoji_pct": round(len(emoji_replies) / pair_count * 100, 1),
            "multiline_pct": round(
                len(multiline_replies) / pair_count * 100, 1
            ),
            "data_mentions": len(data_replies),
        },
        "reply_length_distribution": {
            "very_short_1_3": len(short_replies),
            "medium_4_20": sum(1 for length in reply_lengths if 4 <= length <= 20),
            "long_21_50": sum(1 for length in reply_lengths if 21 <= length <= 50),
            "very_long_50plus": len(long_replies),
        },
        "sentiment": {
            "positive": positive_count,
            "negative": negative_count,
        },
        "conversation_context": {
            "started_by_target_in_window": context_started_by_target,
            "started_by_me_in_window": context_started_by_me,
        },
        "tech_discussions": len(tech_replies),
        "tech_topics": dict(tech_topics.most_common(20)),
        "active_hours": dict(sorted(active_hours.items())),
        "top_30_replies": frequent_replies.most_common(30),
    }

    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "deep_analysis.json")
    with open(output_path, "w", encoding="utf-8") as output_file:
        json.dump(results, output_file, ensure_ascii=False, indent=2)

    print("\n--- Analysis Summary ---")
    print(f"Target contact: {target_name}")
    print(
        f"Avg reply length: {average_reply_length:.1f} chars, "
        f"Median: {median_reply_length}"
    )
    print(f"Questions: {question_count / pair_count * 100:.1f}%")
    print(
        f"Acknowledgments: {acknowledgment_count} "
        f"({acknowledgment_count / pair_count * 100:.1f}%)"
    )
    print(f"Humor: {humor_count} ({humor_count / pair_count * 100:.1f}%)")
    print(
        f"Support/Empathy: {support_count} "
        f"({support_count / pair_count * 100:.1f}%)"
    )
    print(f"Emoji usage: {len(emoji_replies)}")
    print("\nTop 20 most frequent replies:")
    for reply, count in frequent_replies.most_common(20):
        print(f"  [{count}x] {reply}")

    print("\n" + "=" * 60)
    print(f"Analysis saved to: {output_path}")
    print(
        "Next step: Use deep_analysis.json + contact_style_profile.json + "
        "distillation_input.md to generate the contact's SKILL.md"
    )
    print("=" * 60)


if __name__ == "__main__":
    main()
