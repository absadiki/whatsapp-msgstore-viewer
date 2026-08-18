#!/usr/bin/env python3
"""Convert a WhatsApp E2EE backup key string into an encrypted_backup.key file.

The reverse of keytostring.py:

    python keytostring.py encrypted_backup.key   # prints the 32-byte key as hex

Usage:
    python e2ee_to_key.py [e2ee_string] [-o OUTPUT]

The e2ee_string can be either:
  - a path to a file containing the 64-character hex key
    (e.g. db/15_encrypted_backup.txt), or
  - the 64-character hex key itself.

Output:
  - If e2ee_string is a file path, the key file is written next to it with a
    .key extension (e.g. db/15_encrypted_backup.txt -> db/15_encrypted_backup.key).
  - Otherwise it is written to "encrypted_backup.key" in the current directory.
  - Use -o/--output to override the output path.
"""

import argparse
import os
import struct
import sys

# Java-serialized byte[] header — the format WhatsApp uses for encrypted_backup.key.
# Layout: STREAM_MAGIC(0xACED) STREAM_VERSION(5) TC_ARRAY(0x75) TC_CLASSDESC(0x72)
#         name_len(2) "[B" serialVersionUID(8) SC_SERIALIZABLE(0x02) field_count(0)
#         TC_ENDBLOCKDATA(0x78) TC_NULL(0x70) array_length(4) <data>
_JAVA_BYTE_ARRAY_HEADER = (
    b"\xac\xed\x00\x05"  # STREAM_MAGIC + STREAM_VERSION
    b"\x75"  # TC_ARRAY
    b"\x72"  # TC_CLASSDESC
    b"\x00\x02"  # class name length
    b"[B"  # class name (byte array)
    b"\xac\xf3\x17\xf8\x06\x08\x54\xe0"  # serialVersionUID of [B
    b"\x02"  # classDescFlags: SC_SERIALIZABLE
    b"\x00\x00"  # no fields
    b"\x78"  # TC_ENDBLOCKDATA
    b"\x70"  # TC_NULL (no superclass)
)


def build_key_file(key_bytes: bytes) -> bytes:
    """Wrap the raw key bytes in the Java-serialized byte[] format."""
    return _JAVA_BYTE_ARRAY_HEADER + struct.pack(">I", len(key_bytes)) + key_bytes


def load_e2ee_string(arg: str) -> str:
    """Return the e2ee hex string, reading from a file if arg is a path."""
    if os.path.isfile(arg):
        with open(arg, "r", encoding="utf-8") as f:
            return f.read().strip()
    return arg.strip()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert a WhatsApp E2EE backup key string into an encrypted_backup.key file."
    )
    parser.add_argument(
        "e2ee_string",
        nargs="?",
        help="64-char hex key, or a path to a file containing it",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="output key file path (default: derived from input, or encrypted_backup.key)",
    )
    args = parser.parse_args()

    if not args.e2ee_string:
        parser.print_usage(sys.stderr)
        print("error: missing e2ee_string", file=sys.stderr)
        return 1

    raw = load_e2ee_string(args.e2ee_string)

    # Strip any 0x prefix or surrounding whitespace.
    raw = raw.strip()
    if raw.lower().startswith("0x"):
        raw = raw[2:]

    try:
        key_bytes = bytes.fromhex(raw)
    except ValueError:
        print(
            f"error: '{raw}' is not a valid hex string "
            "(or the file does not exist)",
            file=sys.stderr,
        )
        return 1

    if len(key_bytes) != 32:
        print(
            f"error: expected a 32-byte key (64 hex chars), got {len(key_bytes)} bytes",
            file=sys.stderr,
        )
        return 1

    # Determine the output path.
    if args.output:
        out_path = args.output
    elif os.path.isfile(args.e2ee_string):
        base, _ = os.path.splitext(args.e2ee_string)
        out_path = base + ".key"
    else:
        out_path = "encrypted_backup.key"

    key_file = build_key_file(key_bytes)

    try:
        with open(out_path, "wb") as f:
            f.write(key_file)
    except OSError as e:
        print(f"error: cannot write '{out_path}': {e}", file=sys.stderr)
        return 1

    print(f"wrote {len(key_file)} bytes to '{out_path}'")
    print(f"key: {key_bytes.hex()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
