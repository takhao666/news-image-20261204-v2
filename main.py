#!/usr/bin/env python3
"""news-image-20261204 entrypoint.

Copies the front-page image (entry.png, shipped beside this file) to
$MAKEFUN_OUTPUT_DIR/entry.png after validating that it is a whole PNG
inside the competition limits: at most 1 MiB, at most 1024x1024 px,
every chunk checksummed and the file ending exactly at IEND.

The page is a fixed 1024x1024 front page, so validation also pins the
exact dimensions and the 8-bit RGB colour type Pillow writes: a file
that merely happens to be a valid PNG of some other size or format is
rejected instead of being silently shipped.

Beyond the structural checks, the entrypoint decodes the pixels (pure
standard library, no Pillow needed here) and measures the ink on the
page: how much of it is dark, how bright it is on average, and how
strong the contrast is inside the bands where the headlines sit. With
--report those numbers are written out as JSON; with --strict they
become pass/fail gates, so a washed-out or blank page cannot slip
through as a valid entry.

Standard library only. No network, no clock, no randomness: two runs
write byte-identical output.
"""

import argparse
import hashlib
import json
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

# Strict-mode gates for the decoded-pixel measurements.
STRICT_INK_MIN = 0.02
STRICT_INK_MAX = 0.60
STRICT_LUMA_MIN = 120
STRICT_LUMA_MAX = 245
STRICT_CONTRAST_MIN = 0.35

# Bands where the page's text lives, used for contrast sampling.
# Each box is (x0, y0, x1, y1) in page coordinates.
TEXT_REGIONS = {
    "masthead": (24, 10, 1000, 72),
    "lead_headline": (516, 184, 1000, 276),
    "grid_headlines": (24, 592, 1000, 650),
}


def fail(message):
    print("error: " + message, file=sys.stderr)
    raise SystemExit(1)


def iter_chunks(data):
    """Yield (ctype, body) for each chunk, verifying CRCs on the way.

    Raises ValueError on a bad signature, a truncated chunk, a bad CRC,
    a first chunk that is not IHDR, data inside IEND, or trailing bytes
    after IEND. The generator stops right after yielding IEND.
    """
    if len(data) < 8 or data[:8] != PNG_SIGNATURE:
        raise ValueError("not a PNG file (bad signature)")
    pos = 8
    first = True
    while True:
        if pos + 8 > len(data):
            raise ValueError("truncated chunk header")
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        end = pos + 8 + length + 4
        if end > len(data):
            raise ValueError("truncated %s chunk"
                             % ctype.decode("latin-1"))
        body = data[pos + 8:pos + 8 + length]
        stored, = struct.unpack(">I", data[pos + 8 + length:end])
        check = zlib.crc32(body, zlib.crc32(ctype)) & 0xFFFFFFFF
        if stored != check:
            raise ValueError("bad CRC in %s chunk"
                             % ctype.decode("latin-1"))
        if first and ctype != b"IHDR":
            raise ValueError("first chunk is %s, not IHDR"
                             % ctype.decode("latin-1"))
        first = False
        yield ctype, body
        if ctype == b"IEND":
            if length != 0:
                raise ValueError("IEND chunk carries data")
            if end != len(data):
                raise ValueError("trailing bytes after IEND")
            return
        pos = end


def validate_png(data):
    """Check data is one whole PNG within the size limits.

    Returns (width, height, color_type, idat_bytes). Raises ValueError
    on any problem.
    """
    if len(data) > MAX_BYTES:
        raise ValueError("file is %d bytes, over the 1 MiB limit"
                         % len(data))
    width = height = None
    color_type = None
    idat_parts = []
    saw_iend = False
    for ctype, body in iter_chunks(data):
        if ctype == b"IHDR":
            if len(body) != 13:
                raise ValueError("bad IHDR length")
            width, height = struct.unpack(">II", body[:8])
            if width > MAX_DIM or height > MAX_DIM:
                raise ValueError("image is %dx%d, over the 1024x1024 "
                                 "limit" % (width, height))
            if width == 0 or height == 0:
                raise ValueError("image has a zero dimension")
            if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
                raise ValueError("image is %dx%d, expected %dx%d front page"
                                 % (width, height,
                                    EXPECTED_WIDTH, EXPECTED_HEIGHT))
            bit_depth = body[8]
            color_type = body[9]
            if bit_depth != EXPECTED_BIT_DEPTH:
                raise ValueError("bit depth is %d, expected %d"
                                 % (bit_depth, EXPECTED_BIT_DEPTH))
            if color_type not in EXPECTED_COLOR_TYPES:
                raise ValueError("color type is %d, expected RGB/RGBA"
                                 % color_type)
            if body[12] != 0:
                raise ValueError("interlaced PNGs are not supported")
        elif ctype == b"IDAT":
            idat_parts.append(body)
        elif ctype == b"IEND":
            saw_iend = True
    if not saw_iend:
        raise ValueError("no IEND chunk")
    if width is None:
        raise ValueError("no IHDR chunk")
    return width, height, color_type, b"".join(idat_parts)


def _paeth(left, up, up_left):
    """Paeth predictor: the neighbour closest to left + up - up_left."""
    guess = left + up - up_left
    pa, pb, pc = abs(guess - left), abs(guess - up), abs(guess - up_left)
    if pa <= pb and pa <= pc:
        return left
    if pb <= pc:
        return up
    return up_left


