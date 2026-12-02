"""No tracked text file may be stored as UTF-16 or UTF-32.

A UTF-16 or UTF-32 file puts a NUL byte beside every ASCII character, so a gate
that matches ASCII patterns against a file's bytes reads straight past it.
`scripts/check_secrets.py` was taught to read such files in the wide encodings,
but the path scan in `.github/workflows/pii_scan.yml` still greps the bytes of a
diff. Measured 2026-11-30 in a throwaway repo, with that workflow's own
`git diff --text --no-textconv --no-ext-diff --output-indicator-new='>'` and its
`/home/` pattern, on GNU grep 3.0 and git 2.55.0.windows.3: a home-directory
path on an added line of a UTF-8 file gave 1 hit, and the same line written as
UTF-16LE gave 0. Rather than teach every byte-level gate a second reading, this
test keeps the wide encodings out of the tracked tree.

Windows PowerShell 5.1's `>` redirection and `Out-File` write UTF-16LE, which is
how such a file reaches a commit. The one carrier found when this test was
written was `docs/pipeline/dag.svg`: ASCII-only text stored as UTF-16LE with no
byte-order mark, under an XML declaration that names UTF-8. It was re-encoded
to UTF-8 in the commit that added this test.

Scan population: every blob in the index, as listed by `git ls-files -s`, read
from the object store with `git cat-file --batch` rather than from the working
tree, so a CRLF Windows checkout and a Linux clone give the same answer and a
staged change is seen before it is committed. Submodule entries carry no blob
and are skipped. No path is excluded, `data/` and `results/` included: a binary
is told apart from wide text by its content, as `wide_encoding` describes, not
by where it sits.
"""

from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None, reason="needs git to read the tracked blobs"
)

# Stripped although the root conftest.py already does it, so the throwaway repos
# below can never be resolved through the real repository (a hook exports these).
_GIT_DISCOVERY_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")

# Checked longest first: a UTF-32LE mark begins with the UTF-16LE one.
_BYTE_ORDER_MARKS = (
    (b"\xff\xfe\x00\x00", "utf-32-le"),
    (b"\x00\x00\xfe\xff", "utf-32-be"),
    (b"\xff\xfe", "utf-16-le"),
    (b"\xfe\xff", "utf-16-be"),
)
_LABELS = {
    "utf-32-le": "UTF-32LE",
    "utf-32-be": "UTF-32BE",
    "utf-16-le": "UTF-16LE",
    "utf-16-be": "UTF-16BE",
}
# The control characters a text file can plausibly hold: tab, LF, VT, FF, CR, and
# ESC for captured terminal colour codes. Any other C0 or C1 control, U+0000
# included, means the decoded bytes are not text.
_TEXT_CONTROLS = frozenset("\t\n\x0b\x0c\r\x1b")
# The same rule at the byte level, for the stripe reading below. Derived from
# _TEXT_CONTROLS rather than written out a second time, so the two readings of
# "is this text" cannot drift apart.
_TEXT_BYTES = frozenset(range(0x20, 0x7F)) | {ord(c) for c in _TEXT_CONTROLS}

