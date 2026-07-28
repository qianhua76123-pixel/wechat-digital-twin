# distill-ex-girlfriend.skill

A digital-twin skill distilled from one selected WeChat contact's private-chat
messages. It must always be presented as an AI simulation, never as the real
person.

## Installation

Copy the `distill-ex-girlfriend.skill` directory to your Claude Code skills folder:

```bash
# Windows
xcopy /E /I "distill-ex-girlfriend.skill" "%USERPROFILE%\.claude\skills\distill-ex-girlfriend.skill"

# macOS / Linux
cp -r distill-ex-girlfriend.skill ~/.claude/skills/distill-ex-girlfriend.skill
```

## Usage

In Claude Code:

```
/skills
```

Confirm that "distill-ex-girlfriend" appears in the list. Use it only as a
clearly disclosed simulation of the selected contact's historical writing style.

## Data Source

Before generating your skill, you need to run the full pipeline:

1. **Export**: `python scripts/export_chat.py` — Export WeChat chat history
2. **Clean**: `python scripts/clean_chat_data.py --contact "联系人备注名"` — Select one private contact and clean their messages
3. **Analyze**: `python scripts/deep_analysis.py` — Deep personality analysis
4. **Generate**: Fill in `SKILL.md` using `deep_analysis.json`, `contact_style_profile.json`, and `distillation_input.md`

## Updating

When you have new chat data:

```bash
# Re-export + re-clean + re-analyze
python scripts/export_chat.py
python scripts/clean_chat_data.py --contact "联系人备注名"
python scripts/deep_analysis.py
# Then update SKILL.md with the new analysis results
```
