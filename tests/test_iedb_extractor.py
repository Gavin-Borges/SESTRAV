"""Tests for src/verify/iedb_multi_virus_extractor.py.

Covers the uncovered paths:
  - query_iedb_rest (mock HTTP, including 200 bodies that are not a JSON list)
  - query_vdjdb_cached (temp TSV file, including the taxonomy-ID column lookup)
  - clean_and_pool_epitopes edge cases (None label, empty)
  - load_proteome_peptides (FASTA parsing, missing file)
  - generate_decoys (happy path + mutation fallback, and refusing it)
  - process_target with mock=True, and real mode failing closed
  - main() entry point

Real mode's fail-closed contract (no mock fallback, refused VDJdb master
download, decoys only from the proteome) is pinned end to end in
test_verify_real_mode_never_writes_a_mock_cohort.py.
"""

import json
import logging
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import requests

from src.verify.iedb_multi_virus_extractor import (
    VDJDB_URL,
    VerifyIngestionError,
    clean_and_pool_epitopes,
    extract_mock_data,
    generate_decoys,
    is_valid_peptide,
    load_proteome_peptides,
    process_target,
    query_iedb_rest,
    query_vdjdb_cached,
    sanitize_csv_string,
)


# ---------------------------------------------------------------------------
# sanitize_csv_string
# ---------------------------------------------------------------------------


class TestSanitizeCsvString:
    def test_empty_returns_empty(self):
        assert sanitize_csv_string("") == ""

    def test_normal_string_unchanged(self):
        assert sanitize_csv_string("GILGFVFTL") == "GILGFVFTL"

    def test_strips_whitespace(self):
        assert sanitize_csv_string("  ABC  ") == "ABC"

    @pytest.mark.parametrize("char", ["=", "+", "-", "@"])
    def test_formula_injection_prefixed(self, char):
        result = sanitize_csv_string(f"{char}cmd")
        assert result.startswith("'")


# ---------------------------------------------------------------------------
# is_valid_peptide
# ---------------------------------------------------------------------------


class TestIsValidPeptide:
    def test_valid_9mer(self):
        assert is_valid_peptide("GILGFVFTL") is True

    def test_too_short(self):
        assert is_valid_peptide("ACDE") is False

    def test_too_long(self):
        assert is_valid_peptide("ACDEFGHIKLMN") is False  # 12 chars - exceeds max

    def test_exactly_11_valid(self):
        assert is_valid_peptide("ACDEFGHIKLM") is True

    def test_invalid_residue(self):
        assert is_valid_peptide("XACDEFGHI") is False

    def test_none_input(self):
        assert is_valid_peptide(None) is False

    def test_nan_input(self):
        import numpy as np

        assert is_valid_peptide(np.nan) is False


# ---------------------------------------------------------------------------
# clean_and_pool_epitopes
# ---------------------------------------------------------------------------


class TestCleanAndPoolEpitopes:
    def _rec(self, seq="GILGFVFTL", allele="HLA-A*02:01", label="Positive", protein="M1"):
        return {
            "linear_sequence": seq,
            "mhc_allele_name": allele,
            "qualitative_measure": label,
            "source_molecule": protein,
        }

    def test_happy_path(self):
        records = [
            self._rec("GILGFVFTL", label="Positive"),
            self._rec("FMYSDFHFI", label="Negative"),
        ]
        df = clean_and_pool_epitopes(records)
        assert len(df) == 2
        assert set(df["label"].unique()) <= {0, 1}

    def test_empty_records(self):
        df = clean_and_pool_epitopes([])
        assert df.empty
        assert list(df.columns) == ["peptide", "label", "allele", "protein"]

    def test_invalid_peptide_dropped(self):
        records = [self._rec("XBADPEP", label="Positive"), self._rec("GILGFVFTL", label="Positive")]
        df = clean_and_pool_epitopes(records)
        assert len(df) == 1
        assert df["peptide"].iloc[0] == "GILGFVFTL"

    def test_ambiguous_label_dropped(self):
        records = [self._rec("GILGFVFTL", label="Unknown")]
        df = clean_and_pool_epitopes(records)
        assert df.empty

    def test_duplicate_peptide_majority_vote(self):
        records = [
            self._rec("GILGFVFTL", label="Positive"),
            self._rec("GILGFVFTL", label="Positive"),
            self._rec("GILGFVFTL", label="Negative"),
        ]
        df = clean_and_pool_epitopes(records)
        assert len(df) == 1
        assert df["label"].iloc[0] == 1  # majority positive

    def test_none_sequence_dropped(self):
        records = [
            {
                "linear_sequence": None,
                "mhc_allele_name": "HLA-A*02:01",
                "qualitative_measure": "Positive",
                "source_molecule": "M1",
            }
        ]
        df = clean_and_pool_epitopes(records)
        assert df.empty


