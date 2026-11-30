"""
SESTRAV-VERIFY Multi-Viral Ingestion and Decoy Generation Module
Queries IEDB and a cached VDJdb export, filters by TaxID, and adds decoy negatives
sliced from the target's proteome. No binding prediction is made.
"""

import sys
import time
import json
import logging
import requests
import pandas as pd
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Tuple


def sanitize_csv_string(val: str) -> str:
    """Sanitize strings to prevent CSV injection vulnerabilities."""
    if not val:
        return ""
    val = str(val).strip()
    if val.startswith(("=", "+", "-", "@")):
        return f"'{val}"
    return val


# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("sestrav-verify")

STANDARD_AA = set("ACDEFGHIKLMNPQRSTVWY")
# The unpinned VDJdb "master" export. It is NEVER downloaded: it is named here only
# so that query_vdjdb_cached can say what it refuses. A cohort built from a moving
# branch records no release, so it cannot be reproduced. The pinned release ZIP is
# a different path and format; switching to it is a separate repair.
VDJDB_URL = "https://raw.githubusercontent.com/antigenomics/vdjdb-db/master/database/vdjdb.slim.txt"
IEDB_URL = "https://query.iedb.org/tcell"


class VerifyIngestionError(RuntimeError):
    """Real-mode ingestion could not build a cohort from real sources.

    Raised instead of returning an empty list, falling back to extract_mock_data or
    mutating epitopes into decoys, so a failed fetch can never be written out as if
    it were an IEDB/VDJdb cohort. Mock mode never raises it.
    """


def query_iedb_rest(
    tax_id: int, max_retries: int = 5, backoff: float = 2.0
) -> List[Dict[str, Any]]:
    """
    Query IEDB's public PostgREST API for T-cell assays matching the target NCBI Taxonomy ID.

    Returns the records IEDB answered with, which may be an honest empty list.
    An attempt fails on a non-200 status, a connection error, or a 200 whose body is
    not a JSON list of objects: not JSON at all, a JSON object or null, or a list
    holding anything a record consumer cannot call .get() on. Raises
    VerifyIngestionError when every attempt fails, because a fetch that never
    succeeded is not "no records" and the caller must not confuse the two.
    """
    params = {
        "organism_id": f"eq.{tax_id}",
        "mhc_class": "eq.Class I",
        "select": "linear_sequence,qualitative_measure,mhc_allele_name,source_molecule",
    }
    headers = {"User-Agent": "SESTRAV-VERIFY Ingestion Client"}

    last_failure = "no attempt was made"
    for attempt in range(max_retries):
        try:
            logger.info(
                f"Querying IEDB API for TaxID {tax_id} (Attempt {attempt + 1}/{max_retries})..."
            )
            response = requests.get(
                IEDB_URL, params=params, headers=headers, timeout=25, verify=True
            )
            if response.status_code == 200:
                # Decoded in its own try: requests' JSONDecodeError subclasses
                # RequestException, so the handler below would label an empty or
                # HTML body a "connection error". It also subclasses ValueError,
                # which is what is caught here.
                try:
                    payload = response.json()
                except ValueError as e:
                    last_failure = f"invalid JSON body: {e}"
                    logger.warning(f"IEDB answered 200 with an invalid JSON body: {e}. Retrying...")
                else:
                    if isinstance(payload, list) and all(isinstance(r, dict) for r in payload):
                        return payload
                    if isinstance(payload, list):
                        bad = next(r for r in payload if not isinstance(r, dict))
                        last_failure = f"JSON list holding a {type(bad).__name__}, not records"
                    else:
                        last_failure = f"unexpected JSON body type {type(payload).__name__}"
                    logger.warning(f"IEDB answered 200 with a {last_failure}. Retrying...")
            else:
                last_failure = f"status code {response.status_code}"
                logger.warning(f"IEDB returned status code: {response.status_code}. Retrying...")
        except requests.exceptions.RequestException as e:
            last_failure = f"connection error: {e}"
            logger.warning(f"Connection error to IEDB: {e}. Retrying...")
        time.sleep(backoff)
        backoff *= 2

    raise VerifyIngestionError(
        f"Failed to fetch IEDB data for TaxID {tax_id} from {IEDB_URL} after "
        f"{max_retries} attempts (last: {last_failure}). Real-mode ingestion writes "
        "nothing rather than a cohort with this source missing; use --mock for an "
        "offline run."
    )


