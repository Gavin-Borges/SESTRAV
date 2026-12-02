"""Real-mode verify ingestion fails CLOSED: it never writes a fabricated cohort as real data.

On the previous code, ``process_target(..., mock=False)`` with every fetch failing
logged "Defaulting to mock generation", called ``extract_mock_data`` and wrote those
rows to the cohort's ``validation_out`` path with no mock marker and a zero exit
status. The file was indistinguishable from an IEDB/VDJdb cohort.

The contract pinned here holds for one target at a time:

* real mode with no usable record, or no positive one, raises
  ``VerifyIngestionError`` and writes NO file and no output directory;
* a fetch failure raises rather than becoming an empty list that the caller cannot
  tell apart from "no epitopes for this TaxID". That includes an IEDB 200 whose body
  is not a JSON list, and a VDJdb cache that names species but carries no taxonomy
  ID, which a species-name fallback used to filter down to zero rows;
* real mode refuses the unpinned VDJdb ``master`` download, because a cohort built
  from a moving branch has no recorded release;
* real mode draws decoys only from the proteome FASTA. It raises, rather than
  mutating epitopes into decoys, when the FASTA is missing, yields no peptide, or
  yields only peptides that overlap the epitopes;
* a successful real-mode run still writes its cohort, and mock mode is unchanged.

Every network call is replaced: nothing here can reach IEDB or GitHub.
"""

import json
from pathlib import Path

import pandas as pd
import pytest
import requests

import src.verify.iedb_multi_virus_extractor as ext

MOCK_PEPTIDES = {
    seq
    for virus in ("SARS-CoV-2", "InfluenzaA", "HCV", "an unknown virus")
    for seq in (r["linear_sequence"] for r in ext.extract_mock_data(virus, 0))
}

# Two real-looking IEDB records, neither of them a mock peptide.
IEDB_RECORDS = [
    {
        "linear_sequence": "KLSALGINA",
        "qualitative_measure": "Positive",
        "mhc_allele_name": "HLA-A*02:01",
        "source_molecule": "NS4",
    },
    {
        "linear_sequence": "ATVGLDLSY",
        "qualitative_measure": "Positive-High",
        "mhc_allele_name": "HLA-A*01:01",
        "source_molecule": "Core",
    },
]

VDJDB_TSV = (
    "antigen.epitope\tmhc.a\tantigen.taxId\tantigen.gene\n"
    "QLSPRTFLL\tHLA-A*02:01\t424242\tSpike\n"
    "YLQPRTFLL\tHLA-A*02:01\t2697049\tSpike\n"
)

# The column layout scripts/ingest_vdjdb.py documents for current VDJdb slim
# releases: a species-name column and no taxonomy-ID column.
VDJDB_SPECIES_ONLY_TSV = (
    "antigen.epitope\tmhc.a\tantigen.species\tantigen.gene\tcdr3\tgene\n"
    "QLSPRTFLL\tHLA-A*02:01\tSARS-CoV-2\tSpike\tCASSIRSSYEQYF\tTRB\n"
)

# Two synthetic proteins. No 8-11 residue slice of either equals, contains or is
# contained in an epitope above, so a real run's decoys must all be slices of these.
PROTEINS = (
    "MSDNGPQNQRNAPRITFGGPSDSTGSNQNGERSGARSKQR",
    "MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQ",
)
PROTEOME_FASTA = (
    f">synthetic_1 test protein\n{PROTEINS[0][:20]}\n{PROTEINS[0][20:]}\n"
    f">synthetic_2 test protein\n{PROTEINS[1]}\n"
)


class _Response:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code != 200:
            raise requests.exceptions.HTTPError(f"status {self.status_code}")


def _http_200(body):
    """A real requests.Response, so .json() raises what requests itself raises."""
    response = requests.Response()
    response.status_code = 200
    response._content = body
    response.encoding = "utf-8"
    return response


class _Network:
    """Stands in for requests.get and records every URL that was asked for."""

    def __init__(self, iedb):
        # A payload list, an exception instance to raise, or a requests.Response.
        self.iedb = iedb
        self.urls = []

    def get(self, url, *args, **kwargs):
        self.urls.append(url)
        if url != ext.IEDB_URL:
            # Anything else - the VDJdb master download included - is unreachable.
            raise requests.exceptions.ConnectionError(f"no network in tests: {url}")
        if isinstance(self.iedb, BaseException):
            raise self.iedb
        if isinstance(self.iedb, requests.Response):
            return self.iedb
        return _Response(200, self.iedb)


