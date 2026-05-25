# digital-twin.skill

A personal AI digital twin skill — distilled from your own chat history.

## Installation

Copy the `digital-twin.skill` directory to your Claude Code skills folder:

```bash
# Windows
xcopy /E /I "digital-twin.skill" "%USERPROFILE%\.claude\skills\digital-twin.skill"

# macOS / Linux
cp -r digital-twin.skill ~/.claude/skills/digital-twin.skill
```

## Usage

In Claude Code:

```
/skills
```

Confirm that "digital-twin" appears in the list. You can now switch to your digital twin persona at any time in conversation.

## Data Source

Before generating your skill, you need to run the full pipeline:

1. **Export**: `python scripts/export_chat.py` — Export WeChat chat history
2. **Clean**: `python scripts/clean_chat_data.py` — Clean into training format
3. **Analyze**: `python scripts/deep_analysis.py` — Deep personality analysis
4. **Generate**: Fill in `SKILL.md` using the analysis results from `deep_analysis.json` and `chat_style_profile.json`

## Updating

When you have new chat data:

```bash
# Re-export + re-clean + re-analyze
python scripts/export_chat.py
python scripts/clean_chat_data.py
python scripts/deep_analysis.py
# Then update SKILL.md with the new analysis results
```