_CODE_UNIT_SIZES = {"utf-32-le": 4, "utf-32-be": 4, "utf-16-le": 2, "utf-16-be": 2}
# Where an ASCII character sits inside one code unit of each encoding. Every
# other byte of that unit is NUL, which is the stripe `_has_ascii_nul_stripe`
# looks for.
_ASCII_BYTE_OFFSETS = {"utf-32-le": 0, "utf-32-be": 3, "utf-16-le": 0, "utf-16-be": 1}
# A stripe reading needs this many code units before it means anything, and this
# share of each stripe to hold. The share is below 1.0 because the shapes the
# stripe exists for are the ones carrying a byte the strict decode rejected; the
# unit floor keeps a few bytes of binary from reading as wide text by accident.
_STRIPE_MIN_UNITS = 16
_STRIPE_SHARE = 0.95
# Below this share of NUL bytes, a blob that is UTF-8 text once its NULs are set
# aside is text holding stray NULs, not wide text. Wide text of ASCII characters
# is half NUL in UTF-16 and three quarters NUL in UTF-32. Measured 2026-12-01 on
# this file's fixtures: the stray-NUL controls hold at most 0.0204 (one NUL in 49
# bytes), the whole-blob wide cases that are UTF-8 text apart from their NULs at
# least 0.4899, and 0.1 is their geometric midpoint, about 4.9 times from each.
# The partly wide cases sit below it, from 0.0260 to 0.0745, so the share cannot
# keep those: `_UTF16_ASCII_RUN` does.
_STRAY_NUL_CEILING = 0.1
# A run of `_STRIPE_MIN_UNITS` UTF-16 code units, each one byte of `_TEXT_BYTES`
# beside a NUL, in either byte order and at any byte offset: that many ASCII
# characters in UTF-16, which a few stray NULs in UTF-8 text never form. Built
# from both constants, so the run and the stripe reading share one idea of text
# and one floor.
_TEXT_BYTE_CLASS = b"[" + b"".join(rb"\x%02x" % byte for byte in sorted(_TEXT_BYTES)) + b"]"
_UTF16_ASCII_RUN = re.compile(
    rb"(?:%b\x00){%d}|(?:\x00%b){%d}"
    % (_TEXT_BYTE_CLASS, _STRIPE_MIN_UNITS, _TEXT_BYTE_CLASS, _STRIPE_MIN_UNITS)
)


def _reads_as_text(text: str) -> bool:
    return not any(
        (ord(c) < 0x20 or 0x7F <= ord(c) <= 0x9F) and c not in _TEXT_CONTROLS for c in text
    )


def _has_ascii_nul_stripe(data: bytes, codec: str) -> bool:
    """True if `data` carries `codec`'s NUL stripe around printable ASCII.

    A strict decode cannot see every wide file. UTF-16 text holding U+0000
    decodes cleanly and `_reads_as_text` then rejects it, which is the right
    answer for a PNG and the wrong one for text a byte-level grep still reads
    past. The byte pattern answers where the decode cannot: an ASCII character
    in a wide encoding sits at one fixed offset of every code unit and leaves
    NUL at each other offset, a shape no compressed or otherwise high-entropy
    binary holds across a whole blob. Measured 2026-11-30 over all 894 tracked
    blobs, the 14 PNGs included: no blob matches.
    """
    unit = _CODE_UNIT_SIZES[codec]
    body = data[: len(data) - len(data) % unit]
    if len(body) < unit * _STRIPE_MIN_UNITS:
        return False
    ascii_offset = _ASCII_BYTE_OFFSETS[codec]
    ascii_stripe = body[ascii_offset::unit]
    nul_stripe = b"".join(body[offset::unit] for offset in range(unit) if offset != ascii_offset)
    nul_share = nul_stripe.count(0) / len(nul_stripe)
    text_share = sum(byte in _TEXT_BYTES for byte in ascii_stripe) / len(ascii_stripe)
    return nul_share >= _STRIPE_SHARE and text_share >= _STRIPE_SHARE


def _is_wide_text(body: bytes, codec: str) -> bool:
    """True if `body` reads as text in `codec`, by either reading.

    The decode runs on `body` truncated to whole code units, because a wide file
    carrying a stray trailing byte is still wide text while a strict decode of
    the whole blob raises UnicodeDecodeError on it: PowerShell 5.1's `>` writes
    the UTF-16LE body and a later Git Bash `echo >>` appends one more line, and
    this repository is worked from both shells. Truncating is a no-op on a blob
    that is already a whole number of code units. The stripe reading then covers
    the wide text no strict decode can reach.
    """
    unit = _CODE_UNIT_SIZES[codec]
    whole_units = body[: len(body) - len(body) % unit]
    if whole_units:
        try:
            text = whole_units.decode(codec)
        except UnicodeDecodeError:
            pass
        else:
            if _reads_as_text(text):
                return True
    return _has_ascii_nul_stripe(body, codec)