def _nxdomain():
    # What requests raises today for query.iedb.org, which does not resolve.
    return requests.exceptions.ConnectionError("Failed to resolve 'query.iedb.org'")


@pytest.fixture
def offline(monkeypatch):
    """Patch the module's network and its retry sleep; return a factory for _Network."""
    monkeypatch.setattr(ext.time, "sleep", lambda *_: None)

    def install(iedb):
        net = _Network(iedb)
        monkeypatch.setattr(ext.requests, "get", net.get)
        return net

    return install


def _config(tmp_path, tax_id=424242, fasta=PROTEOME_FASTA):
    """A target config. ``fasta`` is written as the proteome; None leaves it absent."""
    fasta_path = tmp_path / "proteome.fasta"
    if fasta is not None:
        fasta_path.write_text(fasta, encoding="utf-8")
    return {
        "taxonomy_id": tax_id,
        "mhc_alleles": ["HLA-A*02:01"],
        "proteome_fasta": str(fasta_path),
        "validation_out": str(tmp_path / "cohort" / "virus_verify.csv"),
    }


def _out(config):
    return Path(config["validation_out"])


def _describe(path):
    if not path.exists():
        return "no file"
    df = pd.read_csv(path)
    return f"{len(df)} rows, columns {list(df.columns)}"


def _run_real_mode(target, config, data_dir):
    """Run process_target in REAL mode; return the exception it raised, or None.

    The written file is checked BEFORE the exception type, so a run that falls back
    to mock data is reported as exactly that, with the row count it wrote.
    """
    try:
        ext.process_target(target, config, data_dir, mock=False)
    except Exception as exc:  # the caller asserts the type
        return exc
    return None


def _assert_failed_closed(raised, config, *, says):
    out = _out(config)
    assert not out.exists(), (
        f"real mode wrote {out} ({_describe(out)}) instead of failing; a cohort written "
        "here is read downstream as IEDB/VDJdb data"
    )
    assert not out.parent.exists(), "real mode created the output directory before failing"
    error_type = getattr(ext, "VerifyIngestionError", None)
    assert error_type is not None, "the module defines no VerifyIngestionError"
    assert isinstance(raised, error_type), f"expected VerifyIngestionError, got {raised!r}"
    assert says in str(raised), f"the error does not say {says!r}: {raised}"


def test_unreachable_iedb_raises_and_writes_nothing(tmp_path, offline):
    """IEDB does not resolve and no VDJdb cache exists."""
    net = offline(_nxdomain())
    config = _config(tmp_path)

    raised = _run_real_mode("SARS-CoV-2", config, tmp_path)

    _assert_failed_closed(raised, config, says="IEDB")
    assert ext.VDJDB_URL not in net.urls


def test_reachable_sources_with_zero_records_raise_and_write_nothing(tmp_path, offline):
    """An honest empty answer from both sources is still not a cohort."""
    offline([])
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    config = _config(tmp_path, tax_id=11111)  # matches no VDJdb row

    raised = _run_real_mode("InfluenzaA", config, tmp_path)

    _assert_failed_closed(raised, config, says="No records")


def test_real_mode_refuses_the_unpinned_vdjdb_master_download(tmp_path, offline):
    """IEDB answers, but a missing VDJdb cache must not be filled from ``master``."""
    net = offline(IEDB_RECORDS)
    config = _config(tmp_path)

    raised = _run_real_mode("HCV", config, tmp_path)

    _assert_failed_closed(raised, config, says="master")
    assert ext.VDJDB_URL not in net.urls, "the unpinned master download was attempted"
    assert not (tmp_path / "vdjdb_slim.txt").exists()


def test_an_iedb_failure_is_not_masked_by_vdjdb_records(tmp_path, offline):
    """A source that failed must not silently drop out of an otherwise-written cohort."""
    offline(_nxdomain())
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    config = _config(tmp_path)

    raised = _run_real_mode("SARS-CoV-2", config, tmp_path)

    _assert_failed_closed(raised, config, says="IEDB")


def test_an_iedb_200_with_a_non_json_body_raises_and_writes_nothing(tmp_path, offline):
    """A 200 carrying an HTML page is a failed fetch, not an empty IEDB answer."""
    offline(_http_200(b"<html><body>Service Unavailable</body></html>"))
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    config = _config(tmp_path)

    raised = _run_real_mode("SARS-CoV-2", config, tmp_path)

    _assert_failed_closed(raised, config, says="invalid JSON body")


