"""
蒸馏前女友 - Step 1: Export WeChat chat history.

The default backend is wx-cli, which supports macOS and Windows and keeps all
processing local. Its output is normalized to the JSON contract consumed by
clean_chat_data.py.

Usage:
  python scripts/export_chat.py
  python scripts/export_chat.py --output-dir /path/to/output
  python scripts/export_chat.py --self-wxid wxid_xxx
  python scripts/export_chat.py --backend wxdump  # legacy Windows fallback
"""

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path


DEFAULT_SESSION_LIMIT = 10_000
DEFAULT_MESSAGE_LIMIT = 1_000_000
INDEX_FILENAME = "_export_index.json"
SYSTEM_CHAT_TYPES = {"official_account", "folded"}
SELF_DIRECTIONS = {"outgoing", "sent", "self", "me", "from_me", "1"}


class ExportError(RuntimeError):
    """Raised when a backend cannot produce a usable export."""


def _print_command_error(command, result):
    command_text = " ".join(shlex.quote(part) for part in command)
    details = (result.stderr or result.stdout or "").strip()
    if details:
        return f"Command failed ({result.returncode}): {command_text}\n{details}"
    return f"Command failed ({result.returncode}): {command_text}"


def _run(command, *, capture_output=True, cwd=None):
    try:
        return subprocess.run(
            command,
            capture_output=capture_output,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=cwd,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ExportError(f"Command not found: {command[0]}") from exc


def _parse_json_output(text, command):
    text = (text or "").strip()
    if not text:
        raise ExportError(f"No JSON output from: {' '.join(command)}")

    try:
        return json.loads(text)
    except json.JSONDecodeError as first_error:
        # Be tolerant of a backend printing a short status line before JSON.
        decoder = json.JSONDecoder()
        starts = [pos for pos in (text.find("{"), text.find("[")) if pos >= 0]
        for start in sorted(starts):
            try:
                value, _ = decoder.raw_decode(text[start:])
                return value
            except json.JSONDecodeError:
                continue
        preview = text[:500]
        raise ExportError(
            f"Invalid JSON from {' '.join(command)}: {first_error}\n{preview}"
        ) from first_error


def _run_json(command, *, cwd=None):
    result = _run(command, cwd=cwd)
    if result.returncode != 0:
        raise ExportError(_print_command_error(command, result))
    if result.stderr and result.stderr.strip():
        print(f"  wx-cli: {result.stderr.strip()}", file=sys.stderr)
    return _parse_json_output(result.stdout, command)


def _extract_list(payload, keys):
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    for key in keys:
        value = payload.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            nested = _extract_list(value, keys)
            if nested:
                return nested
    return []


def _extract_meta(payload):
    if isinstance(payload, dict) and isinstance(payload.get("meta"), dict):
        return payload["meta"]
    return {}


def _coerce_timestamp(value):
    if isinstance(value, bool) or value is None:
        return 0
    if isinstance(value, (int, float)):
        number = float(value)
        if number > 10_000_000_000:
            number /= 1000
        return int(number)

    text = str(value).strip()
    if not text:
        return 0
    try:
        return _coerce_timestamp(float(text))
    except ValueError:
        pass

    normalized = text.replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(normalized).timestamp())
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return int(datetime.strptime(text, fmt).timestamp())
            except ValueError:
                continue
    return 0


def _first_present(mapping, keys, default=None):
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return default


def _as_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _normalize_type(value):
    text = _as_text(value).strip().lower()
    aliases = {
        "文本": "text",
        "图片": "image",
        "视频": "video",
        "语音": "voice",
        "表情": "sticker",
        "位置": "location",
        "链接": "link",
        "文件": "file",
        "通话": "call",
        "系统": "system",
    }
    return aliases.get(text, text or "text")


def _is_explicitly_self(message):
    for key in ("is_self", "from_self", "from_me", "is_send", "is_sent"):
        value = message.get(key)
        if value is True or value == 1 or str(value).lower() == "true":
            return True
    direction = _as_text(
        _first_present(message, ("direction", "flow", "message_direction"), "")
    ).lower()
    return direction in SELF_DIRECTIONS


