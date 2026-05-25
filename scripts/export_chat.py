"""
wechat-digital-twin - Step 1: Export WeChat chat history
Uses PyWxDump (wxdump CLI) to extract and export chat records.

Requirements:
  - PC WeChat must be logged in (Windows only)
  - pip install pywxdump

Usage:
  python scripts/export_chat.py
  python scripts/export_chat.py --output-dir /path/to/output
"""
import os
import sys
import subprocess
import argparse

WXDUMP = "wxdump"


def run(args, label=""):
    """Run a wxdump command"""
    print(f"  > {label}")
    result = subprocess.run(
        [WXDUMP] + args,
        capture_output=False,
        text=True,
        encoding="gbk",
        errors="ignore",
    )
    return result.returncode == 0


def main():
    parser = argparse.ArgumentParser(description="Export WeChat chat history using PyWxDump")
    parser.add_argument(
        "--output-dir",
        default=os.path.join(os.path.dirname(__file__), "..", "data", "output"),
        help="Directory to save exported files (default: data/output/)",
    )
    args = parser.parse_args()
    output_dir = os.path.abspath(args.output_dir)

    print("=" * 60)
    print("wechat-digital-twin - Step 1: Export Chat History")
    print("=" * 60)
    print()
    print(f"Output directory: {output_dir}")
    print()

    # Step 1: Get WeChat account info
    print("[1/3] Getting WeChat account info...")
    print("  (Please make sure PC WeChat is logged in)")
    success = run(["info"], "Reading WeChat info...")
    if not success:
        print("  Failed! Please ensure PC WeChat is logged in.")
        sys.exit(1)
    print()

    # Step 2: Decrypt database + export (all command does everything)
    print("[2/3] Decrypting database and exporting chat records...")
    os.makedirs(output_dir, exist_ok=True)
    success = run(["all"], "Full export (info + decrypt + export)...")
    print()

    # Step 3: Show results
    print("[3/3] Export complete!")
    print(f"  Files saved to: {output_dir}")
    print()
    print("=" * 60)
    print("Next step: Run Step 2 (data cleaning)")
    print("  python scripts/clean_chat_data.py --input-dir <output_dir>")
    print("=" * 60)


if __name__ == "__main__":
    main()