def _is_text_with_stray_nuls(data: bytes) -> bool:
    """True if `data` is UTF-8 text holding a few stray NUL bytes.

    The strict decode cannot make this call. Two ASCII bytes pair into one
    UTF-16 code unit between U+0101 and U+7F7F, never a surrogate and never a
    control, so 131 bytes of ASCII and one NUL read as UTF-16 text, and since
    the decode truncates to whole code units, 132 and one NUL do too. Such a
    blob is told apart instead by what it holds besides its NULs, UTF-8 text,
    by how few NULs it holds, and by where they sit: a `_UTF16_ASCII_RUN`,
    `_STRIPE_MIN_UNITS` code units in a row that each hold one byte of ASCII
    text beside a NUL, is wide text whatever surrounds it, so a UTF-8 file
    holding a UTF-16 segment with such a run, and no byte-order mark, is left
    to the readings. Wide text holding non-ASCII characters is still left to
    the readings whenever its bytes fail the UTF-8 decode or decode to control
    characters.

    The cost is wide text that passes all three tests, which the readings named
    before this rule and do not now. Two examples. UTF-16 text whose every byte
    is ASCII text or NUL, such as hiragana from U+3041 to U+307E with one
    newline: byte for byte that is ASCII text holding one NUL, and no reading
    of the bytes alone can tell the two apart. And a UTF-16 segment without a
    byte-order mark inside UTF-8 text that holds no such run: measured
    2026-12-01, a UTF-16LE line of 15 characters, its newline included, before,
    after or between 584-byte runs of ASCII, is named by the readings and set
    aside by this rule, while the same line one character longer is named.
    """
    if data.count(0) >= len(data) * _STRAY_NUL_CEILING:
        return False
    if _UTF16_ASCII_RUN.search(data):
        return False
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return _reads_as_text(text.replace("\x00", ""))


def wide_encoding(data: bytes) -> str | None:
    """Name the UTF-16 or UTF-32 form `data` is text in, or return None.

    With a byte-order mark, the mark names the encoding. Without one, the
    NUL-byte pattern does: UTF-8 never encodes a NUL byte except for U+0000 and
    never holds the bytes FE or FF, so a blob with neither a mark nor a NUL is
    not wide text, and neither is UTF-8 text holding a few stray NULs, which
    `_is_text_with_stray_nuls` sets aside before any reading. Any other blob
    holding a NUL is wide text if `_is_wide_text` accepts it in one of the four
    encodings, by a strict decode into text or by the NUL stripe. UTF-32 is
    tried first, then UTF-16 in the byte order the NULs point to: ASCII in
    UTF-16LE leaves its NULs at odd offsets, and in UTF-16BE at even ones. A
    binary such as a PNG fails every reading - on a decode error, on the U+0000
    or other control characters its decoding holds, or on a stripe its bytes do
    not form.
    """
    for mark, codec in _BYTE_ORDER_MARKS:
        if data.startswith(mark):
            if _is_wide_text(data[len(mark) :], codec):
                return f"{_LABELS[codec]}, byte-order mark"
            return None
    if b"\x00" not in data:
        return None
    if _is_text_with_stray_nuls(data):
        return None
    even_nuls = data[0::2].count(0)
    odd_nuls = data[1::2].count(0)
    utf16 = ("utf-16-be", "utf-16-le") if even_nuls > odd_nuls else ("utf-16-le", "utf-16-be")
    for codec in ("utf-32-le", "utf-32-be", *utf16):
        if _is_wide_text(data, codec):
            return f"{_LABELS[codec]}, no byte-order mark"
    return None