def normalize_message(message, session, self_wxid=None):
    """Normalize one wx-cli message to the cleaner's stable input schema."""
    if not isinstance(message, dict):
        return None

    timestamp = _coerce_timestamp(
        _first_present(
            message,
            ("timestamp", "create_time", "createTime", "time", "msg_time"),
            0,
        )
    )
    content = _as_text(
        _first_present(
            message,
            ("content", "text", "message", "message_content", "body"),
            "",
        )
    ).strip()
    message_type = _normalize_type(
        _first_present(message, ("type", "msg_type", "message_type"), "text")
    )
    sender_name = _as_text(
        _first_present(
            message,
            ("sender", "sender_name", "from", "display_name"),
            "",
        )
    ).strip()
    sender_username = _as_text(
        _first_present(
            message,
            ("sender_username", "sender_wxid", "from_username", "from_wxid"),
            "",
        )
    ).strip()

    chat_username = _as_text(session.get("username", "")).strip()
    chat_name = _as_text(session.get("chat", "")).strip()
    is_group = bool(session.get("is_group"))

    is_self = _is_explicitly_self(message)
    if sender_name.lower() == "me" or sender_username.lower() == "me":
        is_self = True
    if self_wxid and sender_username == self_wxid:
        is_self = True

    # wx-cli uses an empty sender for the other person in a private chat and a
    # non-empty sender for messages sent by the local user. Prefer stable wxids
    # when present, and use this documented convention only as a fallback.
    if not is_group and not is_self:
        if sender_username and sender_username not in {chat_username, chat_name}:
            is_self = True
        elif sender_name and sender_name not in {chat_username, chat_name}:
            is_self = True

    sender = "me" if is_self else (sender_name or sender_username or "other")
    normalized = {
        "timestamp": timestamp,
        "sender": sender,
        "content": content,
        "type": message_type,
    }
    if sender_name:
        normalized["sender_name"] = sender_name
    if sender_username:
        normalized["sender_username"] = sender_username
    local_id = _first_present(message, ("local_id", "id", "message_id"))
    if local_id is not None:
        normalized["local_id"] = local_id
    return normalized


def normalize_session(session):
    if not isinstance(session, dict):
        return None
    username = _as_text(
        _first_present(session, ("username", "chat_username", "wxid"), "")
    ).strip()
    chat_name = _as_text(
        _first_present(
            session,
            ("chat", "display", "display_name", "name", "remark", "nickname"),
            username,
        )
    ).strip()
    if not username and not chat_name:
        return None
    chat_type = _as_text(session.get("chat_type", "")).strip().lower()
    is_group = (
        bool(session.get("is_group"))
        or chat_type == "group"
        or username.endswith("@chatroom")
    )
    return {
        "chat": chat_name or username,
        "username": username or chat_name,
        "chat_type": chat_type or ("group" if is_group else "private"),
        "is_group": is_group,
    }


def _infer_self_wxid(messages, session):
    """Infer the local wxid from sent messages in a private conversation."""
    if session.get("is_group"):
        return None
    chat_username = _as_text(session.get("username", "")).strip()
    candidates = {}
    for message in messages:
        if not isinstance(message, dict):
            continue
        sender_username = _as_text(
            _first_present(
                message,
                ("sender_username", "sender_wxid", "from_username", "from_wxid"),
                "",
            )
        ).strip()
        if not sender_username or sender_username == chat_username:
            continue
        candidates[sender_username] = candidates.get(sender_username, 0) + 1
    if not candidates:
        return None
    return max(candidates, key=candidates.get)


def _safe_filename(chat_name, username, position):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", chat_name).strip(" ._")
    name = re.sub(r"\s+", "_", name)
    if not name:
        name = "chat"
    name = name[:60]
    identity = username or chat_name
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:10]
    return f"{position:05d}_{name}_{digest}.json"


def _atomic_json_dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=str(path.parent),
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_name = temp_file.name
            json.dump(value, temp_file, ensure_ascii=False, indent=2)
            temp_file.write("\n")
        try:
            os.chmod(temp_name, 0o600)
        except OSError:
            pass
        os.replace(temp_name, path)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


