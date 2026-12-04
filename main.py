#!/usr/bin/env python3
"""news-image-20261204 entrypoint.

Copies the front-page image (entry.png, shipped beside this file) to
$MAKEFUN_OUTPUT_DIR/entry.png after validating that it is a whole PNG
within the competition limits: at most 1 MiB, at most 1024x1024 px,
every chunk checksummed and the file ending exactly at IEND.

The page is a fixed 1024x1024 front page, so validation also pins the
exact dimensions and the 8-bit RGB colour type Pillow writes: a file
that merely happens to be a valid PNG of some other size or format is
rejected instead of being silently shipped.

Standard library only. No network, no clock, no randomness: two runs
write byte-identical output.
"""

import argparse
import hashlib
import os
import struct
import sys
import zlib

MAX_BYTES = 1048576
MAX_DIM = 1024
# The competition entry is one fixed-format front page.
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
EXPECTED_BIT_DEPTH = 8
EXPECTED_COLOR_TYPES = (2, 6)  # RGB, RGBA

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def fail(message):
    print("error: " + message, file=sys.stderr)
    raise SystemExit(1)


def validate_png(data):
    """Check data is one whole PNG within the size limits.

    Returns (width, height). Raises ValueError on any problem.
    """
    if len(data) > MAX_BYTES:
        raise ValueError("file is %d bytes, over the 1 MiB limit"
                         % len(data))
    if len(data) < 8 or data[:8] != PNG_SIGNATURE:
        raise ValueError("not a PNG file (bad signature)")
    pos = 8
    width = height = None
    saw_iend = False
    first_chunk = True
    while True:
        if pos + 8 > len(data):
            raise ValueError("truncated chunk header")
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        chunk_end = pos + 8 + length + 4
        if chunk_end > len(data):
            raise ValueError("truncated %s chunk" % ctype.decode("latin-1"))
        chunk_data = data[pos + 8:pos + 8 + length]
        stored_crc, = struct.unpack(">I", data[pos + 8 + length:chunk_end])
        actual_crc = zlib.crc32(ctype)
        actual_crc = zlib.crc32(chunk_data, actual_crc)
        if stored_crc != (actual_crc & 0xFFFFFFFF):
            raise ValueError("bad CRC in %s chunk"
                             % ctype.decode("latin-1"))
        if first_chunk and ctype != b"IHDR":
            raise ValueError("first chunk is %s, not IHDR"
                             % ctype.decode("latin-1"))
        first_chunk = False
        if ctype == b"IHDR":
            if length != 13:
                raise ValueError("bad IHDR length")
            width, height = struct.unpack(">II", chunk_data[:8])
            if width > MAX_DIM or height > MAX_DIM:
                raise ValueError("image is %dx%d, over the 1024x1024 "
                                 "limit" % (width, height))
            if width == 0 or height == 0:
                raise ValueError("image has a zero dimension")
            if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
                raise ValueError("image is %dx%d, expected %dx%d front page"
                                 % (width, height,
                                    EXPECTED_WIDTH, EXPECTED_HEIGHT))
            bit_depth = chunk_data[8]
            color_type = chunk_data[9]
            if bit_depth != EXPECTED_BIT_DEPTH:
                raise ValueError("bit depth is %d, expected %d"
                                 % (bit_depth, EXPECTED_BIT_DEPTH))
            if color_type not in EXPECTED_COLOR_TYPES:
                raise ValueError("color type is %d, expected RGB/RGBA"
                                 % color_type)
        if ctype == b"IEND":
            if length != 0:
                raise ValueError("IEND chunk carries data")
            if chunk_end != len(data):
                raise ValueError("trailing bytes after IEND")
            saw_iend = True
            break
        pos = chunk_end
    if not saw_iend:
        raise ValueError("no IEND chunk")
    if width is None:
        raise ValueError("no IHDR chunk")
    return width, height


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate entry.png and copy it to the output directory.")
    parser.add_argument(
        "--output", metavar="DIR",
        help="output directory (overrides MAKEFUN_OUTPUT_DIR)")
    args = parser.parse_args(argv)

    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "entry.png")
    try:
        with open(source, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        fail("cannot read %s: %s" % (source, exc))

    try:
        width, height = validate_png(data)
    except ValueError as exc:
        fail("entry.png failed validation: %s" % exc)

    out_dir = args.output or os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    out_path = os.path.join(out_dir, "entry.png")
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "wb") as handle:
        handle.write(data)

    with open(out_path, "rb") as handle:
        written = handle.read()
    if hashlib.sha256(written).hexdigest() != \
            hashlib.sha256(data).hexdigest():
        fail("written file does not match entry.png")

    print("wrote %s (%dx%d, %d bytes, sha256 %s)"
          % (out_path, width, height, len(data),
             hashlib.sha256(data).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