def _git(repo: Path, *args: str, stdin: bytes | None = None) -> bytes:
    env = {key: value for key, value in os.environ.items() if key not in _GIT_DISCOVERY_VARS}
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        input=stdin,
        env=env,
        capture_output=True,
        check=True,
    ).stdout


def _index_blobs(repo: Path) -> list[tuple[str, bytes]]:
    """Every (path, blob bytes) pair in `repo`'s index."""
    entries: list[tuple[bytes, str]] = []
    for record in _git(repo, "ls-files", "-s", "-z").split(b"\x00"):
        if not record:
            continue
        meta, raw_path = record.split(b"\t", 1)
        mode, oid, _stage = meta.split(b" ")
        if mode == b"160000":
            continue
        entries.append((oid, raw_path.decode("utf-8", "surrogateescape")))
    batch = _git(repo, "cat-file", "--batch", stdin=b"".join(oid + b"\n" for oid, _ in entries))
    blobs: list[tuple[str, bytes]] = []
    position = 0
    for oid, path in entries:
        header_end = batch.index(b"\n", position)
        header = batch[position:header_end].split(b" ")
        assert header[:2] == [oid, b"blob"], (
            f"git cat-file did not return the blob for {path}: {header!r}. A partial "
            "clone with missing objects cannot be scanned; fetch the blobs first."
        )
        start = header_end + 1
        end = start + int(header[2])
        blobs.append((path, batch[start:end]))
        position = end + 1
    return blobs


def _wide_encoded_tracked_files(repo: Path) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for path, data in _index_blobs(repo):
        encoding = wide_encoding(data)
        if encoding is not None:
            found.append((path, encoding))
    return found


THIS_FILE = Path(__file__).resolve().relative_to(REPO_ROOT).as_posix()


def test_discovery_is_not_vacuous() -> None:
    """Without this anchor, the live-tree check passes whenever the scan reads nothing."""
    blobs = dict(_index_blobs(REPO_ROOT))
    missing = [p for p in ("pyproject.toml", ".gitattributes", THIS_FILE) if p not in blobs]
    assert not missing, (
        f"the index scan did not return known tracked files {missing}; it returned "
        f"{len(blobs)} path(s), so the live-tree check below would pass vacuously"
    )
    assert b"def test_discovery_is_not_vacuous" in blobs[THIS_FILE], (
        "the blob read for this test file does not hold its own source, so the scan "
        "is not reading the bytes it names"
    )


def test_no_tracked_file_is_utf16_or_utf32_text() -> None:
    found = _wide_encoded_tracked_files(REPO_ROOT)
    listing = "\n".join(f"  {path}: {encoding}" for path, encoding in found)
    assert not found, (
        "tracked file(s) are stored as UTF-16 or UTF-32 text, which the byte-level "
        "path scan in pii_scan.yml reads past:\n"
        f"{listing}\n"
        "Re-encode each as UTF-8 from its blob, in Git Bash or another POSIX shell "
        "(Windows PowerShell 5.1's `>` writes UTF-16LE again), for example\n"
        '  git show :<path> | python -c "import sys; '
        "sys.stdout.buffer.write(sys.stdin.buffer.read().decode('utf-16-le')"
        ".encode('utf-8'))\" > <path>\n"
        "with the codec named above, or `utf-16` / `utf-32` for a file with a "
        "byte-order mark, which also drops the mark. Stop first if the file's sha256 is recorded "
        "anywhere, such as a provenance sidecar or a checksum in a doc: re-encoding "
        "changes it, so the record must change in the same commit."
    )


# The planted text mirrors the carrier this test was written for: an SVG whose
# XML declaration names UTF-8.
_SVG = '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n<svg>\n<g/>\n</svg>\n'


def _png() -> bytes:
    """A valid 1x1 greyscale PNG: real binary, with NUL bytes in its chunk headers."""

    def chunk(kind: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(kind + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)

    header = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"\x00\x7f"))
        + chunk(b"IEND", b"")
    )