def _load_self_wxid(explicit=None, wx_workdir=None):
    if explicit:
        return explicit
    config_paths = []
    env_config = os.environ.get("WX_CLI_CONFIG")
    if env_config:
        config_paths.append(Path(env_config).expanduser())
    if wx_workdir:
        config_paths.append(Path(wx_workdir) / "config.json")
    config_paths.append(Path.cwd() / "config.json")
    config_paths.append(Path(__file__).resolve().parent.parent / "config.json")
    config_paths.append(Path.home() / ".wx-cli" / "config.json")

    visited = set()
    for config_path in config_paths:
        config_path = config_path.resolve()
        if config_path in visited:
            continue
        visited.add(config_path)
        try:
            with config_path.open("r", encoding="utf-8") as config_file:
                config = json.load(config_file)
        except (OSError, json.JSONDecodeError):
            continue
        for key in ("your_wxid", "self_wxid", "wxid"):
            value = config.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def _resolve_wx_workdir(explicit=None):
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if not path.is_dir():
            raise ExportError(f"wx-cli working directory not found: {path}")
        return path

    candidates = (
        Path.cwd(),
        Path(__file__).resolve().parent.parent,
        Path.home() / ".wx-cli",
    )
    for candidate in candidates:
        if (candidate / "config.json").is_file():
            return candidate.resolve()
    return Path.cwd().resolve()


def _resolve_command(command_text):
    parts = shlex.split(command_text)
    if not parts:
        raise ExportError("--wx-command cannot be empty")
    executable = parts[0]
    if os.path.sep not in executable and shutil.which(executable) is None:
        init_command = (
            "wx init" if platform.system() == "Windows" else "sudo wx init"
        )
        raise ExportError(
            "wx-cli is not installed or is not on PATH.\n"
            "Install it with: npm install -g @jackwener/wx-cli\n"
            f"Then initialize it with: {init_command}"
        )
    if os.path.sep in executable and not os.path.isfile(executable):
        raise ExportError(f"wx-cli executable not found: {executable}")
    return parts


