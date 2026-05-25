# wechat-digital-twin

> Turn your WeChat chat history into a personal AI digital twin — an AI that talks like you.

---

## Overview

Extract your personality, language style, and thinking patterns from real WeChat conversations. This project provides a complete pipeline:

```
WeChat Chat History → Export → Clean → Analyze → Digital Twin Skill
```

The output is a **Claude Code skill** — a portable personality package that makes AI respond in your voice, with your communication patterns, values, and decision-making heuristics.

---

## Quick Start

### Requirements

- **Python 3.9+**
- **PC WeChat logged in** (Windows only, for data export)
- **Windows system** (PyWxDump dependency)

### Step 1: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 2: Export chat history

Make sure PC WeChat is logged in, then:

```bash
python scripts/export_chat.py
```

This uses [PyWxDump](https://github.com/xaoyaoo/PyWxDump) to read and decrypt your WeChat database. Exported files are saved to `data/output/`.

### Step 3: Clean and structure data

```bash
python scripts/clean_chat_data.py
```

This produces 4 files in `data/cleaned/`:
- `my_messages.txt` — All your messages (chronological)
- `conversation_pairs.jsonl` — Context → reply pairs (training format)
- `chat_style_profile.json` — Punctuation, emoji, length statistics
- `nuwa_input.md` — Raw material for AI-assisted skill generation

### Step 4: Deep analysis

```bash
python scripts/deep_analysis.py
```

This analyzes your conversation patterns and outputs `deep_analysis.json` — containing reply length stats, style patterns, sentiment, active hours, top expressions, and more.

### Step 5: Generate your skill

Use the analysis results (`deep_analysis.json` + `chat_style_profile.json`) to fill in the skill template:

```
skill/digital-twin.skill/SKILL.md
```

Each section has `<!-- FILL IN -->` comments telling you exactly what data to put where. You can also feed `nuwa_input.md` to a capable LLM and ask it to generate the skill for you.

### Step 6: Install the skill

```bash
# Windows
xcopy /E /I "skill\digital-twin.skill" "%USERPROFILE%\.claude\skills\digital-twin.skill"

# macOS / Linux
cp -r skill/digital-twin.skill ~/.claude/skills/digital-twin.skill
```

Then in Claude Code, run `/skills` and your digital twin will appear.

---

## Project Structure

```
wechat-digital-twin/
├── scripts/
│   ├── export_chat.py          # Step 1: Export WeChat data via PyWxDump
│   ├── clean_chat_data.py      # Step 2: Clean into training format
│   └── deep_analysis.py        # Step 3: Personality analysis
├── skill/
│   └── digital-twin.skill/     # Digital twin skill template
│       ├── SKILL.md            # Personality profile (fill this in)
│       ├── skill.json          # Skill metadata
│       └── README.md           # Skill installation guide
├── data/
│   ├── output/                 # Step 1 output (HTML/CSV)
│   └── cleaned/                # Step 2 & 3 output (JSON/JSONL/MD)
├── docs/
│   └── agent-guide.md          # Guide for AI agents using this project
├── requirements.txt
├── pyproject.toml
├── LICENSE
└── README.md
```

---

## Custom CLI Paths

Each script supports custom input/output directories:

```bash
python scripts/export_chat.py --output-dir /custom/output
python scripts/clean_chat_data.py --input-dir /custom/input --output-dir /custom/output
python scripts/deep_analysis.py --input /custom/pairs.jsonl --output-dir /custom/output
```

---

## Tech Stack

| Component | Tool |
|-----------|------|
| Data export | PyWxDump (SQLite + RC4 decryption, Protobuf parsing) |
| Data cleaning | Python stdlib (json, glob, re, collections) |
| Analysis | Python stdlib (statistics, Counter, datetime) |
| Output format | Claude Code skill (SKILL.md + skill.json) |

---

## Disclaimer

- This tool is for **personal data backup and research** purposes only
- Please comply with relevant laws and regulations and respect others' privacy
- Do not use others' chat data for illegal purposes
- All consequences of using this tool are borne by the user

---

## License

MIT
