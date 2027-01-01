"""Measured fold-spanning for every tracked out-of-fold prediction frame.

SESTRAV's recurring defect class is an out-of-fold (OOF) frame whose splitter
provenance is asserted in prose and measured nowhere. Register row D15
(`docs/claims_register.md`) established the underlying leak: every
feature_mode=31 feature is a pure function of the peptide string, while the v5
corpus is deduplicated on (peptide, hla_allele) rather than on peptide alone,
so two rows sharing a peptide are feature-identical. A splitter that
stratifies but does not GROUP by peptide therefore puts feature-identical rows
on both sides of a fold boundary, and the resulting OOF score is a
memorization estimate presented as a generalization estimate.

`src/ml_utils.py::PeptideGroupedKFold` makes the peptide string itself the fold
group ("every row carrying a given peptide lands in exactly one fold"), so one
count settles the question for a finished artifact: how many peptides appear
under more than one `fold` value. This module pins that count, plus the row
and peptide totals it is computed against, for every tracked OOF frame.

WHAT THE PINNED NUMBERS MEAN
----------------------------
They are the CURRENT MEASURED TRUTH of the committed artifacts, not a target.
Five of the ten fold-bearing frames measure NON-ZERO and are pinned non-zero
on purpose. Pinning zero everywhere would be a wish rather than a measurement:
the test would be red the day it was written and would carry no information
about which frames are actually grouped. A change to any number here means a
tracked artifact was regenerated or replaced, and every document that cites
that artifact has to be re-checked BEFORE the number in this table is moved.

Two frames carry no `fold` column at all. Their spanning count is not zero, it
is UNDETERMINABLE, and that distinction is pinned as `None` rather than
flattened to 0: a frame that cannot answer the question must never be read as
a frame that answered it cleanly. No frame in the set carries a `splitter`
provenance column either. `src/train_gnn.py` defines one (SPLITTER_COLUMN,
with a comment arguing that per-row provenance survives concatenation and
filtering where a sidecar does not), but the two tracked GNN frames are v4-era
artifacts written before it, and the production RF writer emits no such column
at all. That absence is why the measurement has to be taken off the rows
instead of read off a marker, and it is pinned here as well.

THE CONFLICT THIS MEASUREMENT CAME FROM
---------------------------------------
Through commit 01118ca, the OOF predictions bullet in `docs/model_evaluation_summary.md` read
"OOF predictions: `models/rf_oof_predictions.csv`,
`models/rf_oof_predictions_mode31.csv`" under a section headed
"5-fold peptide-grouped OOF (re-baselined 2026-08-10, closing
`docs/claims_register.md` D15)". Those two frames measure 6,462 of 16,344
peptides spanning more than one fold. The grouped re-baseline is in the
`models/v5/` siblings, which measure 0 on the same row and peptide totals.
One of the ungrouped pair is also the only OOF input
`src/prepare_external_validation_inputs.py` will accept, by a hardcoded path.

That citation has since been corrected in the working tree to name the
`models/v5/` frames and to label the legacy pair "NOT peptide-grouped". The
durable gate is therefore not a pin on the old wording but the invariant the
old wording broke, which
`test_no_line_cites_an_ungrouped_oof_frame_without_disclosing_it` enforces: a
measurably ungrouped frame may be named in that document, but never on a line
that does not say so. The pre-correction line fails it; the corrected line
passes.

COST
----
The whole table is a two-column scan with the stdlib `csv` reader: about
0.15 s for the 232,483 rows across the twelve files. Nothing here imports
pandas, scikit-learn or any model library, so the gate runs in any clone.
"""

from __future__ import annotations

import csv
import hashlib
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

PEPTIDE_COLUMN = "peptide"
FOLD_COLUMN = "fold"
SPLITTER_COLUMN = "splitter"

#: The fold labels every fold-bearing tracked frame actually uses.
FIVE_FOLDS = ("1", "2", "3", "4", "5")

#: No fold labels at all, for the frames with no `fold` column.
NO_FOLDS: tuple[str, ...] = ()