def export_with_wx_cli(
    *,
    output_dir,
    wx_command="wx",
    session_limit=DEFAULT_SESSION_LIMIT,
    message_limit=DEFAULT_MESSAGE_LIMIT,
    self_wxid=None,
    wx_workdir=None,
    include_system_chats=False,
    fail_fast=False,
):
    command = _resolve_command(wx_command)
    wx_workdir = _resolve_wx_workdir(wx_workdir)
    version_result = _run(command + ["--version"], cwd=wx_workdir)
    if version_result.returncode != 0:
        raise ExportError(_print_command_error(command + ["--version"], version_result))
    version = (version_result.stdout or version_result.stderr or "unknown").strip()
    print(f"  Backend: {version}")
    print(f"  wx-cli working directory: {wx_workdir}")

    session_command = command + [
        "sessions",
        "--limit",
        str(session_limit),
        "--json",
    ]
    session_payload = _run_json(session_command, cwd=wx_workdir)
    raw_sessions = _extract_list(
        session_payload, ("sessions", "results", "items", "data")
    )
    if not raw_sessions:
        raise ExportError(
            "wx-cli returned no sessions. Make sure WeChat is running and "
            "run `sudo wx init` before exporting."
        )

    normalized_sessions = []
    for raw_session in raw_sessions:
        session = normalize_session(raw_session)
        if session is None:
            continue
        if not include_system_chats and session["chat_type"] in SYSTEM_CHAT_TYPES:
            continue
        normalized_sessions.append(session)
    # Process private conversations first. If config.json does not contain the
    # local wxid, sent private messages can usually identify it before groups.
    normalized_sessions.sort(key=lambda item: item["is_group"])

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True, mode=0o700)
    self_wxid = _load_self_wxid(self_wxid, wx_workdir)

    exported_files = []
    failures = []
    total_messages = 0
    history_meta = {}
    warned_about_self_wxid = False

    for position, session in enumerate(normalized_sessions, start=1):
        if session["is_group"] and not self_wxid and not warned_about_self_wxid:
            print(
                "  Warning: your wxid was not found in the wx-cli config and "
                "could not be inferred. Use --self-wxid to identify your own "
                "group messages reliably.",
                file=sys.stderr,
            )
            warned_about_self_wxid = True
        print(
            f"  [{position}/{len(normalized_sessions)}] "
            f"{session['chat']} ({session['chat_type']})"
        )
        history_command = command + [
            "history",
            session["username"],
            "--limit",
            str(message_limit),
            "--json",
        ]
        try:
            history_payload = _run_json(history_command, cwd=wx_workdir)
            raw_messages = _extract_list(
                history_payload, ("messages", "results", "items", "data")
            )
            meta = _extract_meta(history_payload)
            if meta:
                history_meta[session["username"]] = meta
        except ExportError as exc:
            failure = {"chat": session["chat"], "error": str(exc)}
            failures.append(failure)
            print(f"    Failed: {exc}", file=sys.stderr)
            if fail_fast:
                raise
            continue

        if not self_wxid:
            inferred_wxid = _infer_self_wxid(raw_messages, session)
            if inferred_wxid:
                self_wxid = inferred_wxid
                print("    Identified the local wxid from sent messages")

        messages = []
        for raw_position, raw_message in enumerate(raw_messages):
            message = normalize_message(raw_message, session, self_wxid)
            if message is None:
                continue
            message["_source_order"] = raw_position
            messages.append(message)
        messages.sort(key=lambda item: (item["timestamp"], item["_source_order"]))
        for message in messages:
            message.pop("_source_order", None)

        filename = _safe_filename(
            session["chat"], session["username"], position
        )
        chat_export = {
            "chat": session["username"],
            "username": session["username"],
            "contact_remark": session["chat"],
            "contact_nick_name": session["chat"],
            "chat_type": session["chat_type"],
            "is_group": session["is_group"],
            "messages": messages,
        }
        _atomic_json_dump(output_path / filename, chat_export)
        exported_files.append(filename)
        total_messages += len(messages)
        print(f"    Exported {len(messages):,} messages")

    index = {
        "format_version": 2,
        "backend": "wx-cli",
        "backend_version": version,
        "exported_at": datetime.now().astimezone().isoformat(),
        "session_limit": session_limit,
        "message_limit_per_chat": message_limit,
        "session_count": len(exported_files),
        "message_count": total_messages,
        "self_wxid_detected": bool(self_wxid),
        "files": exported_files,
        "failures": failures,
        "session_meta": _extract_meta(session_payload),
        "history_meta": history_meta,
    }
    _atomic_json_dump(output_path / INDEX_FILENAME, index)

    if not exported_files:
        raise ExportError("No conversations could be exported.")
    return index


def export_with_wxdump(output_dir):
    """Run the deprecated Windows backend for users pinned to an older release."""
    wxdump = shutil.which("wxdump")
    if not wxdump:
        raise ExportError(
            "Legacy backend requested, but wxdump is not installed. "
            "Install a compatible PyWxDump release first."
        )
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    for args, label in ((["info"], "Reading WeChat info"), (["all"], "Exporting")):
        print(f"  {label}...")
        result = _run([wxdump] + args, capture_output=False, cwd=output_dir)
        if result.returncode != 0:
            raise ExportError(f"wxdump {' '.join(args)} failed")
    print(
        "  Note: recent PyWxDump releases have deprecated `wxdump all`. "
        "Prefer the wx-cli backend."
    )
    return {"backend": "wxdump", "session_count": None, "message_count": None}


def choose_backend(requested):
    if requested != "auto":
        return requested
    # wx-cli is the maintained cross-platform path. Keep wxdump opt-in only.
    return "wx-cli"


