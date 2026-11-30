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
import shutil
import struct
import subprocess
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


def _reads_as_text(text: str) -> bool:
    return not any(
        (ord(c) < 0x20 or 0x7F <= ord(c) <= 0x9F) and c not in _TEXT_CONTROLS for c in text
    )


def wide_encoding(data: bytes) -> str | None:
    """Name the UTF-16 or UTF-32 form `data` is text in, or return None.

    With a byte-order mark, the mark names the encoding. Without one, the
    NUL-byte pattern does: UTF-8 never encodes a NUL byte except for U+0000 and
    never holds the bytes FE or FF, so a blob with neither a mark nor a NUL is
    not wide text. A blob holding a NUL is wide text only if it decodes strictly
    in one of the four encodings into text that `_reads_as_text` accepts. UTF-32
    is tried first, then UTF-16 in the byte order the NULs point to: ASCII in
    UTF-16LE leaves its NULs at odd offsets, and in UTF-16BE at even ones. A
    binary such as a PNG fails every reading, on a decode error or on the U+0000
    or other control characters its decoding holds.
    """
    for mark, codec in _BYTE_ORDER_MARKS:
        if data.startswith(mark):
            try:
                text = data[len(mark) :].decode(codec)
            except UnicodeDecodeError:
                return None
            return f"{_LABELS[codec]}, byte-order mark" if _reads_as_text(text) else None
    if b"\x00" not in data:
        return None
    even_nuls = data[0::2].count(0)
    odd_nuls = data[1::2].count(0)
    utf16 = ("utf-16-be", "utf-16-le") if even_nuls > odd_nuls else ("utf-16-le", "utf-16-be")
    for codec in ("utf-32-le", "utf-32-be", *utf16):
        try:
            text = data.decode(codec)
        except UnicodeDecodeError:
            continue
        if _reads_as_text(text):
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


def _utf8_with_non_ascii() -> bytes:
    # Built with chr() so no non-ASCII string literal enters this module, which
    # tests/test_encoding_ascii_output.py checks by literal value.
    text = "caf" + chr(0xE9) + " " + chr(0x0394) + "G " + chr(0x2192) + " bound\n"
    return text.encode("utf-8")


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
CONTROLS = [
    ("ascii.svg", _SVG.encode("ascii")),
    ("utf8_non_ascii.txt", _utf8_with_non_ascii()),
    ("image.png", _png()),
]


@pytest.mark.parametrize(
    ("name", "data", "expected"),
    WIDE_PLANTS + EXTRA_WIDE_CASES,
    ids=[case[0] for case in WIDE_PLANTS + EXTRA_WIDE_CASES],
)
def test_wide_encodings_are_detected(name: str, data: bytes, expected: str) -> None:
    assert wide_encoding(data) == expected, name


@pytest.mark.parametrize(("name", "data"), CONTROLS, ids=[case[0] for case in CONTROLS])
def test_utf8_and_binary_controls_are_not_flagged(name: str, data: bytes) -> None:
    if name == "image.png":
        # Otherwise the binary control would stop at the NUL check and never
        # reach the decode path it exists to exercise.
        assert b"\x00" in data
    assert wide_encoding(data) is None


def test_scan_flags_exactly_the_planted_wide_files_in_a_throwaway_repo(tmp_path: Path) -> None:
    """End to end through `git ls-files` and `git cat-file`, as the live-tree check runs."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "core.autocrlf", "false")
    nested = repo / "docs" / "pipeline"
    nested.mkdir(parents=True)
    names = []
    for name, data, _expected in WIDE_PLANTS:
        (nested / name).write_bytes(data)
        names.append(f"docs/pipeline/{name}")
    for name, data in CONTROLS:
        (repo / name).write_bytes(data)
        names.append(name)
    assert _wide_encoded_tracked_files(repo) == [], "nothing is staged yet"
    _git(repo, "add", "--", *names)
    assert sorted(_wide_encoded_tracked_files(repo)) == sorted(
        (f"docs/pipeline/{name}", expected) for name, _data, expected in WIDE_PLANTS
    )