def _non_ascii_text() -> str:
    # Built with chr() so no non-ASCII string literal enters this module, which
    # tests/test_encoding_ascii_output.py checks by literal value.
    return "caf" + chr(0xE9) + " " + chr(0x0394) + "G " + chr(0x2192) + " bound\n"


def _utf8_with_non_ascii() -> bytes:
    return _non_ascii_text().encode("utf-8")


# Real binary that DOES decode strictly, so `_reads_as_text` sits on a tested
# path. Every reading is accounted for: UTF-32LE reads 0x0000D800, a surrogate
# code point, and UTF-32BE reads 0x00D80000, past U+10FFFF, so both raise;
# UTF-16LE reads an unpaired D800 and raises; UTF-16BE alone decodes, to U+00D8
# then U+0000, and `_reads_as_text` is the only thing that rejects it. The PNG
# below cannot do this job: it is 67 bytes, an odd count, so before this file
# truncated to whole code units every reading of it failed on the byte count and
# `_reads_as_text` was never called at all - measured, 0 calls. Note the shorter
# b"\x00\x01\x00\x02" does NOT work as a control: it decodes in UTF-32BE to
# U+10002, a perfectly ordinary character, so the guard rightly flags it.
_DECODES_BUT_IS_NOT_TEXT = b"\x00\xd8\x00\x00"

# Binary that DOES carry a clean NUL stripe - every even byte is NUL - but whose
# other stripe is not text, so `_TEXT_BYTES` is the only thing that rejects it.
# It pins the half of `_has_ascii_nul_stripe` that keeps binary out: a mutant
# admitting every byte into _TEXT_BYTES passed the whole file until this control
# was added. The unit mix is what defeats all four decodes: UTF-16LE reads an
# unpaired D800 and raises, UTF-16BE reads U+00D8 then U+0085, a C1 control, and
# both UTF-32 readings land past U+10FFFF. 16 code units, the stripe floor, so
# the stripe runs rather than being skipped for length.
_NUL_STRIPED_BINARY = b"\x00\xd8\x00\x85" * 8

# One stray trailing byte, which is how a wide file reaches a commit with a byte
# count that no strict decode of the whole blob survives: PowerShell 5.1's `>`
# writes the UTF-16LE body, then a Git Bash `echo >>` appends a line.
_ODD_TAIL = b"\x0a"
# Captured terminal colour codes. ESC is a text control, so this reading depends
# on ESC being in _TEXT_CONTROLS, and the ESC bytes are too dense for the stripe
# reading to carry it instead.
_ESCAPE_LOG = "\x1b[31mFAIL\x1b[0m\n\x1b[32mPASS\x1b[0m\n"


