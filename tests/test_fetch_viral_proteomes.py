"""Negative-path tests for the UniProt record guard in scripts/fetch_viral_proteomes.py.

Every record here is a synthetic FASTA string with an invented accession, gene and
taxon. fetch_fasta() is never called, so nothing in this module touches the network.

Each case goes through parse_uniprot_record() and then verify_record(), the order
build_panel_fasta() uses. An axis therefore counts as caught only when the guard reads
the wrong value out of the response text itself and then rejects it.
"""

import itertools
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import fetch_viral_proteomes as fvp  # noqa: E402
from src.artifact_integrity import ArtifactIntegrityError  # noqa: E402

ACCESSION = "SYN001"
ORGANISM = "Synthetic virus (strain Test)"
# The hyphen matters: HIV-1 Pol really is GN=gag-pol, so a gene is not just word characters.
EXPECTED = {"gene": "syn-C", "length": 130, "taxon": "9000001"}
EXPECTED_WITHOUT_GENE = {**EXPECTED, "gene": None}

# One wrong value per axis, used to break any chosen combination of axes.
WRONG = {"accession": "SYN002", "gene": "syn-X", "length": 200, "taxon": "9000002"}


def _fasta(accession=ACCESSION, gene="syn-C", length=130, taxon="9000001", database="sp"):
    """Build a UniProt-style record, wrapped at 60. A gene or taxon of None is omitted."""
    header = f">{database}|{accession}|CORE_SYNTH Synthetic core protein OS={ORGANISM}"
    if taxon is not None:
        header += f" OX={taxon}"
    if gene is not None:
        header += f" GN={gene}"
    header += " PE=1 SV=1"
    residues = ("ACDEFGHIKLMNPQRSTVWY" * (length // 20 + 1))[:length]
    return "\n".join([header, *(residues[i : i + 60] for i in range(0, length, 60))]) + "\n"


def _check(fasta, expected=EXPECTED):
    """Parse a response and verify it against what the panel documents for ACCESSION."""
    return fvp.verify_record(ACCESSION, "SynCore", expected, fvp.parse_uniprot_record(fasta))


def _reported_axes(excinfo):
    """Return the axis name that opens each problem line of the guard's message."""
    return re.findall(r"^  (\w+): ", str(excinfo.value), flags=re.MULTILINE)


# ---------------------------------------------------------------------------
# A correct record
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("database", ["sp", "tr"])
def test_correct_record_parses_to_its_own_fields_and_does_not_raise(database):
    """Both prefixes are live: two of the shipped HCV records are unreviewed (tr) entries."""
    fasta = _fasta(database=database)
    assert fvp.parse_uniprot_record(fasta) == {
        "accession": ACCESSION,
        "gene": "syn-C",
        "taxon": "9000001",
        "organism": ORGANISM,
        "length": 130,
    }
    assert _check(fasta) is None


# ---------------------------------------------------------------------------
# One axis wrong, every other axis right
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("axis", "value", "detail"),
    [
        ("accession", "SYN002", "asked for SYN001, got SYN002"),
        ("accession", "SYN001-2", "asked for SYN001, got SYN001-2"),
        ("gene", "syn-X", "documented GN=syn-C, returned GN=syn-X"),
        ("gene", "syn-C2", "documented GN=syn-C, returned GN=syn-C2"),
        ("gene", "SYN-C", "documented GN=syn-C, returned GN=SYN-C"),
        ("gene", None, "documented GN=syn-C, returned GN=None"),
        ("length", 200, "documented 130 aa, returned 200 aa"),
        ("taxon", "9000002", "documented OX=9000001, returned OX=9000002"),
        ("taxon", "90000011", "documented OX=9000001, returned OX=90000011"),
        ("taxon", None, "documented OX=9000001, returned OX=None"),
    ],
    ids=[
        "accession-different",
        "accession-isoform-suffix",
        "gene-different",
        "gene-longer",
        "gene-other-case",
        "gene-absent",
        "length",
        "taxon-different",
        "taxon-longer",
        "taxon-absent",
    ],
)
def test_single_axis_mismatch_is_caught(axis, value, detail):
    correct = fvp.parse_uniprot_record(_fasta())
    returned = fvp.parse_uniprot_record(_fasta(**{axis: value}))
    # Premise: this axis is the only thing wrong, so no other axis can cause the raise.
    assert {key for key in correct if returned[key] != correct[key]} == {axis}

    with pytest.raises(ArtifactIntegrityError) as excinfo:
        _check(_fasta(**{axis: value}))
    assert _reported_axes(excinfo) == [axis]
    assert detail in str(excinfo.value)


@pytest.mark.parametrize("length", [129, 131], ids=["one-short", "one-long"])
def test_off_by_one_length_is_caught(length):
    with pytest.raises(ArtifactIntegrityError) as excinfo:
        _check(_fasta(length=length))
    assert _reported_axes(excinfo) == ["length"]
    assert f"documented 130 aa, returned {length} aa" in str(excinfo.value)


# ---------------------------------------------------------------------------
# Several axes wrong at once
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "axes",
    [combo for size in (2, 3, 4) for combo in itertools.combinations(WRONG, size)],
    ids="+".join,
)
def test_every_failing_axis_is_reported(axes):
    """The guard names all the failing axes, not just the first one it reaches."""
    with pytest.raises(ArtifactIntegrityError) as excinfo:
        _check(_fasta(**{axis: WRONG[axis] for axis in axes}))
    assert sorted(_reported_axes(excinfo)) == sorted(axes)