EVALUATION_SUMMARY = REPO_ROOT / "docs" / "model_evaluation_summary.md"


class Measurement(NamedTuple):
    """What a single pass over one OOF frame can establish."""

    rows: int
    distinct_peptides: int
    has_fold_column: bool
    peptides_spanning_folds: int | None
    fold_values: tuple[str, ...]


class Frame(NamedTuple):
    """One row of the pinned table."""

    relative_path: str
    rows: int
    distinct_peptides: int
    peptides_spanning_folds: int | None
    fold_values: tuple[str, ...]


# ---------------------------------------------------------------------------
# The pinned table - measured 2027-01-01 against the committed artifacts.
# Sorted by path so it can be compared against `git ls-files` as a set.
# ---------------------------------------------------------------------------

TRACKED_OOF_FRAMES: tuple[Frame, ...] = (
    # Allele-aware track. Never regenerated after the 2026-08-10 grouped
    # re-baseline (D36 records that its OOF "still reflects the
    # pre-remediation splitter it always had"); the measurement agrees.
    Frame("models/allele_aware/rf_oof_predictions.csv", 4567, 4169, 297, FIVE_FOLDS),
    Frame("models/allele_aware/rf_oof_predictions_mode166.csv", 4567, 4169, 297, FIVE_FOLDS),
    # One row per peptide, so grouped and ungrouped are indistinguishable here:
    # 0 is the only value this frame COULD take, and is weak evidence of
    # grouping. Pinned anyway, because a regeneration that introduced repeats
    # would make the number meaningful and this table would then catch it.
    Frame("models/ann_oof_predictions.csv", 704, 704, 0, FIVE_FOLDS),
    # No `fold` column: spanning is undeterminable, NOT zero.
    Frame("models/gnn_oof_predictions.csv", 14637, 11779, None, NO_FOLDS),
    Frame("models/gnn_oof_predictions_mean.csv", 14637, 11779, None, NO_FOLDS),
    # The pair cited by docs/model_evaluation_summary.md under a
    # "5-fold peptide-grouped OOF" heading. Byte-identical to each other and
    # measurably UNGROUPED. See the module docstring.
    Frame("models/rf_oof_predictions.csv", 35555, 16344, 6462, FIVE_FOLDS),
    Frame("models/rf_oof_predictions_mode31.csv", 35555, 16344, 6462, FIVE_FOLDS),
    # Mode-35 ablation arm, also never regenerated.
    Frame("models/rf_oof_predictions_mode35.csv", 14637, 11779, 1312, FIVE_FOLDS),
    # The 2026-08-10 grouped re-baseline. These are the frames whose 0 the
    # published v5 metrics actually depend on.
    Frame("models/v5/rf_oof_predictions.csv", 35555, 16344, 0, FIVE_FOLDS),
    Frame("models/v5/rf_oof_predictions_mode10.csv", 35555, 16344, 0, FIVE_FOLDS),
    Frame("models/v5/rf_oof_predictions_mode31.csv", 35555, 16344, 0, FIVE_FOLDS),
    # Tier A. One row per peptide, same caveat as the ANN frame above.
    Frame("results/h2_tier_a_oof_scores.csv", 959, 959, 0, FIVE_FOLDS),
)

#: The frame whose pinned 0 the published v5 metrics rest on. Used as the
#: mutation subject so the mutation check exercises the number that matters.
CANONICAL_GROUPED_FRAME = "models/v5/rf_oof_predictions_mode31.csv"

#: A frame that already measures non-zero, used for the downward mutation.
CANONICAL_SPANNING_FRAME = "models/allele_aware/rf_oof_predictions.csv"

#: A small frame, used where the mutation does not need a large one.
SMALL_FRAME = "results/h2_tier_a_oof_scores.csv"


def frame_by_path(relative_path: str) -> Frame:
    """The pinned row for ``relative_path``."""
    for frame in TRACKED_OOF_FRAMES:
        if frame.relative_path == relative_path:
            return frame
    raise KeyError(f"{relative_path} is not in TRACKED_OOF_FRAMES")


