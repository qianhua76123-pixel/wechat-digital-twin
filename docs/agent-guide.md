# Agent Guide — How AI Agents Should Use This Project

> This guide is written for AI agents (Claude, Codex, etc.) that receive this project and need to execute the full pipeline.

---

## What This Project Does

This project turns a user's WeChat chat history into a **Claude Code skill** — a portable personality profile that makes an AI respond in the user's voice.

The pipeline is:

```
WeChat Data (encrypted DB)
  → export_chat.py         (decrypt + export to JSON/HTML)
  → clean_chat_data.py     (extract text, build conversation pairs)
  → deep_analysis.py       (statistical personality analysis)
  → SKILL.md (manual/AI-generated from analysis results)
```

---

## Prerequisites Check

Before starting, verify:

1. **OS is Windows** — PyWxDump only works on Windows
2. **Python 3.9+** is installed
3. **PC WeChat is logged in** — required for Step 1
4. **Dependencies installed**: `pip install -r requirements.txt`

If any of these fail, stop and inform the user.

---

## Execution Guide

### Step 1: Export (`scripts/export_chat.py`)

**What it does**: Uses PyWxDump to read the local WeChat database, decrypt it, and export all chat data to JSON files.

**Command**:
```bash
python scripts/export_chat.py
```

**Expected output**:
- Console: WeChat account info, export progress
- Files in `data/output/`: JSON files (one per conversation), HTML files (viewable in browser)

**Failure modes**:
- "无法获取微信信息" → WeChat is not logged in, or multiple accounts (not supported)
- No JSON files in output → Export failed, check PyWxDump version compatibility

### Step 2: Clean (`scripts/clean_chat_data.py`)

**What it does**: Reads exported JSON files, extracts pure text messages, filters out images/voice/system messages, builds context→reply pairs.

**Command**:
```bash
python scripts/clean_chat_data.py
```

**Expected output**:
- Console: Processing progress, final statistics
- Files in `data/cleaned/`:
  - `my_messages.txt` — All user's messages with timestamps
  - `conversation_pairs.jsonl` — Structured pairs: "what was said" → "how user replied"
  - `chat_style_profile.json` — Punctuation frequency, emoji usage, message length stats, top active chats
  - `nuwa_input.md` — Comprehensive markdown summary ready for LLM analysis

**Failure modes**:
- "No JSON files found" → Step 1 didn't produce output, or `--input-dir` points to wrong directory
- Empty output files → Source data contained only non-text messages

### Step 3: Analyze (`scripts/deep_analysis.py`)

**What it does**: Performs statistical analysis on conversation pairs — reply length distribution, acknowledgment patterns, humor usage, sentiment, active hours, top expressions, etc.

**Command**:
```bash
python scripts/deep_analysis.py
```

**Expected output**:
- Console: Analysis summary with percentages
- File: `data/cleaned/deep_analysis.json` — Structured JSON with all analysis results

**Key metrics in the output**:
- `reply_stats.avg_length`, `reply_stats.median_length` — How long the user writes
- `style_patterns.*` — Percentage of acknowledgments, humor, skepticism, etc.
- `sentiment` — Positive vs negative word counts
- `top_30_replies` — Most frequent replies (emoji, short words, phrases)
- `active_hours` — When the user is most active

### Step 4: Generate SKILL.md

This is the creative step. There are two approaches:

#### Approach A: LLM-assisted generation (recommended)

1. Read `data/cleaned/nuwa_input.md` (contains all user messages + conversation examples + statistics)
2. Use a capable LLM (Claude Opus/Sonnet) with this prompt:

```
Based on the chat data below, create a comprehensive personality profile in the format of a Claude Code SKILL.md.

The profile should capture:
1. 3-5 core mental models (recurring patterns of thinking)
2. 5-8 decision heuristics (rules of thumb)
3. Expression DNA (sentence length, punctuation habits, emoji usage, code-switching)
4. Values and things they avoid doing
5. High-frequency expressions and unique language markers

Use the provided statistics to make the profile data-driven. Include actual numbers where possible.

<chat_data>
[contents of nuwa_input.md]
</chat_data>

Output the result as markdown, formatted like the template in skill/digital-twin.skill/SKILL.md
```

3. Save the generated content to `skill/digital-twin.skill/SKILL.md`

#### Approach B: Manual filling

Fill in the `SKILL.md` template manually using data from `deep_analysis.json` and `chat_style_profile.json`. Each section has `<!-- FILL IN -->` comments.

### Step 5: Install the skill

```bash
# Windows
xcopy /E /I "skill\digital-twin.skill" "%USERPROFILE%\.claude\skills\digital-twin.skill"
```

Then verify with `/skills` in Claude Code.

---

## Common Issues

| Issue | Solution |
|-------|----------|
| PyWxDump import error | `pip install pywxdump --upgrade` |
| No JSON files after export | Ensure PC WeChat is logged in (not multiple accounts) |
| Empty conversation pairs | Check that `data/output/` contains valid JSON with "messages" array |
| SKILL.md feels generic | Use more data from `deep_analysis.json` — include specific numbers, top expressions |
| Skill not appearing in Claude Code | Check that the skill is in `~/.claude/skills/` and contains a valid `SKILL.md` |

---

## What Each File Contains

| File | Purpose | Agent Action |
|------|---------|-------------|
| `scripts/export_chat.py` | Decrypt + export WeChat DB | Run it |
| `scripts/clean_chat_data.py` | Extract text, build pairs | Run it |
| `scripts/deep_analysis.py` | Statistical analysis | Run it |
| `data/cleaned/nuwa_input.md` | Full chat data summary | Read as LLM input |
| `data/cleaned/deep_analysis.json` | Analysis results | Read for data points |
| `data/cleaned/chat_style_profile.json` | Style statistics | Read for formatting details |
| `skill/digital-twin.skill/SKILL.md` | Personality profile template | Fill in or overwrite with generated content |
| `skill/digital-twin.skill/skill.json` | Metadata | Update stats from analysis |

---

## Notes for Agents

- **Do not modify** the scripts unless there's a bug. The pipeline is designed to work out of the box.
- **Always check** that `data/cleaned/` has content before proceeding to analysis.
- **When generating SKILL.md**, be data-driven. Use actual numbers from the analysis, not vague descriptions.
- **The skill is personal** — it should feel like the user is talking, not a generic chatbot profile.
- **Preserve user privacy** — do not share or upload chat data to external services.
