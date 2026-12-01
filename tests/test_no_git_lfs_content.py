"""No tracked content may hide behind Git LFS.

Git LFS commits a small pointer in place of a file, beginning with the line
`version https://git-lfs.github.com/spec/v1`, and keeps the content elsewhere.
A gate that reads the committed blob, such as the diff-based path scan in
`.github/workflows/pii_scan.yml`, then sees only the pointer, so the content
would be published without that gate reading it. Nothing here uses LFS today,
and this test keeps it that way. Measured
2026-11-30 at c7040631: the root `.gitattributes` is the only tracked one, it
has no `filter=lfs` line (its only mention of "lfs" is the word "CRLFs" in a
comment), `git check-attr --cached filter` gives `unspecified` for all 893
tracked files, and no blob starts with the pointer line.

The guard is cheap to trip by accident. On the workstation where this test was
written, git-lfs 3.7.1 is installed and both the system and the global git
configuration set the `filter.lfs` driver. Measured there in a throwaway repo:
staging a `.gitattributes` holding `*.bin filter=lfs` together with a `.bin`
file stored the file's blob as a pointer, with no other step.

Two instruments check the attributes, because each sees what the other cannot:

1. The tracked `.gitattributes` files are read line by line, and any line that
   is not a comment and assigns `filter=lfs` fails. This sees a rule that
   matches no tracked file yet, and a macro definition such as
   `[attr]big filter=lfs`.
2. `git check-attr --cached filter` resolves the attribute for every tracked
   path, as git itself would when staging it. This sees a rule reached through
   a macro (`*.bin big`), which names no `filter=lfs` on its own line.

A third check reads every blob in the index and fails on any that starts with
the pointer line, which catches a pointer whose attribute rule has since been
removed, or one committed by hand.

The plants below are staged rather than committed: every check reads the
index, which is what the next commit records.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None, reason="needs git to read the tracked attributes and blobs"
)

# Stripped although the root conftest.py already does it, so the throwaway repos
# below can never be resolved through the real repository (a hook exports these).
_GIT_DISCOVERY_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")

LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/v1"


def _git(repo: Path, *args: str, stdin: bytes | None = None) -> bytes:
    env = {key: value for key, value in os.environ.items() if key not in _GIT_DISCOVERY_VARS}
    # Only TRACKED attributes are in question, so the system attributes file and
    # a per-user core.attributesFile are switched off. The repository's own
    # info/attributes cannot be switched off this way and is still read.
    env["GIT_ATTR_NOSYSTEM"] = "1"
    return subprocess.run(
        ["git", "-C", str(repo), "-c", f"core.attributesFile={os.devnull}", *args],
        input=stdin,
        env=env,
        capture_output=True,
        check=True,
    ).stdout


def _index_entries(repo: Path) -> list[tuple[bytes, str]]:
    """Every (blob id, path) in `repo`'s index; submodule entries carry no blob."""
    entries: list[tuple[bytes, str]] = []
    for record in _git(repo, "ls-files", "-s", "-z").split(b"\x00"):
        if not record:
            continue
        meta, raw_path = record.split(b"\t", 1)
        mode, oid, _stage = meta.split(b" ")
        if mode != b"160000":
            entries.append((oid, raw_path.decode("utf-8", "surrogateescape")))
    return entries


def _read_blobs(repo: Path, entries: list[tuple[bytes, str]]) -> list[tuple[str, bytes]]:
    batch = _git(repo, "cat-file", "--batch", stdin=b"".join(oid + b"\n" for oid, _ in entries))
    blobs: list[tuple[str, bytes]] = []
    position = 0
    for oid, path in entries:
        header_end = batch.index(b"\n", position)
        header = batch[position:header_end].split(b" ")
        assert header[:2] == [oid, b"blob"], f"git cat-file did not return {path}: {header!r}"
        start = header_end + 1
        end = start + int(header[2])
        blobs.append((path, batch[start:end]))
        position = end + 1
    return blobs


def _tracked_gitattributes(repo: Path) -> list[tuple[str, bytes]]:
    entries = [(oid, path) for oid, path in _index_entries(repo) if _is_gitattributes(path)]
    return _read_blobs(repo, entries)


def _is_gitattributes(path: str) -> bool:
    return path.rsplit("/", 1)[-1] == ".gitattributes"


def lfs_filter_lines(repo: Path) -> list[str]:
    """Instrument 1: lines of tracked `.gitattributes` files that assign `filter=lfs`."""
    found: list[str] = []
    for path, data in _tracked_gitattributes(repo):
        for number, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            fields = line.split()
            # git skips leading blanks, then treats a line opening with # as a
            # comment; the first field is the pattern and the rest are attributes.
            if not fields or fields[0].startswith("#"):
                continue
            if "filter=lfs" in fields[1:]:
                found.append(f"{path} line {number}: {line.strip()}")
    return found


def resolved_filters(repo: Path) -> dict[str, str]:
    """Instrument 2: the `filter` attribute git resolves for every tracked path."""
    paths = _git(repo, "ls-files", "-z")
    fields = _git(repo, "check-attr", "--cached", "--stdin", "-z", "filter", stdin=paths).split(
        b"\x00"
    )
    return {
        fields[i].decode("utf-8", "surrogateescape"): fields[i + 2].decode("utf-8", "replace")
        for i in range(0, len(fields) - 2, 3)
    }


def lfs_filter_paths(repo: Path) -> list[str]:
    return sorted(path for path, value in resolved_filters(repo).items() if value == "lfs")