def decode_pixels(idat, width, height, color_type):
    """Decode an 8-bit non-interlaced RGB/RGBA PNG into rows of RGB.

    Returns a list of rows; each row is a list of (r, g, b) tuples.
    Reverses all five PNG row filters, so it reads whatever filter
    Pillow chose per row.
    """
    channels = 3 if color_type == 2 else 4
    stride = width * channels
    raw = zlib.decompress(idat)
    expected = height * (stride + 1)
    if len(raw) != expected:
        raise ValueError("IDAT payload is %d bytes, expected %d"
                         % (len(raw), expected))
    rows = []
    previous = bytearray(stride)
    offset = 0
    for _ in range(height):
        kind = raw[offset]
        offset += 1
        line = bytearray(raw[offset:offset + stride])
        offset += stride
        if kind == 0:
            pass
        elif kind == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif kind == 2:
            for i in range(stride):
                line[i] = (line[i] + previous[i]) & 0xFF
        elif kind == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + (left + previous[i]) // 2) & 0xFF
        elif kind == 4:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                up = previous[i]
                up_left = previous[i - channels] if i >= channels else 0
                line[i] = (line[i] + _paeth(left, up, up_left)) & 0xFF
        else:
            raise ValueError("unknown PNG filter %d" % kind)
        rows.append([tuple(line[i:i + 3])
                     for i in range(0, stride, channels)])
        previous = line
    return rows


def _luma(pixel):
    r, g, b = pixel
    return (299 * r + 587 * g + 114 * b) // 1000


def ink_stats(rows):
    """Ink coverage and brightness over the decoded pixels."""
    total = 0
    dark = 0
    luma_sum = 0
    for row in rows:
        for pixel in row:
            luma = _luma(pixel)
            total += 1
            luma_sum += luma
            if luma < 128:
                dark += 1
    return {
        "pixels": total,
        "ink_fraction": dark / total,
        "mean_luma": luma_sum / total,
    }


def region_contrast(rows, box):
    """Contrast inside a text band, from the 5th/95th luma percentiles.

    Returns (bright - dark) / (bright + dark); 0 means no contrast,
    1 means pure black on pure white.
    """
    x0, y0, x1, y1 = box
    values = []
    for y in range(y0, min(y1, len(rows))):
        for x in range(x0, min(x1, len(rows[y]))):
            values.append(_luma(rows[y][x]))
    if not values:
        return 0.0
    values.sort()
    low = values[len(values) // 20]
    high = values[(len(values) * 19) // 20]
    if high + low == 0:
        return 0.0
    return (high - low) / (high + low)


def check_strict(stats, contrasts):
    """Apply the strict-mode gates; return a list of failure messages."""
    problems = []
    ink = stats["ink_fraction"]
    if ink < STRICT_INK_MIN:
        problems.append("ink coverage %.3f is below %.2f (page looks blank)"
                        % (ink, STRICT_INK_MIN))
    if ink > STRICT_INK_MAX:
        problems.append("ink coverage %.3f is above %.2f (page looks solid)"
                        % (ink, STRICT_INK_MAX))
    luma = stats["mean_luma"]
    if luma < STRICT_LUMA_MIN or luma > STRICT_LUMA_MAX:
        problems.append("mean luma %.1f is outside %.0f-%.0f"
                        % (luma, STRICT_LUMA_MIN, STRICT_LUMA_MAX))
    for name, value in contrasts.items():
        if value < STRICT_CONTRAST_MIN:
            problems.append("contrast in %s is %.2f, below %.2f"
                            % (name, value, STRICT_CONTRAST_MIN))
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate entry.png and copy it to the output directory.")
    parser.add_argument(
        "--output", metavar="DIR",
        help="output directory (overrides MAKEFUN_OUTPUT_DIR)")
    parser.add_argument(
        "--report", metavar="FILE",
        help="write validation and ink measurements as JSON to FILE")
    parser.add_argument(
        "--strict", action="store_true",
        help="fail when ink coverage, brightness or text contrast "
             "falls outside the expected range for a printed page")
    args = parser.parse_args(argv)

    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "entry.png")
    try:
        with open(source, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        fail("cannot read %s: %s" % (source, exc))

    try:
        width, height, color_type, idat = validate_png(data)
        rows = decode_pixels(idat, width, height, color_type)
    except ValueError as exc:
        fail("entry.png failed validation: %s" % exc)
    except zlib.error as exc:
        fail("entry.png failed validation: bad IDAT data (%s)" % exc)

    stats = ink_stats(rows)
    contrasts = {name: region_contrast(rows, box)
                 for name, box in TEXT_REGIONS.items()}

    problems = check_strict(stats, contrasts) if args.strict else []
    if problems:
        for problem in problems:
            print("error: strict check failed: " + problem, file=sys.stderr)
        raise SystemExit(1)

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

    digest = hashlib.sha256(data).hexdigest()
    print("wrote %s (%dx%d, %d bytes, sha256 %s)"
          % (out_path, width, height, len(data), digest))
    print("ink %.1f%% mean-luma %.1f contrast %s"
          % (stats["ink_fraction"] * 100, stats["mean_luma"],
             ", ".join("%s %.2f" % (name, value)
                       for name, value in contrasts.items())))

    if args.report:
        report = {
            "file": "entry.png",
            "width": width,
            "height": height,
            "bytes": len(data),
            "sha256": digest,
            "ink_fraction": round(stats["ink_fraction"], 4),
            "mean_luma": round(stats["mean_luma"], 1),
            "contrast": {name: round(value, 3)
                         for name, value in contrasts.items()},
            "strict": args.strict,
            "passed": not problems,
        }
        with open(args.report, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
        print("report wrote %s" % args.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