def build_parser():
    parser = argparse.ArgumentParser(
        description="Export local WeChat history on macOS or Windows"
    )
    parser.add_argument(
        "--output-dir",
        default=os.path.join(os.path.dirname(__file__), "..", "data", "output"),
        help="Directory for normalized JSON files (default: data/output/)",
    )
    parser.add_argument(
        "--backend",
        choices=("auto", "wx-cli", "wxdump"),
        default="auto",
        help="Export backend (default: wx-cli on every supported platform)",
    )
    parser.add_argument(
        "--wx-command",
        default=os.environ.get("WECHAT_WX_COMMAND", "wx"),
        help="wx-cli command or executable path (default: wx)",
    )
    parser.add_argument(
        "--wx-workdir",
        default=os.environ.get("WECHAT_WX_WORKDIR"),
        help=(
            "Directory containing wx-cli config.json/all_keys.json "
            "(default: auto-detect)"
        ),
    )
    parser.add_argument(
        "--session-limit",
        type=int,
        default=DEFAULT_SESSION_LIMIT,
        help=f"Maximum sessions to inspect (default: {DEFAULT_SESSION_LIMIT})",
    )
    parser.add_argument(
        "--message-limit",
        type=int,
        default=DEFAULT_MESSAGE_LIMIT,
        help=(
            "Maximum messages per conversation "
            f"(default: {DEFAULT_MESSAGE_LIMIT})"
        ),
    )
    parser.add_argument(
        "--self-wxid",
        default=None,
        help="Your wxid; normally read from wx-cli config or inferred",
    )
    parser.add_argument(
        "--include-system-chats",
        action="store_true",
        help="Also export official-account and folded aggregate sessions",
    )
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Stop at the first conversation that fails",
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.session_limit <= 0 or args.message_limit <= 0:
        parser.error("--session-limit and --message-limit must be positive")

    output_dir = os.path.abspath(args.output_dir)
    backend = choose_backend(args.backend)

    print("=" * 64)
    print("蒸馏前女友 - Step 1: Export Chat History")
    print("=" * 64)
    print(f"Platform: {platform.system()} {platform.machine()}")
    print(f"Backend: {backend}")
    print(f"Output:  {output_dir}")
    print()

    try:
        if backend == "wx-cli":
            result = export_with_wx_cli(
                output_dir=output_dir,
                wx_command=args.wx_command,
                session_limit=args.session_limit,
                message_limit=args.message_limit,
                self_wxid=args.self_wxid,
                wx_workdir=args.wx_workdir,
                include_system_chats=args.include_system_chats,
                fail_fast=args.fail_fast,
            )
        else:
            if platform.system() != "Windows":
                raise ExportError("The wxdump backend only works on Windows.")
            result = export_with_wxdump(output_dir)
    except ExportError as exc:
        print(f"\nExport failed: {exc}", file=sys.stderr)
        if platform.system() == "Darwin":
            print("\nmacOS setup:", file=sys.stderr)
            print(
                "  1. Grant Full Disk Access to your terminal app.",
                file=sys.stderr,
            )
            print(
                "  2. Install: npm install -g @jackwener/wx-cli",
                file=sys.stderr,
            )
            print(
                "  3. Follow the wx-cli macOS signing guide.",
                file=sys.stderr,
            )
            print(
                "  4. In one fixed directory, keep WeChat running and run: "
                "sudo wx init",
                file=sys.stderr,
            )
            print(
                "  5. Export from that directory or pass: "
                "--wx-workdir /that/directory",
                file=sys.stderr,
            )
        elif platform.system() == "Windows":
            print("\nWindows setup:", file=sys.stderr)
            print(
                "  1. Install: npm install -g @jackwener/wx-cli",
                file=sys.stderr,
            )
            print(
                "  2. In an Administrator PowerShell, run: wx init",
                file=sys.stderr,
            )
        return 1

    print()
    print("=" * 64)
    print("Export complete")
    if result.get("session_count") is not None:
        print(f"  Conversations: {result['session_count']:,}")
    if result.get("message_count") is not None:
        print(f"  Messages:      {result['message_count']:,}")
    if result.get("failures"):
        print(f"  Failed chats:  {len(result['failures']):,}")
    print(f"  Files:         {output_dir}")
    print()
    print("Next: python scripts/clean_chat_data.py")
    print("=" * 64)
    return 2 if result.get("failures") else 0


if __name__ == "__main__":
    sys.exit(main())