# ---------------------------------------------------------------------------
# The measurement itself
# ---------------------------------------------------------------------------


def measure_fold_spanning(path: Path) -> Measurement:
    """Count peptides that appear under more than one ``fold`` value.

    Reads the `peptide` and `fold` columns only, with the stdlib csv reader, in
    a single streaming pass. The file is opened read-only and is never
    rewritten; ``test_measuring_rewrites_no_artifact_byte`` pins that.

    A frame with no `fold` column returns ``peptides_spanning_folds=None``,
    because the question is unanswerable on it rather than answered with zero.
    """
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        if PEPTIDE_COLUMN not in header:
            raise ValueError(f"{path} has no '{PEPTIDE_COLUMN}' column; header is {header}")
        peptide_at = header.index(PEPTIDE_COLUMN)
        fold_at = header.index(FOLD_COLUMN) if FOLD_COLUMN in header else None

        folds_by_peptide: dict[str, set[str]] = defaultdict(set)
        rows = 0
        for row in reader:
            rows += 1
            folds = folds_by_peptide[row[peptide_at]]
            if fold_at is not None:
                folds.add(row[fold_at])

    spanning: int | None = None
    if fold_at is not None:
        spanning = sum(1 for folds in folds_by_peptide.values() if len(folds) > 1)
    observed = tuple(sorted({value for folds in folds_by_peptide.values() for value in folds}))
    return Measurement(
        rows=rows,
        distinct_peptides=len(folds_by_peptide),
        has_fold_column=fold_at is not None,
        peptides_spanning_folds=spanning,
        fold_values=observed,
    )


def header_of(path: Path) -> list[str]:
    """The column names of a CSV, read without loading its rows."""
    with path.open(newline="", encoding="utf-8") as handle:
        return next(csv.reader(handle))


# ---------------------------------------------------------------------------
# The table-driven gate
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frame", TRACKED_OOF_FRAMES, ids=[frame.relative_path for frame in TRACKED_OOF_FRAMES]
)
def test_measured_fold_spanning_matches_the_pinned_table(frame: Frame) -> None:
    """Every tracked OOF frame measures exactly what this table says it does.

    A failure here is not a bug in the test. It means a tracked artifact
    changed. Re-check every document that cites the artifact against the NEW
    measurement, then move the number.
    """
    measured = measure_fold_spanning(REPO_ROOT / frame.relative_path)

    assert measured.rows == frame.rows
    assert measured.distinct_peptides == frame.distinct_peptides
    assert measured.has_fold_column is (frame.peptides_spanning_folds is not None)
    assert measured.fold_values == frame.fold_values
    assert measured.peptides_spanning_folds == frame.peptides_spanning_folds, (
        f"{frame.relative_path}: measured {measured.peptides_spanning_folds} peptides spanning "
        f"more than one fold, table pins {frame.peptides_spanning_folds}. The artifact changed; "
        "re-check its citations before editing this table."
    )


def test_no_tracked_oof_frame_carries_a_splitter_provenance_column() -> None:
    """Grouped and ungrouped frames are indistinguishable by inspection.

    This is the structural reason the measurement above has to exist. If a
    regeneration ever does stamp `splitter` onto the rows, this test fails and
    the gate can then be strengthened to cross-check the marker against the
    measured value rather than replacing the measurement with the marker.
    """
    stamped = [
        frame.relative_path
        for frame in TRACKED_OOF_FRAMES
        if SPLITTER_COLUMN in header_of(REPO_ROOT / frame.relative_path)
    ]
    assert stamped == [], (
        f"{stamped} now carry a '{SPLITTER_COLUMN}' column. Cross-check the stamped value "
        "against the measured spanning count before trusting it."
    )


def test_exactly_two_tracked_oof_frames_cannot_be_measured_at_all() -> None:
    """The undeterminable frames are enumerated, not silently skipped."""
    undeterminable = [
        frame.relative_path
        for frame in TRACKED_OOF_FRAMES
        if frame.peptides_spanning_folds is None
    ]
    assert undeterminable == [
        "models/gnn_oof_predictions.csv",
        "models/gnn_oof_predictions_mean.csv",
    ]
    for relative_path in undeterminable:
        assert FOLD_COLUMN not in header_of(REPO_ROOT / relative_path)


