"""
wechat-digital-twin - Step 3: Deep personality analysis
Analyzes cleaned chat data to extract personality patterns, style, and behaviors.
Output: deep_analysis.json (used for generating SKILL.md)

Usage:
  python scripts/deep_analysis.py
  python scripts/deep_analysis.py --input data/cleaned/conversation_pairs.jsonl --output-dir data/cleaned
"""
import argparse
import json
import os
import random
import re
from collections import Counter
from datetime import datetime


def main():
    parser = argparse.ArgumentParser(description="Deep personality analysis from cleaned chat data")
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

    # Determine input file
    if args.input:
        input_path = args.input
    else:
        input_path = os.path.join(os.path.dirname(__file__), "..", "data", "cleaned", "conversation_pairs.jsonl")
    input_path = os.path.abspath(input_path)

    if args.output_dir:
        output_dir = os.path.abspath(args.output_dir)
    else:
        output_dir = os.path.dirname(input_path)

    print("=" * 60)
    print("wechat-digital-twin - Step 3: Deep Analysis")
    print("=" * 60)
    print(f"Input:  {input_path}")
    print(f"Output: {output_dir}")
    print()

    # Load conversation pairs
    pairs = []
    with open(input_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                pairs.append(json.loads(line))

    print(f"Total conversation pairs: {len(pairs)}")
    if len(pairs) == 0:
        print("No conversation pairs found. Run Step 2 (clean_chat_data.py) first.")
        return

    # 1. Reply length stats
    reply_lengths = [len(p["my_reply"]) for p in pairs]
    avg_reply = sum(reply_lengths) / len(reply_lengths)
    reply_sorted = sorted(reply_lengths)
    median_reply = reply_sorted[len(reply_sorted) // 2]

    # 2. Question ratio
    question_pct = sum(1 for p in pairs if "?" in p["my_reply"] or "？" in p["my_reply"]) / len(pairs) * 100

    # 3. Acknowledgment patterns
    ack_words = ["好的", "ok", "OK", "收到", "嗯", "嗯嗯", "是啊", "是的", "对", "对的", "没错", "可以", "行", "好"]
    ack_count = sum(1 for p in pairs if any(p["my_reply"].startswith(w) for w in ack_words))

    # 4. Skepticism/hedging
    doubt_words = [
        "不一定", "未必", "其实", "我觉得", "感觉", "可能", "好像", "应该", "大概", "一般", "还行", "还好", "一般般", "还好吧",
    ]
    doubt_count = sum(1 for p in pairs if any(w in p["my_reply"] for w in doubt_words))

    # 5. Humor
    humor_patterns = ["哈哈", "嘿嘿", "呵呵", "捂脸", "笑死", "hhh", "233"]
    humor_count = sum(1 for p in pairs if any(w in p["my_reply"] for w in humor_patterns))

    # 6. Empathy/support
    support_patterns_list = ["没事", "别", "加油", "辛苦了", "好好", "注意", "照顾好", "别太", "早点", "休息"]
    support_count = sum(1 for p in pairs if any(w in p["my_reply"] for w in support_patterns_list))

    # 7. Action-oriented (starts with action verb)
    action_patterns = ["去", "买", "做", "弄", "搞", "发", "叫", "让", "带", "给", "找", "约", "吃", "喝"]
    action_count = sum(1 for p in pairs if p["my_reply"].startswith(tuple(action_patterns)))

    # 8. Emoji usage
    emoji_replies = [p for p in pairs if re.search(r"[\U0001F600-\U0001F9FF]", p["my_reply"])]

    # 9. Tech/AI discussions
    tech_keywords = [
        "AI", "agent", "模型", "Claude", "GPT", "OpenAI", "Cursor", "RPA", "IDE",
        "code", "代码", "训练", "prompt", "微调", "部署", "API", "LLM", "大模型", "效率", "工具",
    ]
    tech_pairs = [p for p in pairs if any(kw in p["my_reply"] for kw in tech_keywords)]

    # 10. Active hours
    hours = Counter()
    for p in pairs:
        try:
            dt = datetime.fromtimestamp(p["timestamp"])
            hours[dt.hour] += 1
        except Exception:
            pass

    # 11. Multiline, data, short, long
    multiline = [p for p in pairs if "\n" in p["my_reply"]]
    data_replies = [p for p in pairs if re.search(r"\d{2,}", p["my_reply"])]
    short_replies = [p for p in pairs if len(p["my_reply"]) <= 3]
    long_replies = [p for p in pairs if len(p["my_reply"]) > 50]

    # 12. Chat context analysis (customize these keywords for your own contacts)
    chat_topics = Counter()
    for p in pairs:
        chat = p["chat"]
        if "@" in p.get("chat", "") and "chatroom" in p.get("chat", ""):
            chat_topics["group_chat"] += 1
        else:
            chat_topics["social_other"] += 1

    # 13. Sentiment
    positive_words = ["好", "棒", "赞", "喜欢", "开心", "爽", "厉害", "可以", "不错", "挺好", "好吃"]
    negative_words = ["烦", "累", "困", "难受", "糟糕", "差", "不行", "不要", "不想", "懒得"]
    positive_count = sum(1 for p in pairs if any(w in p["my_reply"] for w in positive_words))
    negative_count = sum(1 for p in pairs if any(w in p["my_reply"] for w in negative_words))

    # 14. Most frequent replies
    freq_replies = Counter()
    for p in pairs:
        r = p["my_reply"].strip()
        if len(r) <= 20:
            freq_replies[r] += 1

    # 15. Who initiates
    initiated_by_other = 0
    initiated_by_me = 0
    for p in pairs:
        ctx = p.get("context", [])
        if ctx and "对方" in ctx[0]:  # "对方"
            initiated_by_other += 1
        elif ctx and "我说" in ctx[0]:  # "我说"
            initiated_by_me += 1

    # 16. Extract representative examples
    def get_examples(pairs_list, n=5):
        return random.sample(pairs_list, min(n, len(pairs_list)))

    examples = {}  # empty by default; users can add their own categories

    # 17. Analyze tech discussion depth
    tech_topics = Counter()
    for p in tech_pairs:
        for kw in tech_keywords:
            if kw in p["my_reply"]:
                tech_topics[kw] += 1

    # SAVE RESULTS
    results = {
        "reply_stats": {
            "avg_length": round(avg_reply, 1),
            "median_length": median_reply,
            "max_length": max(reply_lengths),
            "total_pairs": len(pairs),
        },
        "style_patterns": {
            "question_pct": round(question_pct, 1),
            "acknowledgment": ack_count,
            "acknowledgment_pct": round(ack_count / len(pairs) * 100, 1),
            "skepticism_hedge": doubt_count,
            "skepticism_pct": round(doubt_count / len(pairs) * 100, 1),
            "humor": humor_count,
            "humor_pct": round(humor_count / len(pairs) * 100, 1),
            "support_empathy": support_count,
            "support_pct": round(support_count / len(pairs) * 100, 1),
            "action_oriented": action_count,
            "action_pct": round(action_count / len(pairs) * 100, 1),
            "emoji_usage": len(emoji_replies),
            "emoji_pct": round(len(emoji_replies) / len(pairs) * 100, 1),
            "multiline_pct": round(len(multiline) / len(pairs) * 100, 1),
            "data_mentions": len(data_replies),
        },
        "reply_length_distribution": {
            "very_short_1_3": len(short_replies),
            "medium_4_20": sum(1 for p in pairs if 4 <= len(p["my_reply"]) <= 20),
            "long_21_50": sum(1 for p in pairs if 21 < len(p["my_reply"]) <= 50),
            "very_long_50plus": len(long_replies),
        },
        "sentiment": {
            "positive": positive_count,
            "negative": negative_count,
        },
        "conversation_role": {
            "replied_to_other": initiated_by_other,
            "continued_own_thread": initiated_by_me,
        },
        "chat_contexts": dict(chat_topics),
        "tech_discussions": len(tech_pairs),
        "tech_topics": dict(tech_topics.most_common(20)),
        "active_hours": dict(sorted(hours.items())),
        "top_30_replies": freq_replies.most_common(30),
    }

    output_path = os.path.join(output_dir, "deep_analysis.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    # Print summary
    print(f"\n--- Analysis Summary ---")
    print(f"Avg reply length: {avg_reply:.1f} chars, Median: {median_reply}")
    print(f"Questions: {question_pct:.1f}%")
    print(f"Acknowledgments: {ack_count} ({ack_count / len(pairs) * 100:.1f}%)")
    print(f"Skepticism/Hedging: {doubt_count} ({doubt_count / len(pairs) * 100:.1f}%)")
    print(f"Humor: {humor_count} ({humor_count / len(pairs) * 100:.1f}%)")
    print(f"Support/Empathy: {support_count} ({support_count / len(pairs) * 100:.1f}%)")
    print(f"Action-oriented: {action_count} ({action_count / len(pairs) * 100:.1f}%)")
    print(f"Emoji usage: {len(emoji_replies)} ({len(emoji_replies) / len(pairs) * 100:.1f}%)")
    print(f"Tech discussions: {len(tech_pairs)}")
    print(f"Sentiment - Positive: {positive_count}, Negative: {negative_count}")
    print(f"Conversation role - Replied to other: {initiated_by_other}, Continued own: {initiated_by_me}")
    print(f"\nTop 20 most frequent replies:")
    for r, c in freq_replies.most_common(20):
        print(f"  [{c}x] {r}")

    print(f"\n" + "=" * 60)
    print(f"Analysis saved to: {output_path}")
    print(f"Next step: Use deep_analysis.json + chat_style_profile.json to generate your SKILL.md")
    print("=" * 60)


if __name__ == "__main__":
    main()