def query_vdjdb_cached(tax_id: int, cache_dir: Path) -> List[Dict[str, Any]]:
    """
    Load the cached VDJdb slim TSV and filter entries matching the Taxonomy ID.

    The cache is never filled from the network: a missing cache raises
    VerifyIngestionError rather than downloading the unpinned VDJDB_URL. A cache
    that cannot be read or parsed, or that has no column of numeric taxonomy IDs,
    also raises, because an empty list here is read by the caller as "no epitopes
    for this TaxID". An empty list is returned, with a warning, only when such a
    column exists and no row in it matches tax_id.
    """
    cache_path = cache_dir / "vdjdb_slim.txt"
    if not cache_path.exists():
        raise VerifyIngestionError(
            f"No VDJdb cache at {cache_path}. Real-mode ingestion refuses to download "
            f"{VDJDB_URL}: it tracks the unpinned 'master' branch, so the cohort would "
            "record no VDJdb release. Place a VDJdb slim export from a pinned release "
            "at that path, or use --mock for an offline run."
        )

    try:
        df = pd.read_csv(cache_path, sep="\t", low_memory=False)
        # Only a column of taxonomy IDs can be compared with tax_id. A column of
        # species NAMES (antigen.species) never equals a number, so filtering on
        # one would match zero rows for every TaxID and drop VDJdb from the
        # cohort without an error. No such column is ever used here.
        tax_col: Any = None
        if "antigen.taxId" in df.columns:
            tax_col = "antigen.taxId"
        else:
            tax_col = next((c for c in df.columns if "taxid" in str(c).lower()), None)
        if tax_col is None:
            raise VerifyIngestionError(
                f"The VDJdb cache at {cache_path} has no taxonomy-ID column (columns: "
                f"{', '.join(map(str, df.columns))}), so it cannot be filtered by TaxID "
                f"{tax_id}. The current-release slim layout that scripts/ingest_vdjdb.py "
                "documents names species (antigen.species), not TaxIDs, and no "
                "species-name mapping is implemented."
            )

        # Compared as numbers: one blank cell makes pandas read the column as
        # float, so its values print as "2697049.0" and never equal "2697049".
        tax_ids = pd.to_numeric(df[tax_col], errors="coerce")
        if not tax_ids.notna().any():
            raise VerifyIngestionError(
                f"Column {tax_col} of the VDJdb cache at {cache_path} holds no numeric "
                f"TaxID in any of its {len(df)} rows."
            )
        filtered = df[tax_ids == int(tax_id)]
        if filtered.empty:
            logger.warning(
                f"No VDJdb row matches TaxID {tax_id}: searched {len(df)} rows of "
                f"{cache_path} by column {tax_col}."
            )
            return []
        records = []
        for _, row in filtered.iterrows():
            records.append(
                {
                    "linear_sequence": row.get("antigen.epitope"),
                    "mhc_allele_name": row.get("mhc.a"),
                    "qualitative_measure": "Positive",
                    "source_molecule": row.get("antigen.gene", "Unknown"),
                }
            )
        logger.info(f"Parsed {len(records)} entries for TaxID {tax_id} from VDJdb.")
        return records
    # (OSError, ValueError) is the measured raise set of this block: an unreadable
    # or vanished cache file raises OSError, and every pandas corruption mode
    # subclasses ValueError - EmptyDataError on a zero-byte cache, ParserError on
    # ragged rows, UnicodeDecodeError on binary garbage (all three verified
    # against the installed pandas). Catching bare Exception here also swallowed
    # KeyError/AttributeError/TypeError from a defect in the parsing code below.
    # Those still propagate as themselves; only the measured data failures are
    # wrapped. Neither kind may become [], which the caller cannot distinguish
    # from "no epitopes match this TaxID".
    except (OSError, ValueError) as e:
        raise VerifyIngestionError(f"Failed to process the VDJdb cache at {cache_path}: {e}") from e