WIDE_PLANTS = [
    ("utf16le_no_bom.svg", _SVG.encode("utf-16-le"), "UTF-16LE, no byte-order mark"),
    ("utf16be_bom.svg", b"\xfe\xff" + _SVG.encode("utf-16-be"), "UTF-16BE, byte-order mark"),
    ("utf32le_no_bom.svg", _SVG.encode("utf-32-le"), "UTF-32LE, no byte-order mark"),
]
EXTRA_WIDE_CASES = [
    ("utf16le_bom", b"\xff\xfe" + _SVG.encode("utf-16-le"), "UTF-16LE, byte-order mark"),
    ("utf16be_no_bom", _SVG.encode("utf-16-be"), "UTF-16BE, no byte-order mark"),
    ("utf32be_bom", b"\x00\x00\xfe\xff" + _SVG.encode("utf-32-be"), "UTF-32BE, byte-order mark"),
]
# Wide text whose BYTE COUNT, not whose content, defeats a strict decode of the
# whole blob. Every one of these read as clean until `_is_wide_text` began
# truncating to whole code units.
BYTE_COUNT_WIDE_CASES = [
    (
        "utf16le_bom_odd_tail",
        b"\xff\xfe" + _SVG.encode("utf-16-le") + _ODD_TAIL,
        "UTF-16LE, byte-order mark",
    ),
    (
        "utf16le_no_bom_odd_tail",
        _SVG.encode("utf-16-le") + _ODD_TAIL,
        "UTF-16LE, no byte-order mark",
    ),
    (
        "utf16be_bom_odd_tail",
        b"\xfe\xff" + _SVG.encode("utf-16-be") + _ODD_TAIL,
        "UTF-16BE, byte-order mark",
    ),
    (
        "utf32le_no_bom_odd_tail",
        _SVG.encode("utf-32-le") + _ODD_TAIL,
        "UTF-32LE, no byte-order mark",
    ),
    # Non-ASCII wide text with a stray byte. Both of the stripe reading's shares
    # fail on the high bytes these carry, so the truncated strict decode is the
    # ONLY reading that can see them, and they are what makes the truncation
    # load-bearing: every ASCII-only case above is caught by the stripe as well,
    # so without these two a mutant that drops the truncation survives. Measured
    # - it did survive until these were added.
    (
        "utf16le_non_ascii_odd_tail",
        _non_ascii_text().encode("utf-16-le") + _ODD_TAIL,
        "UTF-16LE, no byte-order mark",
    ),
    (
        "utf32le_non_ascii_odd_tail",
        _non_ascii_text().encode("utf-32-le") + _ODD_TAIL,
        "UTF-32LE, no byte-order mark",
    ),
    # An odd-length UTF-8 prefix shifts the wide body by one byte, so its NULs
    # land on the other parity and the reading names the opposite byte order.
    # The expected label is therefore UTF-16BE for a UTF-16LE body: the file is
    # still a byte-level blind spot, which is what this guard is for, and the
    # remediation command in the failure message is the part the exact label
    # matters to. Recorded here rather than smoothed over.
    ("utf8_prefix_then_utf16le", b"abc" + _SVG.encode("utf-16-le"), "UTF-16BE, no byte-order mark"),
]
# Wide text the control-character rule has an opinion about: U+0000 decodes
# cleanly and `_reads_as_text` rejects it, so only the stripe reading sees that
# one, while the ESC case is seen only BY `_reads_as_text` accepting ESC.
TEXT_RULE_WIDE_CASES = [
    (
        "utf16le_holding_nul",
        ("a" + chr(0x00) + "b" + _SVG).encode("utf-16-le"),
        "UTF-16LE, no byte-order mark",
    ),
    ("utf16le_with_escapes", _ESCAPE_LOG.encode("utf-16-le"), "UTF-16LE, no byte-order mark"),
]


def _non_latin_and_spaces(first: int) -> str:
    # Eight consecutive characters from one non-Latin block, then a space, six
    # times over, so the spaces are the only ASCII and NUL is one byte in 18.
    return ("".join(chr(first + offset) for offset in range(8)) + " ") * 6