def test_a_species_only_vdjdb_cache_raises_rather_than_dropping_vdjdb(tmp_path, offline):
    """A cache with species names but no TaxID column must not filter to zero rows.

    Filtering a species-name column by a numeric TaxID matches nothing, so VDJdb
    used to contribute zero rows while the IEDB records were written as the cohort.
    """
    offline(IEDB_RECORDS)
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_SPECIES_ONLY_TSV, encoding="utf-8")
    config = _config(tmp_path)

    raised = _run_real_mode("SARS-CoV-2", config, tmp_path)

    _assert_failed_closed(raised, config, says="no taxonomy-ID column")


def test_records_that_all_fail_cleaning_raise_and_write_nothing(tmp_path, offline):
    """Fetched rows that leave zero valid epitopes are zero records, not an empty cohort."""
    offline([{"linear_sequence": "NOT-A-PEPTIDE", "qualitative_measure": "Positive"}])
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    config = _config(tmp_path, tax_id=11111)

    raised = _run_real_mode("HCV", config, tmp_path)

    _assert_failed_closed(raised, config, says="none survived")


def test_a_cohort_with_no_positive_epitope_raises_and_writes_nothing(tmp_path, offline):
    """Negatives alone cannot be evaluated, so they are not written as a cohort."""
    offline(
        [
            {
                "linear_sequence": "KLSALGINA",
                "qualitative_measure": "Negative",
                "mhc_allele_name": "HLA-A*02:01",
                "source_molecule": "NS4",
            }
        ]
    )
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    config = _config(tmp_path, tax_id=11111)  # matches no VDJdb row

    raised = _run_real_mode("HCV", config, tmp_path)

    _assert_failed_closed(raised, config, says="labelled positive")


def test_a_missing_proteome_fasta_raises_and_writes_nothing(tmp_path, offline):
    """Without a proteome, the only decoys left are mutated epitopes."""
    offline(IEDB_RECORDS)
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    config = _config(tmp_path, fasta=None)

    raised = _run_real_mode("SARS-CoV-2", config, tmp_path)

    _assert_failed_closed(raised, config, says="No proteome FASTA")


def test_a_proteome_fasta_with_no_usable_peptide_raises_and_writes_nothing(tmp_path, offline):
    """Seven residues hold no 8-11 residue peptide, so no decoy can come from them."""
    offline(IEDB_RECORDS)
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    config = _config(tmp_path, fasta=">too_short\nMKTAYIA\n")

    raised = _run_real_mode("SARS-CoV-2", config, tmp_path)

    _assert_failed_closed(raised, config, says="yields no 8-11 residue peptide")


def test_a_proteome_that_only_overlaps_the_epitopes_raises_and_writes_nothing(tmp_path, offline):
    """Every slice of KLSALGINA overlaps that epitope, so none may become a decoy."""
    offline(IEDB_RECORDS)
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    config = _config(tmp_path, fasta=">epitope_only\nKLSALGINA\n")

    raised = _run_real_mode("SARS-CoV-2", config, tmp_path)

    _assert_failed_closed(raised, config, says="mutating epitopes into decoys is refused")