def test_the_table_covers_twelve_frames() -> None:
    """The count is pinned separately from the contents.

    A frame deleted from both the tree and the table would otherwise leave
    every other test green.
    """
    assert len(TRACKED_OOF_FRAMES) == 12
    assert len({frame.relative_path for frame in TRACKED_OOF_FRAMES}) == 12
    # The row total this module's docstring quotes as its cost basis.
    assert sum(frame.rows for frame in TRACKED_OOF_FRAMES) == 232483


# ---------------------------------------------------------------------------
# Completeness against the index, so a new frame cannot ship unmeasured
# ---------------------------------------------------------------------------


def _inside_git_work_tree() -> bool:
    """True only if `git ls-files` here can report what is tracked.

    In a `git archive` export or a source tarball there is no index, so the
    completeness check cannot be run; it says so instead of failing for a
    reason unrelated to the frames.
    """
    out = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return out.returncode == 0 and out.stdout.strip() == "true"


live = pytest.mark.skipif(
    not _inside_git_work_tree(),
    reason="not inside a git work tree, so `git ls-files` cannot report what is tracked",
)


@live
def test_the_table_names_every_tracked_oof_frame() -> None:
    """Enumerated from the index, not from a glob of the working tree.

    A glob would pick up build outputs under `models/local/`; the question is
    which frames are PUBLISHED, which only the index can answer.
    """
    out = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "--", "*oof*.csv"],
        capture_output=True,
        text=True,
        check=True,
    )
    tracked = sorted(name for name in out.stdout.split("\0") if name)
    assert tracked, "git ls-files found no OOF frames, so this test would pass vacuously"
    assert tracked == sorted(frame.relative_path for frame in TRACKED_OOF_FRAMES), (
        "The set of tracked OOF frames changed. Measure the new or removed frame with "
        "measure_fold_spanning and add or drop its pinned row."
    )


# ---------------------------------------------------------------------------
# Prose versus measurement
# ---------------------------------------------------------------------------

#: Phrases that disclose, on the citing line itself, that a frame is not
#: peptide-grouped. Matched case-insensitively.
UNGROUPED_DISCLOSURES = (
    "not peptide-grouped",
    "ungrouped",
    "span fold boundaries",
    "spanning fold boundaries",
    "peptides span",
)

#: Relative paths of frames that measure at least one spanning peptide.
MEASURABLY_UNGROUPED = tuple(
    frame.relative_path
    for frame in TRACKED_OOF_FRAMES
    if frame.peptides_spanning_folds not in (None, 0)
)


_ALL_PATHS = frozenset(frame.relative_path for frame in TRACKED_OOF_FRAMES)


def _cited_oof_frames(line: str) -> list[str]:
    """Tracked OOF frames named by exact backticked path on one line.

    A glob such as `models/rf_oof_predictions*.csv` is deliberately NOT
    matched. It names no single artifact, so no splitter claim can attach to
    it; the tracked-artifacts bullet in `docs/model_evaluation_summary.md` uses exactly that form to say
    which files are tracked, which is not a grouping claim.
    """
    return [path for path in re.findall(r"`([^`]+\.csv)`", line) if path in _ALL_PATHS]


def test_measurably_ungrouped_frames_are_enumerated() -> None:
    """Fixes the population the disclosure rule below applies to."""
    assert MEASURABLY_UNGROUPED == (
        "models/allele_aware/rf_oof_predictions.csv",
        "models/allele_aware/rf_oof_predictions_mode166.csv",
        "models/rf_oof_predictions.csv",
        "models/rf_oof_predictions_mode31.csv",
        "models/rf_oof_predictions_mode35.csv",
    )


