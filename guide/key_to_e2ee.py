#!/usr/bin/env python3
"""Convert a WhatsApp encrypted_backup.key file into an E2EE backup key string.

The reverse of e2ee_to_key.py:

    python e2ee_to_key.py <hex-string>   # writes encrypted_backup.key

Usage:
    python key_to_e2ee.py [key_file] [-o OUTPUT]

Reads the last 32 bytes of the key file and writes them as a 64-character
hex string.

Output:
  - If key_file is a file path, the hex string is written next to it with a
    .txt extension (e.g. db/14/14_key -> db/14/14_key.txt).
  - Otherwise it is written to "encrypted_backup.txt" in the current directory.
  - Use -o/--output to override the output path.
"""

import argparse
import os
import sys


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert a WhatsApp encrypted_backup.key file into an E2EE backup key string."
    )
    parser.add_argument(
        "key_file",
        nargs="?",
        default="encrypted_backup.key",
        help="path to the key file (default: encrypted_backup.key)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="output .txt file path (default: derived from input, or encrypted_backup.txt)",
    )
    args = parser.parse_args()

    try:
        with open(args.key_file, "rb") as f:
            data = f.read()
    except OSError as e:
        print(f"error: cannot read '{args.key_file}': {e}", file=sys.stderr)
        return 1

    if len(data) < 32:
        print(
            f"error: '{args.key_file}' is only {len(data)} bytes; "
            "cannot extract 32 bytes",
            file=sys.stderr,
        )
        return 1

    key_bytes = data[-32:]

    # Determine the output path.
    if args.output:
        out_path = args.output
    elif os.path.isfile(args.key_file):
        base, _ = os.path.splitext(args.key_file)
        out_path = base + ".txt"
    else:
        out_path = "encrypted_backup.txt"

    try:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(key_bytes.hex() + "\n")
    except OSError as e:
        print(f"error: cannot write '{out_path}': {e}", file=sys.stderr)
        return 1

    print(f"wrote {len(key_bytes.hex())} chars to '{out_path}'")
    print(f"key: {key_bytes.hex()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
