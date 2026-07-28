# Agent Guide — 蒸馏前女友

> For Claude, Codex, and other agents executing the local pipeline.

## Pipeline

```text
WeChat local encrypted databases
  → wx-cli                 (local query/decryption on macOS or Windows)
  → export_chat.py         (normalize to stable project JSON)
  → clean_chat_data.py     (select one private contact and build reply pairs)
  → deep_analysis.py       (analyze that contact's reply patterns)
  → SKILL.md               (manual or LLM-assisted generation)
```

## Prerequisite checks

Verify before exporting:

1. The OS is macOS or Windows.
2. Python 3.9+ is installed.
3. Desktop WeChat 4.x is logged in and running.
4. `wx --version` succeeds.
5. `wx sessions --json` returns sessions.

On macOS, do not automatically re-sign WeChat, reset TCC permissions, terminate
the app, or request an administrator password. Those steps change external app
state and must remain user-controlled. Refer the user to `docs/macos-export.md`.

## Step 1: Export

```bash
python3 scripts/export_chat.py
```

What it does:

- invokes wx-cli locally
- exports private and group sessions by default
- reads the local user's wxid from the wx-cli initialization directory or
  `~/.wx-cli/config.json`
- converts backend output to one stable JSON file per conversation
- sorts messages chronologically
- writes `data/output/_export_index.json`

Useful options:

```bash
python3 scripts/export_chat.py --session-limit 5 --message-limit 100
python3 scripts/export_chat.py --self-wxid wxid_xxx
python3 scripts/export_chat.py --include-system-chats
python3 scripts/export_chat.py --wx-command /absolute/path/to/wx
python3 scripts/export_chat.py --wx-workdir /path/used/for/wx-init
```

Always inspect `_export_index.json`:

- `failures` must be empty for a complete export
- `session_meta` and `history_meta` must not report stale or unknown shards
- `files` is the authoritative input list for the cleaner

Failure routing:

| Symptom | Action |
|---|---|
| `wx-cli is not installed` | Ask the user to run `npm install -g @jackwener/wx-cli` |
| no sessions | Check login state, permissions, and `wx sessions --json` |
| macOS `task_for_pid` / permission error | Refer to `docs/macos-export.md` |
| `unknown_shards` / `possibly_stale` | Ask the user to run `sudo wx init --force` |
| own group messages not recognized | Rerun with `--self-wxid` |
| daemon cannot find `config.json` | Run from the init directory or pass `--wx-workdir` |

Do not fall back to PyWxDump automatically. Current PyWxDump releases deprecate
the old `wxdump all` command. The `--backend wxdump` option exists only for
Windows users who deliberately maintain a compatible legacy environment.

## Step 2: Clean

```bash
python3 scripts/clean_chat_data.py --contact "联系人备注名或 wxid"
```

The cleaner accepts a remark, nickname, conversation name, or wxid. It selects
private chats only. If a display name is ambiguous, rerun with the exact wxid.

Expected files:

- `data/cleaned/contact_messages.txt`
- `data/cleaned/conversation_pairs.jsonl`
- `data/cleaned/contact_style_profile.json`
- `data/cleaned/distillation_input.md`

The cleaner prefers the export index over a directory glob, so stale JSON from
earlier runs does not enter the analysis.

Verify:

- `target_contact` identifies the intended contact
- `total_text_messages` is greater than zero and counts the target's messages
- `total_conversation_pairs` is plausible
- each pair uses `target_reply` and represents `我说 → TA 回复`

## Step 3: Analyze

```bash
python3 scripts/deep_analysis.py
```

Expected file:

- `data/cleaned/deep_analysis.json`

Use real output metrics when generating the skill:

- `reply_stats`
- `style_patterns`
- `reply_length_distribution`
- `active_hours`
- `top_30_replies`

## Step 4: Generate `SKILL.md`

Read:

- `data/cleaned/distillation_input.md`
- `data/cleaned/deep_analysis.json`
- `data/cleaned/contact_style_profile.json`

Generate or fill `skill/distill-ex-girlfriend.skill/SKILL.md` with:

1. three to five recurring mental models
2. five to eight decision heuristics
3. expression patterns backed by actual statistics
4. relationship context and clear limits of a single-private-chat sample
5. values, boundaries, and honest coverage limitations

Avoid vague personality labels. Tie each claim to message examples or aggregate
statistics.

## Step 5: Install

```bash
# macOS
cp -r skill/distill-ex-girlfriend.skill ~/.claude/skills/distill-ex-girlfriend.skill

# Windows
xcopy /E /I "skill\distill-ex-girlfriend.skill" "%USERPROFILE%\.claude\skills\distill-ex-girlfriend.skill"
```

## Privacy rules

- Never upload chat data to external services without explicit user direction.
- Never print or share `~/.wx-cli/all_keys.json`.
- Never print or share `config.json` / `all_keys.json` from the wx-cli init directory.
- Do not commit `data/output/` or `data/cleaned/`.
- Treat contact names, wxids, messages, and analysis files as sensitive.
- Analyze only data the user has the right to access.
- Do not present the generated digital twin as the real contact or infer current
  beliefs from historical messages.
- Obtain appropriate authorization before creating or sharing another person's
  digital twin.