def extract_mock_data(virus_name: str, tax_id: int) -> List[Dict[str, Any]]:
    """
    High-fidelity mock data generator for sandboxed or offline verification runs.
    """
    logger.info(f"[MOCK FALLBACK] Generating data for {virus_name} (TaxID {tax_id})")
    peptides = {
        "SARS-CoV-2": [
            ("YLQPRTFLL", "HLA-A*02:01", "Positive", "Spike"),
            ("SPRWYFYYL", "HLA-A*24:02", "Positive", "Nucleocapsid"),
            ("NYNYLYRLF", "HLA-A*02:01", "Positive", "Spike"),
            ("LTDEMIAQY", "HLA-A*01:01", "Positive", "Spike"),
            ("IPFAMQMAY", "HLA-B*35:01", "Positive", "Membrane"),
        ],
        "InfluenzaA": [
            ("GILGFVFTL", "HLA-A*02:01", "Positive", "Matrix protein 1"),
            ("FMYSDFHFI", "HLA-A*02:01", "Positive", "Polymerase acidic"),
            ("CTELKLSDY", "HLA-A*01:01", "Positive", "Nucleoprotein"),
            ("RGINDRNFI", "HLA-B*27:05", "Positive", "Nucleoprotein"),
        ],
        "HCV": [
            ("CINGVCWTV", "HLA-A*02:01", "Positive", "NS3"),
            ("KLVALGINA", "HLA-A*02:01", "Positive", "NS3"),
            ("YLLPRRGPRL", "HLA-A*02:01", "Positive", "Core"),
        ],
    }

    mock_list = peptides.get(virus_name, [("GLFYTRTGL", "HLA-A*02:01", "Positive", "Unknown")])
    records = []
    for seq, allele, label, protein in mock_list:
        records.append(
            {
                "linear_sequence": seq,
                "mhc_allele_name": allele,
                "qualitative_measure": label,
                "source_molecule": protein,
            }
        )
    return records


def is_valid_peptide(seq: str, min_len: int = 8, max_len: int = 11) -> bool:
    if not seq or pd.isna(seq):
        return False
    seq = str(seq).strip()
    # Reject non-ASCII BEFORE upper-casing. str.upper() maps some non-ASCII letters
    # onto amino-acid codes (U+0131 -> "I") and can change the length (U+00DF ->
    # "SS"), so checking the upper-cased string accepted residues the input never
    # contained. Found by fuzz/fuzz_is_valid_peptide.py.
    if not seq.isascii():
        return False
    seq = seq.upper()
    if not (min_len <= len(seq) <= max_len):
        return False
    return all(aa in STANDARD_AA for aa in seq)


def clean_and_pool_epitopes(records: List[Dict[str, Any]]) -> pd.DataFrame:
    """
    Standardize, vote-resolve duplicates, and format input records.
    """
    cleaned = []
    for rec in records:
        seq = rec.get("linear_sequence")
        if not seq or not is_valid_peptide(seq):
            continue

        raw_label = rec.get("qualitative_measure", "")
        if not raw_label:
            continue
        val = str(raw_label).strip().lower()
        label = (
            1
            if val.startswith("positive") or "positive" in val
            else (0 if "negative" in val else None)
        )
        if label is None:
            continue

        allele = str(rec.get("mhc_allele_name", "Unknown")).strip()
        cleaned.append(
            {
                "peptide": sanitize_csv_string(seq.upper()),
                "label": label,
                "allele": sanitize_csv_string(allele),
                "protein": sanitize_csv_string(rec.get("source_molecule", "Unknown")),
            }
        )

    if not cleaned:
        return pd.DataFrame(columns=["peptide", "label", "allele", "protein"])

    df = pd.DataFrame(cleaned)
    resolved_labels = df.groupby("peptide")["label"].mean().apply(lambda x: 1 if x >= 0.5 else 0)

    meta = df.drop_duplicates("peptide")[["peptide", "allele", "protein"]]
    result = meta.merge(resolved_labels.reset_index(), on="peptide")
    return result