# ---------------------------------------------------------------------------
# extract_mock_data
# ---------------------------------------------------------------------------


class TestExtractMockData:
    def test_known_virus_returns_records(self):
        records = extract_mock_data("InfluenzaA", 11520)
        assert len(records) >= 1
        assert "linear_sequence" in records[0]

    def test_unknown_virus_returns_default(self):
        records = extract_mock_data("UnknownVirus", 99999)
        assert len(records) >= 1

    def test_sars_cov2_records(self):
        records = extract_mock_data("SARS-CoV-2", 2697049)
        assert any(r["mhc_allele_name"] == "HLA-A*02:01" for r in records)


# ---------------------------------------------------------------------------
# query_iedb_rest (mocked HTTP)
# ---------------------------------------------------------------------------


class TestQueryIedbRest:
    def test_returns_json_on_200(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [{"linear_sequence": "GILGFVFTL"}]
        with patch("src.verify.iedb_multi_virus_extractor.requests.get", return_value=mock_resp):
            result = query_iedb_rest(11520, max_retries=1)
        assert result == [{"linear_sequence": "GILGFVFTL"}]

    def test_returns_empty_list_when_iedb_answers_with_no_records(self):
        """An honest empty answer is still returned as []: only FAILURE raises."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = []
        with patch("src.verify.iedb_multi_virus_extractor.requests.get", return_value=mock_resp):
            assert query_iedb_rest(11520, max_retries=1) == []

    def test_raises_after_all_retries_fail(self):
        """Every attempt failing raises; it no longer returns [].

        process_target read that [] as "no records" and fell back to mock data.
        """
        import requests as req

        with (
            patch(
                "src.verify.iedb_multi_virus_extractor.requests.get",
                side_effect=req.exceptions.RequestException("timeout"),
            ) as get,
            pytest.raises(VerifyIngestionError, match="after 2 attempts.*timeout"),
        ):
            query_iedb_rest(11520, max_retries=2, backoff=0.01)
        assert get.call_count == 2, "the retries still run before the fetch gives up"

    def test_retries_on_non_200_then_raises(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 503
        with (
            patch(
                "src.verify.iedb_multi_virus_extractor.requests.get", return_value=mock_resp
            ) as get,
            pytest.raises(VerifyIngestionError, match="status code 503"),
        ):
            query_iedb_rest(11520, max_retries=2, backoff=0.01)
        assert get.call_count == 2

    @pytest.mark.parametrize(
        ("body", "label"),
        [
            (b"", "invalid JSON body"),
            (b"<html><body>Service Unavailable</body></html>", "invalid JSON body"),
            (b'{"message": "rate limited"}', "unexpected JSON body type dict"),
            (b"null", "unexpected JSON body type NoneType"),
            (b'["GILGFVFTL"]', "JSON list holding a str, not records"),
        ],
        ids=["empty", "html", "json-object", "json-null", "json-list-of-strings"],
    )
    def test_a_200_whose_body_is_not_a_json_list_is_a_failed_attempt(self, body, label):
        """A 200 is not an answer unless its body is a JSON list of records.

        The response is a real requests.Response, so .json() raises exactly what
        requests raises. Its JSONDecodeError subclasses RequestException, which is
        why the label is asserted: a decode failure is not a connection error.

        A list of strings is refused for the same reason as an object: every
        consumer of these records calls .get() on each entry, so it would crash
        with an AttributeError far from the fetch that caused it.
        """
        response = requests.Response()
        response.status_code = 200
        response._content = body
        response.encoding = "utf-8"
        with (
            patch(
                "src.verify.iedb_multi_virus_extractor.requests.get", return_value=response
            ) as get,
            pytest.raises(VerifyIngestionError) as excinfo,
        ):
            query_iedb_rest(11520, max_retries=2, backoff=0.01)
        message = str(excinfo.value)
        assert label in message, message
        assert "connection error" not in message, message
        assert get.call_count == 2, "a bad body is retried like any failed attempt"


# ---------------------------------------------------------------------------
# query_vdjdb_cached (temp TSV file)
# ---------------------------------------------------------------------------


class TestQueryVdjdbCached:
    def _write_vdjdb(self, path: Path):
        tsv = (
            "antigen.epitope\tmhc.a\tantigen.taxId\tantigen.gene\n"
            "GILGFVFTL\tHLA-A*02:01\t11520\tM1\n"
            "FMYSDFHFI\tHLA-A*02:01\t11520\tPA\n"
            "YLQPRTFLL\tHLA-A*02:01\t2697049\tSpike\n"
        )
        path.write_text(tsv, encoding="utf-8")

    def test_returns_records_for_matching_taxid(self, tmp_path):
        cache = tmp_path / "vdjdb_slim.txt"
        self._write_vdjdb(cache)
        records = query_vdjdb_cached(11520, tmp_path)
        assert len(records) == 2
        seqs = [r["linear_sequence"] for r in records]
        assert "GILGFVFTL" in seqs

    def test_returns_empty_for_no_matching_taxid(self, tmp_path, caplog):
        """A real TaxID column with no matching row is an honest [], and is logged."""
        cache = tmp_path / "vdjdb_slim.txt"
        self._write_vdjdb(cache)
        with caplog.at_level(logging.WARNING, logger="sestrav-verify"):
            records = query_vdjdb_cached(99999, tmp_path)
        assert records == []
        warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
        assert any("TaxID 99999" in w and "searched 3 rows" in w for w in warnings), warnings

    def test_a_blank_taxid_cell_does_not_hide_the_matching_rows(self, tmp_path):
        """One blank cell makes pandas read the column as float ("2697049.0").

        A string comparison with "2697049" then matched nothing and VDJdb
        contributed zero rows; the TaxIDs are compared as numbers instead.
        """
        (tmp_path / "vdjdb_slim.txt").write_text(
            "antigen.epitope\tmhc.a\tantigen.taxId\tantigen.gene\n"
            "YLQPRTFLL\tHLA-A*02:01\t2697049\tSpike\n"
            "GILGFVFTL\tHLA-A*02:01\t\tM1\n",
            encoding="utf-8",
        )
        records = query_vdjdb_cached(2697049, tmp_path)
        assert [r["linear_sequence"] for r in records] == ["YLQPRTFLL"]

    def test_a_taxid_column_with_no_numeric_value_raises(self, tmp_path):
        """A TaxID column holding names can match no number, so it is not an answer."""
        (tmp_path / "vdjdb_slim.txt").write_text(
            "antigen.epitope\tmhc.a\tantigen.taxId\nYLQPRTFLL\tHLA-A*02:01\tSARS-CoV-2\n",
            encoding="utf-8",
        )
        with pytest.raises(VerifyIngestionError, match="holds no numeric TaxID"):
            query_vdjdb_cached(2697049, tmp_path)

    def test_refuses_the_unpinned_master_download_when_cache_missing(self, tmp_path):
        """A missing cache raises even when the server would answer.

        This test used to assert that the missing cache was filled from VDJDB_URL,
        the unpinned 'master' branch. Real mode now refuses that download: a cohort
        built from a moving branch records no VDJdb release.
        """
        mock_resp = MagicMock()
        mock_resp.text = (
            "antigen.epitope\tmhc.a\tantigen.taxId\tantigen.gene\n"
            "GILGFVFTL\tHLA-A*02:01\t11520\tM1\n"
        )
        mock_resp.raise_for_status = MagicMock()
        with (
            patch(
                "src.verify.iedb_multi_virus_extractor.requests.get", return_value=mock_resp
            ) as get,
            pytest.raises(VerifyIngestionError, match="refuses to download") as excinfo,
        ):
            query_vdjdb_cached(11520, tmp_path)
        assert VDJDB_URL in str(excinfo.value)
        get.assert_not_called()
        assert not (tmp_path / "vdjdb_slim.txt").exists(), "no cache may be written"

    def test_missing_cache_raises_before_any_network_failure(self, tmp_path):
        """With the network down, the refusal fires first and nothing returns [].

        This test used to assert that a failed download returned []. The download
        is no longer attempted, so the network error is never reached, and the
        missing cache raises instead of becoming an empty VDJdb.
        """
        import requests as req

        with (
            patch(
                "src.verify.iedb_multi_virus_extractor.requests.get",
                side_effect=req.exceptions.RequestException("network error"),
            ) as get,
            pytest.raises(VerifyIngestionError, match="No VDJdb cache"),
        ):
            query_vdjdb_cached(11520, tmp_path)
        get.assert_not_called()

    def test_parse_failure_on_corrupt_cache_raises(self, tmp_path):
        """A corrupt cache is a data problem: it raises, chained to the parse error.

        This test used to assert [] here, which process_target could not tell
        apart from "no epitopes for this TaxID".
        """
        cache = tmp_path / "vdjdb_slim.txt"
        cache.write_bytes(bytes(range(256)) * 20)  # binary garbage -> UnicodeDecodeError
        with pytest.raises(VerifyIngestionError, match="Failed to process") as excinfo:
            query_vdjdb_cached(11520, tmp_path)
        assert isinstance(excinfo.value.__cause__, ValueError)

    @pytest.mark.parametrize(
        "tsv",
        [
            "antigen.epitope\tmhc.a\nGILGFVFTL\tHLA-A*02:01\n",
            # The current-release slim layout scripts/ingest_vdjdb.py documents:
            # species names, no TaxID. Filtering antigen.species by a number used
            # to match zero rows and drop VDJdb without an error.
            "antigen.epitope\tmhc.a\tantigen.species\tantigen.gene\tcdr3\tgene\n"
            "GILGFVFTL\tHLA-A*02:01\tInfluenzaA\tM\tCASSIRSSYEQYF\tTRB\n",
        ],
        ids=["no-taxonomy-column", "species-names-only"],
    )
    def test_missing_taxonomy_id_column_raises(self, tmp_path, tsv):
        """A cache with no TaxID column raises, naming the columns it found."""
        (tmp_path / "vdjdb_slim.txt").write_text(tsv, encoding="utf-8")
        with pytest.raises(VerifyIngestionError, match="no taxonomy-ID column") as excinfo:
            query_vdjdb_cached(11520, tmp_path)
        header = tsv.split("\n", 1)[0].split("\t")
        assert all(col in str(excinfo.value) for col in header), str(excinfo.value)

    def test_defect_in_parsing_is_not_reported_as_no_records(self, tmp_path, monkeypatch):
        """A code defect must propagate as itself, not become an empty ingestion set.

        The caller used to treat [] as "no epitopes for this TaxID" and fall back
        to extract_mock_data. A defect is also not wrapped as a
        VerifyIngestionError: it is a bug, not a data failure.
        """
        cache = tmp_path / "vdjdb_slim.txt"
        self._write_vdjdb(cache)

        def _boom(*args, **kwargs):
            raise AttributeError("simulated defect in the parsing path")

        monkeypatch.setattr(pd, "read_csv", _boom)
        with pytest.raises(AttributeError, match="simulated defect"):
            query_vdjdb_cached(11520, tmp_path)


# ---------------------------------------------------------------------------
# load_proteome_peptides (FASTA parsing)
# ---------------------------------------------------------------------------


class TestLoadProteomePeptides:
    def test_missing_file_returns_empty(self, tmp_path):
        result = load_proteome_peptides(tmp_path / "nonexistent.fasta")
        assert result == []

    def test_parses_single_protein(self, tmp_path):
        fa = tmp_path / "prot.fasta"
        fa.write_text(">sp|P12345|TEST_HUMAN Test protein\nACDEFGHIKLMNP\n")
        kmers = load_proteome_peptides(fa, min_len=8, max_len=9)
        assert all(8 <= len(k) <= 9 for k in kmers)
        assert len(kmers) > 0

    def test_filters_invalid_residues(self, tmp_path):
        fa = tmp_path / "prot.fasta"
        fa.write_text(">seq1\nXXXXXXXXXXXX\n")
        kmers = load_proteome_peptides(fa, min_len=8, max_len=9)
        assert kmers == []

    def test_multi_protein_fasta(self, tmp_path):
        fa = tmp_path / "multi.fasta"
        fa.write_text(">p1\nACDEFGHIKL\n>p2\nMNPQRSTVWY\n")
        kmers = load_proteome_peptides(fa, min_len=8, max_len=9)
        assert len(kmers) > 0

    def test_no_trailing_newline(self, tmp_path):
        fa = tmp_path / "no_newline.fasta"
        fa.write_text(">seq1\nACDEFGHIKLMN")
        kmers = load_proteome_peptides(fa, min_len=8, max_len=9)
        assert len(kmers) > 0


# ---------------------------------------------------------------------------
# generate_decoys
# ---------------------------------------------------------------------------


class TestGenerateDecoys:
    def test_happy_path(self):
        pos = ["GILGFVFTL", "FMYSDFHFI"]
        proteome = ["ACDEFGHIK", "LMNPQRSTV", "WYVACDEFG", "HILKMNPQR", "STVWYACDE"]
        alleles = ["HLA-A*02:01"]
        decoys = generate_decoys(pos, proteome, alleles, decoy_ratio=1.0)
        assert len(decoys) == 2
        for pep, allele, label in decoys:
            assert label == 0
            assert allele in alleles

    def test_mutation_fallback_when_no_candidates(self):
        pos = ["GILGFVFTL"]
        # proteome overlaps with all positives
        proteome = []
        alleles = ["HLA-A*02:01"]
        decoys = generate_decoys(pos, proteome, alleles, decoy_ratio=1.0)
        assert len(decoys) == 1
        assert decoys[0][2] == 0  # label is 0

    def test_mutation_fallback_is_refused_when_disallowed(self):
        """Real mode passes allow_mutated_fallback=False: no mutant may be returned."""
        with pytest.raises(VerifyIngestionError, match="mutating epitopes into decoys"):
            generate_decoys(
                ["GILGFVFTL"], ["GILGFVFT"], ["HLA-A*02:01"], allow_mutated_fallback=False
            )

    def test_respects_decoy_ratio(self):
        pos = ["GILGFVFTL", "FMYSDFHFI", "KLVALGINA"]
        proteome = [f"ACDEFGHI{i}" for i in range(20)]
        alleles = ["HLA-A*02:01"]
        decoys = generate_decoys(pos, proteome, alleles, decoy_ratio=2.0)
        assert len(decoys) == 6  # 3 pos * 2.0 ratio

    def test_no_overlap_with_positives(self):
        """The positive must be EXCLUDED, not merely left undrawn.

        With the default decoy_ratio of 1.0 and a single positive, target_count
        is 1: the seeded shuffle puts the positive last of three candidates, so
        it is never reached and the assertion holds no matter what the exclusion
        logic does. Measured: dropping the exact-match filter, the substring
        overlap filter, or both leaves this test green.

        A decoy_ratio large enough to request every proteome entry forces each
        candidate to be considered, so the filter has to do the work. The length
        assertion is the load-bearing half: without exclusion, every candidate
        comes back.

        `GILGFVFTLL` is here to pin the SUBSTRING filter independently. The
        exact-match prefilter removes a strict subset of what the substring loop
        removes (if a candidate equals a positive then `cand in pos` is also
        true), so dropping the prefilter alone is an equivalent mutation that no
        test can fail on. A candidate that merely CONTAINS the positive is
        removed only by the substring loop, and is what makes disabling that
        loop observable.
        """
        pos = ["GILGFVFTL"]
        proteome = ["GILGFVFTL", "GILGFVFTLL", "ACDEFGHIK", "LMNPQRSTV"]
        alleles = ["HLA-A*02:01"]
        decoys = generate_decoys(pos, proteome, alleles, decoy_ratio=4.0)
        decoy_seqs = {d[0] for d in decoys}
        assert "GILGFVFTL" not in decoy_seqs, "the positive itself leaked in"
        assert "GILGFVFTLL" not in decoy_seqs, "a peptide containing the positive leaked in"
        assert len(decoys) == 2, (
            "all four candidates were requested, so exactly the positive and the "
            f"peptide containing it must have been filtered out; got {sorted(decoy_seqs)}"
        )


# ---------------------------------------------------------------------------
# process_target with mock=True
# ---------------------------------------------------------------------------


def test_process_target_mock_mode(tmp_path):
    config = {
        "taxonomy_id": 11520,
        "mhc_alleles": ["HLA-A*02:01"],
        "proteome_fasta": str(tmp_path / "nonexistent.fasta"),
        "validation_out": str(tmp_path / "output.csv"),
    }
    process_target("InfluenzaA", config, tmp_path, mock=True)
    out = tmp_path / "output.csv"
    assert out.exists()
    df = pd.read_csv(out)
    assert "peptide" in df.columns
    assert "label" in df.columns


def test_process_target_empty_records_in_real_mode_raises_and_writes_nothing(tmp_path):
    """Real mode with zero records raises; it no longer falls back to mock data.

    This test used to assert that the output file EXISTED here. That file held
    extract_mock_data rows with no mock marker, written as the real cohort.
    """
    config = {
        "taxonomy_id": 99999,
        "mhc_alleles": ["HLA-A*02:01"],
        "proteome_fasta": str(tmp_path / "nonexistent.fasta"),
        "validation_out": str(tmp_path / "output.csv"),
    }
    with (
        patch("src.verify.iedb_multi_virus_extractor.query_iedb_rest", return_value=[]),
        patch("src.verify.iedb_multi_virus_extractor.query_vdjdb_cached", return_value=[]),
        patch("src.verify.iedb_multi_virus_extractor.extract_mock_data") as mock_data,
        pytest.raises(VerifyIngestionError, match="No records fetched for UnknownVirus"),
    ):
        process_target("UnknownVirus", config, tmp_path, mock=False)
    mock_data.assert_not_called()
    assert not (tmp_path / "output.csv").exists()


# ---------------------------------------------------------------------------
# main() entry point
# ---------------------------------------------------------------------------


def test_main_runs_with_valid_json(tmp_path):
    from src.verify.iedb_multi_virus_extractor import main

    config = {
        "viruses": {
            "InfluenzaA": {
                "taxonomy_id": 11520,
                "mhc_alleles": ["HLA-A*02:01"],
                "proteome_fasta": str(tmp_path / "nonexistent.fasta"),
                "validation_out": str(tmp_path / "flu_output.csv"),
            }
        }
    }
    cfg_file = tmp_path / "targets.json"
    cfg_file.write_text(json.dumps(config))

    with patch("sys.argv", ["iedb_multi_virus_extractor.py", str(cfg_file), "--mock"]):
        main()

    assert (tmp_path / "flu_output.csv").exists()


def test_main_exits_on_missing_file(tmp_path):
    from src.verify.iedb_multi_virus_extractor import main

    with (
        patch("sys.argv", ["iedb_multi_virus_extractor.py", str(tmp_path / "nonexistent.json")]),
        pytest.raises(SystemExit),
    ):
        main()