# ---------------------------------------------------------------------------
# No GN= field, as in the HCV records
# ---------------------------------------------------------------------------


def test_absent_gene_does_not_raise_when_none_is_expected():
    fasta = _fasta(gene=None)
    assert "GN=" not in fasta
    assert fvp.parse_uniprot_record(fasta)["gene"] is None
    assert _check(fasta, EXPECTED_WITHOUT_GENE) is None


def test_gene_axis_is_skipped_when_none_is_expected():
    """verify_record documents None as "skip this axis", so a returned GN= is not an error."""
    assert fvp.parse_uniprot_record(_fasta())["gene"] == "syn-C"
    assert _check(_fasta(), EXPECTED_WITHOUT_GENE) is None


@pytest.mark.parametrize("axis", ["accession", "length", "taxon"])
def test_expecting_no_gene_leaves_the_other_axes_enforced(axis):
    with pytest.raises(ArtifactIntegrityError) as excinfo:
        _check(_fasta(**{"gene": None, axis: WRONG[axis]}), EXPECTED_WITHOUT_GENE)
    assert _reported_axes(excinfo) == [axis]


# ---------------------------------------------------------------------------
# Responses that cannot be parsed
# ---------------------------------------------------------------------------


def test_header_matching_no_regex_is_rejected():
    header = ">a header carrying none of the fields UniProt writes"
    # Premise: nothing at all is extractable, as opposed to only the accession missing.
    for pattern in (fvp._ACCESSION_RE, fvp._GENE_RE, fvp._TAXON_RE, fvp._ORGANISM_RE):
        assert pattern.search(header) is None

    with pytest.raises(ArtifactIntegrityError, match="Unparsable UniProt header"):
        fvp.parse_uniprot_record(f"{header}\nACDEFGHIKL\n")


def test_header_missing_only_its_accession_is_rejected():
    """Readable OS=, OX= and GN= fields must not rescue a record nobody can identify."""
    fasta = _fasta().replace(f">sp|{ACCESSION}|", ">", 1)
    assert "GN=syn-C" in fasta and "OX=9000001" in fasta

    with pytest.raises(ArtifactIntegrityError, match="Unparsable UniProt header"):
        fvp.parse_uniprot_record(fasta)


@pytest.mark.parametrize(
    "response",
    ["", "\n \n", "<html><body>Service unavailable</body></html>\n", "ACDEFGHIKL\n"],
    ids=["empty", "blank-lines", "html-error-page", "sequence-without-header"],
)
def test_response_without_a_header_line_is_rejected(response):
    with pytest.raises(ArtifactIntegrityError, match="does not begin with a FASTA header"):
        fvp.parse_uniprot_record(response)