def test_no_line_cites_an_ungrouped_oof_frame_without_disclosing_it() -> None:
    """The invariant the D15-era citation broke.

    Through commit 01118ca, the OOF predictions bullet in `docs/model_evaluation_summary.md` read
    "OOF predictions: `models/rf_oof_predictions.csv`,
    `models/rf_oof_predictions_mode31.csv`" with no qualifier, inside a section
    headed "5-fold peptide-grouped OOF". Both frames measure 6,462 spanning
    peptides. The line carried no disclosure, so this gate would have failed
    on it.

    The rule is deliberately weaker than "never cite an ungrouped frame": the
    legacy pair has to stay citable, because
    `src/prepare_external_validation_inputs.py` reads one of them and nothing
    else, and a document that cannot mention it cannot explain that. What the
    rule forbids is citing one SILENTLY.

    Scoped to the exact backticked path, per-line, so a disclosure three
    paragraphs away does not clear a bare citation.
    """
    text = EVALUATION_SUMMARY.read_text(encoding="utf-8")
    undisclosed: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        cited = [path for path in _cited_oof_frames(line) if path in MEASURABLY_UNGROUPED]
        if not cited:
            continue
        lowered = line.lower()
        if any(phrase in lowered for phrase in UNGROUPED_DISCLOSURES):
            continue
        undisclosed.extend((number, path) for path in cited)

    assert undisclosed == [], (
        f"{EVALUATION_SUMMARY.name} cites measurably ungrouped OOF frames with no disclosure "
        f"on the citing line: {undisclosed}. Either name the grouped models/v5/ sibling or "
        "say on that line that the frame is not peptide-grouped."
    )


def test_the_disclosure_rule_rejects_the_pre_correction_citation() -> None:
    """Negative control. Without it the rule above could pass vacuously.

    This is the literal text of the OOF predictions bullet in `docs/model_evaluation_summary.md` at commit
    01118ca, which named the ungrouped pair as the v5 canonical OOF source with
    no qualifier.
    """
    pre_correction = (
        "> OOF predictions: `models/rf_oof_predictions.csv`, "
        "`models/rf_oof_predictions_mode31.csv`"
    )
    cited = [path for path in _cited_oof_frames(pre_correction) if path in MEASURABLY_UNGROUPED]
    assert cited == [
        "models/rf_oof_predictions.csv",
        "models/rf_oof_predictions_mode31.csv",
    ]
    lowered = pre_correction.lower()
    assert not any(phrase in lowered for phrase in UNGROUPED_DISCLOSURES)


def test_the_grouped_sibling_of_the_legacy_pair_measures_zero() -> None:
    """The contrast is the evidence: same corpus, same row and peptide counts.

    Without this, a reader could put the 6,462 down to a corpus property
    rather than to the splitter.
    """
    legacy = frame_by_path("models/rf_oof_predictions_mode31.csv")
    grouped = frame_by_path("models/v5/rf_oof_predictions_mode31.csv")

    assert (legacy.rows, legacy.distinct_peptides) == (grouped.rows, grouped.distinct_peptides)
    assert legacy.peptides_spanning_folds == 6462
    assert grouped.peptides_spanning_folds == 0


# ---------------------------------------------------------------------------
# Mutation verification - the checker must MOVE when the data moves
# ---------------------------------------------------------------------------


def _read_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        return next(reader), list(reader)