# Wide text whose NULs fall below `_STRAY_NUL_CEILING`, which the stray-NUL rule
# must leave to the readings. Each pins one half of that rule. The CJK bytes
# (U+6587 onward, so each character's low byte is 0x87 to 0x8E) fail a strict
# UTF-8 decode and hold no control byte but NUL, so only the decode's
# strictness keeps them. The Cyrillic bytes are all below 0x80 and decode as
# UTF-8, to U+0004 among others, so only the control-character half keeps them.
SPARSE_NUL_WIDE_CASES = [
    (
        "utf16le_cjk",
        _non_latin_and_spaces(0x6587).encode("utf-16-le"),
        "UTF-16LE, no byte-order mark",
    ),
    (
        "utf16le_cyrillic",
        _non_latin_and_spaces(0x0430).encode("utf-16-le"),
        "UTF-16LE, no byte-order mark",
    ),
]
# Wide text that is only PART of a blob: a UTF-16 segment without a byte-order
# mark before or after UTF-8 text. Each is under `_STRAY_NUL_CEILING` and is
# UTF-8 text once its NULs are removed, so the stray-NUL rule would set it
# aside, while pii_scan.yml's byte grep still reads past the segment. The run of
# `_STRIPE_MIN_UNITS` UTF-16 code units of ASCII is what keeps each one, and the
# last two segments are exactly that long, one per byte order. The UTF-16BE one
# opens its blob, so it holds only 15 units of the little-endian shape and pins
# the run's big-endian half: after a text byte, such as a head's final newline,
# it would hold 16 of each. Measured 2026-12-01: all six read as clean before
# that run was checked. The odd-length head moves the segment onto the other
# parity, which names the opposite byte order, as `utf8_prefix_then_utf16le`
# does.
_WIDE_LINE = "this line is UTF-16LE text with no byte-order mark\n"
_SHORTEST_KEPT_LINE = "w" * (_STRIPE_MIN_UNITS - 1) + "\n"
_TEXT_HEAD = (_SVG * 8).encode("ascii")
PARTLY_WIDE_CASES = [
    (
        "utf8_head_then_utf16le_line",
        _TEXT_HEAD + _WIDE_LINE.encode("utf-16-le"),
        "UTF-16LE, no byte-order mark",
    ),
    (
        "odd_utf8_head_then_utf16le_line",
        _TEXT_HEAD[:-1] + _WIDE_LINE.encode("utf-16-le"),
        "UTF-16BE, no byte-order mark",
    ),
    (
        "utf16le_line_then_appended_ascii",
        _WIDE_LINE.encode("utf-16-le") + _TEXT_HEAD,
        "UTF-16LE, no byte-order mark",
    ),
    (
        "non_ascii_utf8_head_then_utf16le_line",
        (_non_ascii_text() * 30).encode("utf-8") + _WIDE_LINE.encode("utf-16-le"),
        "UTF-16LE, no byte-order mark",
    ),
    (
        "utf8_head_then_shortest_kept_utf16le_line",
        _TEXT_HEAD + _SHORTEST_KEPT_LINE.encode("utf-16-le"),
        "UTF-16LE, no byte-order mark",
    ),
    (
        "shortest_kept_utf16be_line_then_appended_ascii",
        _SHORTEST_KEPT_LINE.encode("utf-16-be") + _TEXT_HEAD,
        "UTF-16BE, no byte-order mark",
    ),
]
ALL_WIDE_CASES = (
    WIDE_PLANTS
    + EXTRA_WIDE_CASES
    + BYTE_COUNT_WIDE_CASES
    + TEXT_RULE_WIDE_CASES
    + SPARSE_NUL_WIDE_CASES
    + PARTLY_WIDE_CASES
)
# Ordinary text holding one stray NUL, at an odd and an even byte count, with the
# NUL at the end and mid-text. A truncated strict decode names every one of them
# UTF-16: two ASCII bytes pair into one code unit between U+0101 and U+7F7F,
# never a surrogate and never a control. Measured 2026-12-01: without
# `_is_text_with_stray_nuls` all five read as UTF-16, and before the decode
# truncated to whole code units the two even ones already read as UTF-16LE and
# the three odd ones as clean.
_PLAIN_ASCII = (_SVG * 2).encode("ascii")
STRAY_NUL_CONTROLS = [
    ("stray_nul_end_odd.txt", _PLAIN_ASCII[:132] + b"\x00"),
    ("stray_nul_mid_odd.txt", _PLAIN_ASCII[:66] + b"\x00" + _PLAIN_ASCII[66:132]),
    ("stray_nul_end_even.txt", _PLAIN_ASCII[:131] + b"\x00"),
    ("stray_nul_mid_even.txt", _PLAIN_ASCII[:65] + b"\x00" + _PLAIN_ASCII[65:131]),
    ("stray_nul_utf8_odd.txt", (_non_ascii_text() * 2 + "8 bytes\n").encode("utf-8") + b"\x00"),
]
CONTROLS = [
    ("ascii.svg", _SVG.encode("ascii")),
    ("utf8_non_ascii.txt", _utf8_with_non_ascii()),
    ("image.png", _png()),
    ("decodes_but_is_not_text.bin", _DECODES_BUT_IS_NOT_TEXT),
    ("nul_striped_binary.bin", _NUL_STRIPED_BINARY),
    *STRAY_NUL_CONTROLS,
]