def lfs_pointer_blobs(repo: Path) -> list[str]:
    """Tracked blobs that start with the LFS pointer line."""
    blobs = _read_blobs(repo, _index_entries(repo))
    return sorted(path for path, data in blobs if data.startswith(LFS_POINTER_PREFIX))


THIS_FILE = Path(__file__).resolve().relative_to(REPO_ROOT).as_posix()


def test_discovery_is_not_vacuous() -> None:
    """Without these anchors, each live-tree check passes whenever it reads nothing."""
    attributes = [path for path, _data in _tracked_gitattributes(REPO_ROOT)]
    assert ".gitattributes" in attributes, (
        f"the root .gitattributes was not read (found {attributes}), so the line check "
        "would pass vacuously"
    )
    tracked = [p for p in _git(REPO_ROOT, "ls-files", "-z").split(b"\x00") if p]
    resolved = resolved_filters(REPO_ROOT)
    assert tracked and len(resolved) == len(tracked), (
        f"git check-attr resolved {len(resolved)} path(s) for {len(tracked)} tracked "
        "file(s), so the resolved-attribute check is not seeing the tree"
    )
    blobs = dict(_read_blobs(REPO_ROOT, _index_entries(REPO_ROOT)))
    assert b"def test_discovery_is_not_vacuous" in blobs.get(THIS_FILE, b""), (
        "the blob scan did not return this test file's own source, so the pointer check "
        "is not reading the index"
    )


def test_no_tracked_gitattributes_line_assigns_filter_lfs() -> None:
    lines = lfs_filter_lines(REPO_ROOT)
    assert not lines, (
        "tracked .gitattributes line(s) route files through Git LFS, whose content no "
        "gate here reads. Commit the content itself, or keep it out of the repository:\n"
        + "\n".join(lines)
    )


def test_git_resolves_no_tracked_path_to_filter_lfs() -> None:
    paths = lfs_filter_paths(REPO_ROOT)
    assert not paths, (
        "git resolves filter=lfs for tracked path(s). Check every tracked "
        ".gitattributes, macros included, and this checkout's .git/info/attributes:\n"
        + "\n".join(paths)
    )


def test_no_tracked_blob_is_an_lfs_pointer() -> None:
    pointers = lfs_pointer_blobs(REPO_ROOT)
    assert not pointers, (
        "tracked blob(s) are Git LFS pointers, so the repository holds no content for "
        "them. Re-add each file's real content:\n" + "\n".join(pointers)
    )


_POINTER = (
    b"version https://git-lfs.github.com/spec/v1\noid sha256:" + b"0" * 64 + b"\nsize 12345\n"
)
_LFS_RULE = "filter=lfs diff=lfs merge=lfs -text"

# Each case: (content files, then .gitattributes files, then the expected
# counts from the line check, the resolved-attribute check and the pointer check).
CASES = {
    # The control carries every near miss: a comment naming "CRLFs", a
    # commented-out LFS rule, other attributes on the same pattern, and the
    # pointer line inside a file rather than at its start.
    "control": (
        {
            "model.bin": b"\x00\x01binary",
            "notes.md": b"An LFS pointer begins:\n" + _POINTER,
        },
        {
            ".gitattributes": "# autocrlf adds CRLFs back\n"
            f"# *.bin {_LFS_RULE}\n"
            "*.bin binary\n"
            "*.md text\n",
        },
        (0, 0, 0),
    ),
    "root_filter_lfs": (
        {"model.bin": b"\x00\x01binary"},
        {".gitattributes": f"*.bin {_LFS_RULE}\n"},
        (1, 1, 0),
    ),
    "nested_filter_lfs": (
        {"assets/art.psd": b"\x00\x02image", "README.md": b"readme\n"},
        {".gitattributes": "*.md text\n", "assets/.gitattributes": f"*.psd {_LFS_RULE}\n"},
        (1, 1, 0),
    ),
    "pointer_in_index": (
        {"weights.pt": _POINTER},
        {".gitattributes": "*.pt binary\n"},
        (0, 0, 1),
    ),
    # The two attribute instruments disagree here, which is why both run: a rule
    # matching no tracked file is visible only to the line check...
    "rule_matching_nothing": (
        {"model.bin": b"\x00\x01binary"},
        {".gitattributes": f"*.zip {_LFS_RULE}\n"},
        (1, 0, 0),
    ),
    # ...and the line check sees only the macro's definition, while git resolves
    # the macro for the file it reaches.
    "macro": (
        {"model.bin": b"\x00\x01binary"},
        {".gitattributes": f"[attr]big {_LFS_RULE}\n*.bin big\n"},
        (1, 1, 0),
    ),
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_controls_and_plants_in_a_throwaway_repo(case: str, tmp_path: Path) -> None:
    files, attributes, expected = CASES[case]
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    # Content is staged BEFORE any .gitattributes exists in the work tree. A
    # machine with git-lfs installed and filter.lfs.required set (the
    # workstation this was written on) would otherwise run the LFS clean filter
    # on `git add` and turn the planted file into a pointer.
    for name, data in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_bytes(data)
    _git(repo, "add", "--", *files)
    for name, text in attributes.items():
        (repo / name).write_bytes(text.encode("ascii"))
    _git(repo, "add", "--", *attributes)
    counts = (
        len(lfs_filter_lines(repo)),
        len(lfs_filter_paths(repo)),
        len(lfs_pointer_blobs(repo)),
    )
    assert counts == expected, (
        f"{case}: line check, resolved check, pointer check gave {counts}, expected {expected}"
    )