def _write_rows(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def test_an_unmutated_copy_reproduces_the_pinned_measurement(tmp_path: Path) -> None:
    """Negative control for the mutation tests below.

    If the copy-and-rewrite path changed the measurement on its own, every
    mutation result would be worthless.
    """
    frame = frame_by_path(CANONICAL_GROUPED_FRAME)
    header, rows = _read_rows(REPO_ROOT / frame.relative_path)
    copy = tmp_path / "unmutated.csv"
    _write_rows(copy, header, rows)

    measured = measure_fold_spanning(copy)
    assert measured.rows == frame.rows
    assert measured.distinct_peptides == frame.distinct_peptides
    assert measured.peptides_spanning_folds == frame.peptides_spanning_folds == 0


def test_moving_one_row_across_a_fold_boundary_is_detected(tmp_path: Path) -> None:
    """0 -> 1 on the frame whose pinned 0 the published v5 metrics rest on."""
    frame = frame_by_path(CANONICAL_GROUPED_FRAME)
    header, rows = _read_rows(REPO_ROOT / frame.relative_path)
    peptide_at = header.index(PEPTIDE_COLUMN)
    fold_at = header.index(FOLD_COLUMN)

    rows_by_peptide: dict[str, list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        rows_by_peptide[row[peptide_at]].append(i)
    repeated = next(
        peptide for peptide, indices in rows_by_peptide.items() if len(indices) > 1
    )
    target = rows_by_peptide[repeated][0]
    original_fold = rows[target][fold_at]
    rows[target][fold_at] = next(f for f in FIVE_FOLDS if f != original_fold)

    mutated = tmp_path / "one_row_refolded.csv"
    _write_rows(mutated, header, rows)

    measured = measure_fold_spanning(mutated)
    assert measured.peptides_spanning_folds == 1
    # The mutation moved a row, it did not add or remove one.
    assert measured.rows == frame.rows
    assert measured.distinct_peptides == frame.distinct_peptides


def test_collapsing_one_spanning_peptide_is_detected(tmp_path: Path) -> None:
    """297 -> 296, the other direction, on a frame that already measures high.

    A checker that only ever counted up would pass the test above while being
    blind to a repair.
    """
    frame = frame_by_path(CANONICAL_SPANNING_FRAME)
    header, rows = _read_rows(REPO_ROOT / frame.relative_path)
    peptide_at = header.index(PEPTIDE_COLUMN)
    fold_at = header.index(FOLD_COLUMN)

    folds_by_peptide: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        folds_by_peptide[row[peptide_at]].add(row[fold_at])
    spanning = next(
        peptide for peptide, folds in folds_by_peptide.items() if len(folds) > 1
    )
    keep = sorted(folds_by_peptide[spanning])[0]
    for row in rows:
        if row[peptide_at] == spanning:
            row[fold_at] = keep

    mutated = tmp_path / "one_peptide_collapsed.csv"
    _write_rows(mutated, header, rows)

    measured = measure_fold_spanning(mutated)
    assert frame.peptides_spanning_folds == 297
    assert measured.peptides_spanning_folds == 296
    assert measured.rows == frame.rows
    assert measured.distinct_peptides == frame.distinct_peptides


def test_dropping_the_fold_column_makes_the_measurement_undeterminable(
    tmp_path: Path,
) -> None:
    """Not 0. The two GNN frames are in exactly this state."""
    frame = frame_by_path(SMALL_FRAME)
    header, rows = _read_rows(REPO_ROOT / frame.relative_path)
    fold_at = header.index(FOLD_COLUMN)
    stripped_header = [c for i, c in enumerate(header) if i != fold_at]
    stripped_rows = [[v for i, v in enumerate(row) if i != fold_at] for row in rows]

    mutated = tmp_path / "no_fold_column.csv"
    _write_rows(mutated, stripped_header, stripped_rows)

    measured = measure_fold_spanning(mutated)
    assert measured.has_fold_column is False
    assert measured.peptides_spanning_folds is None
    assert measured.fold_values == NO_FOLDS
    assert measured.rows == frame.rows


def test_a_frame_without_a_peptide_column_is_refused_not_scored(tmp_path: Path) -> None:
    """Silence on a missing key column is how this defect class survives."""
    mutated = tmp_path / "no_peptide_column.csv"
    _write_rows(mutated, ["fold", "score"], [["1", "0.5"], ["2", "0.6"]])

    with pytest.raises(ValueError, match="has no 'peptide' column"):
        measure_fold_spanning(mutated)


# ---------------------------------------------------------------------------
# The gate must not touch the artifacts it reads
# ---------------------------------------------------------------------------


def test_measuring_rewrites_no_artifact_byte() -> None:
    """Hash all twelve frames, measure all twelve, hash again."""
    paths = [REPO_ROOT / frame.relative_path for frame in TRACKED_OOF_FRAMES]
    before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}

    for path in paths:
        measure_fold_spanning(path)

    after = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    assert after == before