@pytest.mark.parametrize(
    ("name", "data", "expected"),
    ALL_WIDE_CASES,
    ids=[case[0] for case in ALL_WIDE_CASES],
)
def test_wide_encodings_are_detected(name: str, data: bytes, expected: str) -> None:
    assert wide_encoding(data) == expected, name


@pytest.mark.parametrize(("name", "data"), CONTROLS, ids=[case[0] for case in CONTROLS])
def test_utf8_and_binary_controls_are_not_flagged(name: str, data: bytes) -> None:
    if name.endswith((".png", ".bin")):
        # Otherwise a binary control would stop at the NUL check and never reach
        # the readings it exists to exercise.
        assert b"\x00" in data
    assert wide_encoding(data) is None


def test_the_control_character_rule_decides_the_decodable_binary_control(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`_reads_as_text` must be REACHED and DECISIVE, not merely present.

    Three mutations of that rule - always returning True, admitting U+0000, and
    dropping ESC - all left the suite green while the only binary control was
    the 67-byte PNG, because an odd byte count failed every decode before the
    rule was ever called. This test pins the rule onto the decided path: the
    control is clean, and it stops being clean the moment the rule is loosened.
    """
    assert wide_encoding(_DECODES_BUT_IS_NOT_TEXT) is None
    monkeypatch.setattr(sys.modules[__name__], "_reads_as_text", lambda text: True)
    assert wide_encoding(_DECODES_BUT_IS_NOT_TEXT) is not None, (
        "a binary control that decodes strictly is no longer rejected BY the "
        "control-character rule, so that rule is untested dead weight again: it is "
        "either unreachable, or something upstream of it now rejects this blob"
    )


@pytest.mark.parametrize(
    ("name", "data"), STRAY_NUL_CONTROLS, ids=[case[0] for case in STRAY_NUL_CONTROLS]
)
def test_the_stray_nul_rule_decides_the_stray_nul_controls(
    name: str, data: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`_is_text_with_stray_nuls` must be what clears these controls.

    Each holds exactly one NUL, so it gets past the NUL check, and each is
    named as wide text by the readings the moment that rule is switched off.
    """
    assert data.count(0) == 1, name
    assert wide_encoding(data) is None, name
    monkeypatch.setattr(sys.modules[__name__], "_is_text_with_stray_nuls", lambda data: False)
    assert wide_encoding(data) is not None, (
        f"{name} no longer reads as wide text even without the stray-NUL rule, so "
        "it no longer tests that rule"
    )


def test_scan_flags_exactly_the_planted_wide_files_in_a_throwaway_repo(tmp_path: Path) -> None:
    """End to end through `git ls-files` and `git cat-file`, as the live-tree check runs."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "core.autocrlf", "false")
    nested = repo / "docs" / "pipeline"
    nested.mkdir(parents=True)
    names = []
    for name, data, _expected in ALL_WIDE_CASES:
        (nested / name).write_bytes(data)
        names.append(f"docs/pipeline/{name}")
    for name, data in CONTROLS:
        (repo / name).write_bytes(data)
        names.append(name)
    assert _wide_encoded_tracked_files(repo) == [], "nothing is staged yet"
    _git(repo, "add", "--", *names)
    assert sorted(_wide_encoded_tracked_files(repo)) == sorted(
        (f"docs/pipeline/{name}", expected) for name, _data, expected in ALL_WIDE_CASES
    )