def load_proteome_peptides(fasta_path: Path, min_len: int = 8, max_len: int = 11) -> List[str]:
    """
    Parse a proteome FASTA and slice it into overlapping peptides of target lengths.
    """
    if not fasta_path.exists():
        logger.warning(
            f"Proteome file {fasta_path} not found. Decoy generation will bypass sequence slicing."
        )
        return []

    peptides = set()
    current_seq: list[str] = []
    with open(fasta_path, "r") as f:
        for line in f:
            if line.startswith(">"):
                if current_seq:
                    seq_str = "".join(current_seq)
                    for length in range(min_len, max_len + 1):
                        for i in range(len(seq_str) - length + 1):
                            pep = seq_str[i : i + length]
                            if all(aa in STANDARD_AA for aa in pep):
                                peptides.add(pep)
                    current_seq = []
            else:
                current_seq.append(line.strip().upper())

        if current_seq:
            seq_str = "".join(current_seq)
            for length in range(min_len, max_len + 1):
                for i in range(len(seq_str) - length + 1):
                    pep = seq_str[i : i + length]
                    if all(aa in STANDARD_AA for aa in pep):
                        peptides.add(pep)

    return list(peptides)


def generate_decoys(
    pos_peptides: List[str],
    proteome_peptides: List[str],
    target_alleles: List[str],
    decoy_ratio: float = 1.0,
    allow_mutated_fallback: bool = True,
) -> List[Tuple[str, str, int]]:
    """
    Draw label-0 decoys from proteome peptides that do not overlap pos_peptides.

    A candidate is dropped if it equals, contains or is contained in any entry of
    pos_peptides. Up to int(len(pos_peptides) * decoy_ratio) of the rest are taken
    in a seeded shuffle, each paired with an allele drawn from target_alleles. No
    binding prediction is made, so decoys are not selected for MHC binding.

    If no candidate survives, each entry of pos_peptides is mutated at residue 4
    (to A, or to K if it is already A) and those mutants become the decoys. With
    allow_mutated_fallback=False that case raises VerifyIngestionError instead.
    """
    pos_set = set(pos_peptides)
    candidates = [p for p in proteome_peptides if p not in pos_set]

    non_overlapping = []
    for cand in candidates:
        has_overlap = False
        for pos in pos_peptides:
            if cand in pos or pos in cand:
                has_overlap = True
                break
        if not has_overlap:
            non_overlapping.append(cand)

    if not non_overlapping:
        if not allow_mutated_fallback:
            raise VerifyIngestionError(
                f"None of the {len(proteome_peptides)} proteome peptides is free of "
                f"overlap with the {len(pos_peptides)} cohort epitopes (each equals, "
                "contains or is contained in one), so no decoy can be drawn; mutating "
                "epitopes into decoys is refused."
            )
        logger.warning(
            "No safe non-overlapping proteome candidates found. Generating mutated decoys."
        )
        for pos in pos_peptides:
            mutated = list(pos)
            mutated[3] = "A" if mutated[3] != "A" else "K"
            non_overlapping.append("".join(mutated))

    target_count = int(len(pos_peptides) * decoy_ratio)
    decoys = []
    rng = np.random.default_rng(seed=42)

    shuffled_cands = list(non_overlapping)
    rng.shuffle(shuffled_cands)

    selected_count = 0
    for cand in shuffled_cands:
        if selected_count >= target_count:
            break
        allele = rng.choice(target_alleles)
        decoys.append((cand, allele, 0))
        selected_count += 1

    return decoys