def test_a_successful_real_run_writes_only_fetched_epitopes_and_proteome_decoys(tmp_path, offline):
    """Positive control: the fix must not simply break real mode.

    Every decoy must be a slice of a FASTA protein, and none may be a one-residue
    mutant of an epitope, which is what the mutated-decoy fallback writes.
    """
    net = offline(IEDB_RECORDS)
    (tmp_path / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    config = _config(tmp_path)

    assert _run_real_mode("SARS-CoV-2", config, tmp_path) is None

    df = pd.read_csv(_out(config))
    epitopes = set(df.loc[df["protein"] != "Decoy", "peptide"])
    assert epitopes == {"KLSALGINA", "ATVGLDLSY", "QLSPRTFLL"}
    assert not epitopes & MOCK_PEPTIDES
    decoy_rows = df[df["protein"] == "Decoy"]
    decoys = decoy_rows["peptide"].tolist()
    assert len(decoys) == 3
    assert (decoy_rows["label"] == 0).all()
    assert all(any(d in protein for protein in PROTEINS) for d in decoys), decoys
    one_residue_mutants = [
        (d, e)
        for d in decoys
        for e in epitopes
        if len(d) == len(e) and sum(a != b for a, b in zip(d, e)) == 1
    ]
    assert not one_residue_mutants, one_residue_mutants
    assert list(df.columns) == ["peptide", "allele", "protein", "label"]
    assert net.urls == [ext.IEDB_URL]


def test_mock_mode_is_unchanged_and_touches_no_network(tmp_path, offline):
    """Mock mode still writes mutated decoys when the proteome is absent."""
    net = offline(_nxdomain())
    config = _config(tmp_path, fasta=None)

    ext.process_target("InfluenzaA", config, tmp_path, mock=True)

    df = pd.read_csv(_out(config))
    expected = {r["linear_sequence"] for r in ext.extract_mock_data("InfluenzaA", 0)}
    assert set(df.loc[df["protein"] != "Decoy", "peptide"]) == expected
    assert (df["label"] == 1).sum() == (df["label"] == 0).sum() == len(expected)
    assert net.urls == []


def test_main_exits_nonzero_and_writes_nothing_in_real_mode(tmp_path, offline, monkeypatch):
    offline(_nxdomain())
    config = _config(tmp_path)
    targets = tmp_path / "targets.json"
    targets.write_text(json.dumps({"viruses": {"SARS-CoV-2": config}}), encoding="utf-8")
    monkeypatch.chdir(tmp_path)  # main() creates data/verify relative to the cwd
    monkeypatch.setattr(ext.sys, "argv", ["iedb_multi_virus_extractor.py", str(targets)])

    with pytest.raises(SystemExit) as excinfo:
        ext.main()

    assert excinfo.value.code not in (0, None)
    assert not _out(config).exists(), f"main() wrote {_describe(_out(config))}"


def test_a_pre_existing_cohort_at_the_failing_path_is_left_in_place(tmp_path, offline):
    """Failing closed writes nothing and deletes nothing.

    A cohort an earlier run left at validation_out stays byte for byte as it was:
    discarding one that a pre-fix real-mode run may have filled with mock peptides
    is the caller's decision, not this module's.
    """
    offline(_nxdomain())
    config = _config(tmp_path)
    out = _out(config)
    out.parent.mkdir(parents=True)
    earlier = "peptide,allele,protein,label\nKLSALGINA,HLA-A*02:01,NS4,1\n"
    out.write_text(earlier, encoding="utf-8")

    raised = _run_real_mode("SARS-CoV-2", config, tmp_path)

    assert isinstance(raised, ext.VerifyIngestionError), repr(raised)
    assert out.read_text(encoding="utf-8") == earlier


def test_main_fails_at_the_first_failing_target_and_keeps_earlier_output(
    tmp_path, offline, monkeypatch
):
    """Failure is per target, in config order.

    The first target to fail closed ends the run with a non-zero status, so the
    targets before it keep the cohorts they wrote and the targets after it are
    never attempted.
    """
    offline(IEDB_RECORDS)
    cache_dir = tmp_path / "data" / "verify"  # where main() looks, relative to the cwd
    cache_dir.mkdir(parents=True)
    (cache_dir / "vdjdb_slim.txt").write_text(VDJDB_TSV, encoding="utf-8")
    fasta = tmp_path / "proteome.fasta"
    fasta.write_text(PROTEOME_FASTA, encoding="utf-8")

    def _target(name, proteome):
        return {
            "taxonomy_id": 424242,
            "mhc_alleles": ["HLA-A*02:01"],
            "proteome_fasta": proteome,
            "validation_out": str(tmp_path / f"{name}.csv"),
        }

    first = _target("first", str(fasta))
    second = _target("second", str(tmp_path / "absent.fasta"))  # fails: no proteome
    third = _target("third", str(fasta))
    targets = tmp_path / "targets.json"
    targets.write_text(
        json.dumps({"viruses": {"First": first, "Second": second, "Third": third}}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ext.sys, "argv", ["iedb_multi_virus_extractor.py", str(targets)])

    with pytest.raises(SystemExit) as excinfo:
        ext.main()

    assert excinfo.value.code not in (0, None)
    assert Path(first["validation_out"]).exists(), "the target that succeeded lost its cohort"
    assert not Path(second["validation_out"]).exists()
    assert not Path(third["validation_out"]).exists(), "a target after the failure ran anyway"