def process_target(target_name: str, config: Dict[str, Any], data_dir: Path, mock: bool = False):
    """
    Runs extraction, cleaning, and decoy compilation for a configured virus.

    Real mode (mock=False) fails closed for this target: it raises
    VerifyIngestionError, before creating the output directory or writing the
    output file, when a fetch fails, when no record survives cleaning or none is
    labelled positive, or when the proteome FASTA is missing, yields no peptide or
    yields only peptides that overlap the epitopes. It never falls back to
    extract_mock_data, whose rows would carry no mock marker in the written cohort,
    and never mutates epitopes into decoys. Mock data and mutated decoys are
    produced only when mock=True is asked for.

    Failing closed writes no file and deletes none: a cohort already at this
    target's validation_out path from an earlier run is left exactly as it is, so
    the caller is responsible for discarding a cohort a pre-fix real-mode run may
    have filled with mock peptides.
    """
    logger.info(f"=== Starting Ingestion for {target_name} ===")
    tax_id = config["taxonomy_id"]
    target_alleles = config.get("mhc_alleles", ["HLA-A*02:01"])

    records = []
    if mock:
        records = extract_mock_data(target_name, tax_id)
    else:
        records += query_iedb_rest(tax_id)
        records += query_vdjdb_cached(tax_id, data_dir)
        if not records:
            raise VerifyIngestionError(
                f"No records fetched for {target_name} (TaxID {tax_id}) from IEDB or "
                "VDJdb. Real-mode ingestion writes nothing rather than a mock cohort; "
                "use --mock for an offline run."
            )

    pos_df = clean_and_pool_epitopes(records)
    if not mock and pos_df.empty:
        raise VerifyIngestionError(
            f"{len(records)} records were fetched for {target_name} (TaxID {tax_id}) but "
            "none survived cleaning (peptide length 8-11, standard residues, a "
            "positive/negative label). Real-mode ingestion writes nothing."
        )
    n_positive = int((pos_df["label"] == 1).sum())
    if not mock and n_positive == 0:
        raise VerifyIngestionError(
            f"None of the {len(pos_df)} epitopes cleaned for {target_name} (TaxID "
            f"{tax_id}) is labelled positive, and a cohort with no positives cannot be "
            "evaluated. Real-mode ingestion writes nothing."
        )
    logger.info(
        f"Ingested {len(pos_df)} epitopes for {target_name} ({n_positive} labelled "
        f"positive, {len(pos_df) - n_positive} negative)."
    )

    fasta_path = Path(config.get("proteome_fasta", ""))
    if not mock and not fasta_path.is_file():
        raise VerifyIngestionError(
            f"No proteome FASTA file at {fasta_path} for {target_name} (a relative path "
            "resolves against the working directory). Real-mode decoys come only from "
            "the proteome, so ingestion writes nothing rather than mutating epitopes "
            "into decoys."
        )
    proteome_peptides = load_proteome_peptides(fasta_path)
    if not mock and not proteome_peptides:
        raise VerifyIngestionError(
            f"The proteome FASTA {fasta_path} for {target_name} yields no 8-11 residue "
            "peptide of standard amino acids, so no decoy can be drawn from it. "
            "Real-mode ingestion writes nothing."
        )

    decoy_list = generate_decoys(
        pos_df["peptide"].tolist(),
        proteome_peptides,
        target_alleles,
        decoy_ratio=1.0,
        allow_mutated_fallback=mock,
    )

    decoy_df = pd.DataFrame(decoy_list, columns=["peptide", "allele", "label"])
    decoy_df["protein"] = "Decoy"

    final_df = pd.concat([pos_df, decoy_df], axis=0).reset_index(drop=True)
    out_path = Path(config.get("validation_out", f"results/verify/{target_name}_verify.csv"))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_df.to_csv(out_path, index=False)
    logger.info(f"Dataset compiled and written to: {out_path} ({len(final_df)} rows).")


def main():
    """Run every configured target in config order.

    Failure is per target: the first target whose real-mode ingestion fails closed
    logs the reason and exits 1, so targets earlier in the file keep the cohorts
    they wrote and targets after it are not attempted. Nothing is deleted, here or
    in process_target.
    """
    if len(sys.argv) < 2:
        print("Usage: python iedb_multi_virus_extractor.py <targets.json> [--mock]")
        sys.exit(1)

    json_path = Path(sys.argv[1])
    mock_mode = "--mock" in sys.argv

    if not json_path.exists():
        print(f"Error: Configuration file {json_path} not found.")
        sys.exit(1)

    with open(json_path, "r") as f:
        config_matrix = json.load(f)

    data_dir = Path("data/verify")
    data_dir.mkdir(parents=True, exist_ok=True)

    for target_name, config in config_matrix.get("viruses", {}).items():
        try:
            process_target(target_name, config, data_dir, mock=mock_mode)
        except VerifyIngestionError as e:
            logger.error(f"Ingestion for {target_name} failed closed: {e}")
            sys.exit(1)


if __name__ == "__main__":
    main()
