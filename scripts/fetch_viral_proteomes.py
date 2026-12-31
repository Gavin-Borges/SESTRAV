"""
Download authoritative UniProt FASTA sequences for SESTRAV viral proteome panels.

Writes to data/proteomes/ following the same naming convention used by the
existing HPV and EBV panels.  Run once before using a new panel config:

    python scripts/fetch_viral_proteomes.py [--output-dir data/proteomes]
    python scripts/fetch_viral_proteomes.py --panels HIV1_HXB2_panel4 SARSCOV2_wuhan1_panel4

UniProt accessions are pinned to reviewed (Swiss-Prot) entries and logged to
a provenance JSON alongside each FASTA so reruns can confirm the source.

Supported panels
----------------
HBV_ayw_panel4        Hepatitis B virus genotype D (ayw) - 4 proteins
HCV_1a_panel4         Hepatitis C virus genotype 1a (H77) - 4 proteins
HIV1_HXB2_panel4      HIV-1 clade B reference strain HXB2 - 4 proteins
SARSCOV2_wuhan1_panel4  SARS-CoV-2 Wuhan-1 (Hu-1) - 4 proteins
IAV_PR8_panel4        Influenza A virus A/Puerto Rico/8/1934 (H1N1) - 4 proteins
CMV_AD169_panel4      Human cytomegalovirus strain AD169 - 4 proteins
DENV2_NGC_panel1      Dengue virus type 2, strain 16681-PDK53 - 1 polyprotein

Every fetched record is verified against the expectation recorded beside its
accession below, on four independent axes - returned accession, gene, residue
count and NCBI taxon - BEFORE anything is written. A mismatch raises and writes
nothing. The provenance sidecar records what came back as well as what was asked
for, so a future reader can tell a request from a result. The taxon axis is the
one that matters most: an accession can carry the documented gene and the
documented length and still be the wrong organism or strain, which is how
P03437 (A/Aichi/2/1968 H3N2) sat in a panel documented as PR8 H1N1.
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_SCRIPT_DIR)
sys.path.insert(0, _SCRIPT_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import _ssl_fix  # noqa: F401, E402 - patch SSL before any network calls

from src.artifact_integrity import ArtifactIntegrityError  # noqa: E402

UNIPROT_FASTA_URL = "https://rest.uniprot.org/uniprotkb/{accession}.fasta"

# ---------------------------------------------------------------------------
# Panel definitions - each entry is (uniprot_accession, protein_short_name, expected)
#
# `expected` records what the returned record must carry, measured from the
# shipped FASTA on 2026-12-31 and checked by verify_record() on every fetch:
#   gene   - the GN= value UniProt returns, or None where the entry carries none
#            (the HCV fragments and the DENV polyprotein genuinely have no GN=,
#            so a required gene there would fail a correct fetch)
#   length - residue count
#   taxon  - the OX= NCBI taxon id; a panel may legitimately span more than one
# ---------------------------------------------------------------------------

HBV_AWY_PANEL4 = [
    # The panel name says ayw; two of the four records are not. Documented in
    # antigen_accessions.md section 3 and left as shipped - the corpus was cut from these.
    ("P03147", "HBcAg", {"gene": "C", "length": 183, "taxon": "10419"}),
    # Core antigen (capsid) - genotype D subtype adw, NOT "genotype A ayw" as
    # this comment claimed until 2026-12-31
    ("P03165", "HBx", {"gene": "X", "length": 154, "taxon": "490133"}),
    # X protein (transcriptional transactivator), genotype D subtype ayw
    ("P03138", "HBsAg_S", {"gene": "S", "length": 389, "taxon": "490133"}),
    # Small surface antigen (a-determinant bearer), genotype D subtype ayw
    ("P03157", "HBpol", {"gene": "P", "length": 843, "taxon": "489468"}),
    # Polymerase / reverse transcriptase - genotype C subtype ad
]

HCV_1A_PANEL4 = [
    # No entry here carries a GN= field, so gene is None throughout by necessity.
    # Three of four are not genotype 1a; documented in antigen_accessions.md section 4.
    ("P26664", "Core", {"gene": None, "length": 3011, "taxon": "11104"}),
    # Genome polyprotein, genotype 1a (H77); Core/NS regions are contiguous
    ("O92972", "NS3", {"gene": None, "length": 3010, "taxon": "420174"}),
    # Genome polyprotein, genotype 1b (HC-J4); best-reviewed NS3 source
    ("O92975", "NS5A", {"gene": None, "length": 2864, "taxon": "3052230"}),
    # Genome polyprotein fragment, Hepacivirus hominis; NS5A region
    ("O92976", "NS5B", {"gene": None, "length": 2864, "taxon": "3052230"}),
    # Genome polyprotein fragment, Hepacivirus hominis; NS5B/polymerase region
]


# HIV-1 clade B reference strain HXB2 (GenBank K03455).
# Gag and Env are the dominant CD8+ T-cell targets; Pol and Nef are well-studied.
# Clade B is predominant in North America/Western Europe. Clade C (Sub-Saharan Africa,
# South Asia) shows ~10 % amino-acid divergence - predictions carry additional uncertainty
# when applied to non-clade-B populations. See antigen_accessions.md §5 for full caveats.
HIV1_HXB2_PANEL4 = [
    ("P04591", "Gag", {"gene": "gag", "length": 500, "taxon": "11706"}),
    # Gag polyprotein (MA, CA, p24, NC) - dominant CD8 target
    ("P04585", "Pol", {"gene": "gag-pol", "length": 1435, "taxon": "11706"}),
    # Pol polyprotein (PR, RT, RNase H, IN) - UniProt returns GN=gag-pol, not "pol"
    ("P04601", "Nef", {"gene": "nef", "length": 206, "taxon": "11706"}),
    # Negative factor - accessory protein, strong CD8 target
    ("P04578", "Env", {"gene": "env", "length": 856, "taxon": "11706"}),
    # Envelope glycoprotein gp160 (gp120 + gp41)
]

# SARS-CoV-2 Wuhan-1 reference (Hu-1; GenBank MN908947).
# Spike/N/M/ORF3a are the primary CD8+ T-cell targets documented in IEDB.
# Omicron BA.2+ has >30 Spike mutations that may reduce cross-reactivity with
# Wuhan-1-derived predictions. See antigen_accessions.md §6.
SARSCOV2_WUHAN1_PANEL4 = [
    ("P0DTC2", "Spike", {"gene": "S", "length": 1273, "taxon": "2697049"}),
    # Surface glycoprotein (S / ORF2) - 1273 AA
    ("P0DTC9", "N", {"gene": "N", "length": 419, "taxon": "2697049"}),
    # Nucleocapsid phosphoprotein (N / ORF9) - highly conserved
    ("P0DTC5", "M", {"gene": "M", "length": 222, "taxon": "2697049"}),
    # Membrane glycoprotein (M / ORF5) - conserved CD8 target
    ("P0DTC3", "ORF3a", {"gene": "3a", "length": 275, "taxon": "2697049"}),
    # Accessory protein 3a - pore-forming, immunogenic; UniProt returns GN=3a
]

# Influenza A virus: MIXED SUBTYPE, despite the panel name.
# NP, M1 and PB1-F2 are A/Puerto Rico/8/1934 (PR8; H1N1, taxon 211044).
# The HA is NOT. It is A/Aichi/2/1968 (H3N2, taxon 387139).
# Corrected 2026-12-31: this comment previously said "HA is strain-specific and
# will not generalize to H3N2", and the accession line said "H1N1 subtype only".
# Both were the wrong way round - the shipped HA *is* the H3N2 one, and the
# corpus was cut from it. The record was never mislabelled by UniProt; the
# documentation was written from the file without checking which strain it held,
# which is why its gene (HA) and length (566) both matched and nothing caught it.
# NP and M1 are cross-strain conserved - the basis for universal flu vaccine proposals.
# See antigen_accessions.md §7.
IAV_PR8_PANEL4 = [
    ("P03466", "NP", {"gene": "NP", "length": 498, "taxon": "211044"}),
    # Nucleoprotein - dominant, cross-strain conserved CD8 target. PR8.
    ("P03485", "M1", {"gene": "M", "length": 252, "taxon": "211044"}),
    # Matrix protein 1 - highly conserved CD8 target. PR8. UniProt returns GN=M.
    ("P03437", "HA", {"gene": "HA", "length": 566, "taxon": "387139"}),
    # Hemagglutinin - A/Aichi/2/1968 H3N2, NOT PR8. Predictions from it are
    # H3-specific. The taxon expectation is the only axis that distinguishes it.
    ("P0C0U1", "PB1F2", {"gene": "PB1", "length": 87, "taxon": "211044"}),
    # PB1-F2 - pathogenicity factor, 87 AA (not 90, as this comment said until
    # 2026-12-31), giving 79 9-mer windows rather than the documented 83.
    # UniProt returns GN=PB1: PB1-F2 is the +1 reading frame of that gene.
]

# Human cytomegalovirus (HCMV) strain AD169.
# pp65 (UL83) is immunodominant in CMV-seropositive individuals; it drives the
# CMV-specific CD8+ T-cell pool that can reach 10-20 % of total CD8+ T-cells.
# IE1 (UL123) is the dominant target early in infection (lytic phase).
# See antigen_accessions.md §8.
CMV_AD169_PANEL4 = [
    ("P06725", "pp65", {"gene": "UL83", "length": 561, "taxon": "10360"}),
    # UL83 lower matrix phosphoprotein - immunodominant CD8 target
    ("P13202", "IE1", {"gene": "UL123", "length": 491, "taxon": "10360"}),
    # UL123 immediate-early antigen 1 - dominant lytic target
    ("P16790", "pp50", {"gene": "UL44", "length": 433, "taxon": "10360"}),
    # UL44 DNA polymerase processivity factor. The length expectation here is the
    # check that would have caught P16785 (UL48, 2241 aa) six months earlier.
    ("P06473", "gB", {"gene": "gB", "length": 906, "taxon": "10360"}),
    # UL55 envelope glycoprotein B - UniProt returns GN=gB, not the UL55 locus name
]

# Dengue virus type 2, strain 16681-PDK53 (taxon 31635).
# Corrected 2026-12-31: the three statements here previously called P29991 the
# "New Guinea C (NGC) reference strain". It is not. PDK-53 is the live-attenuated
# derivative of strain 16681, passaged in primary dog kidney cells, and 16681 is a
# different strain from NGC. 1,000 corpus rows carry database_source
# UniProt_DENV2_NGC_panel1 and were cut from this record, so the panel key and the
# filename are deliberately left alone - renaming them would break that join. What
# is corrected is the claim about which strain the sequence is.
# Polyprotein P29991 encodes all structural (C/prM/E) and non-structural
# (NS1-NS5) proteins.
# DENV-2 and DENV-3 share ~70% amino-acid identity; NS3/NS5 are most conserved
# across serotypes. Per-serotype divergence (~30%) means predictions carry
# additional uncertainty when applied to DENV-1/3/4 epitopes.
DENV2_NGC_PANEL1 = [
    (
        "P29991",
        "Polyprotein",
        {"gene": None, "length": 3391, "taxon": "31635"},
    ),  # Full polyprotein (C/prM/E/NS1/NS2A/NS2B/NS3/NS4A/NS4B/NS5), strain 16681-PDK53
]

PANELS = {
    "HBV_ayw_panel4": HBV_AWY_PANEL4,
    "HCV_1a_panel4": HCV_1A_PANEL4,
    "HIV1_HXB2_panel4": HIV1_HXB2_PANEL4,
    "SARSCOV2_wuhan1_panel4": SARSCOV2_WUHAN1_PANEL4,
    "IAV_PR8_panel4": IAV_PR8_PANEL4,
    "CMV_AD169_panel4": CMV_AD169_PANEL4,
    "DENV2_NGC_panel1": DENV2_NGC_PANEL1,
}


def fetch_fasta(accession: str, retries: int = 3, delay: float = 1.0) -> str:
    url = UNIPROT_FASTA_URL.format(accession=accession)
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:  # nosec B310
                return resp.read().decode("utf-8")
        except Exception as exc:
            print(f"  Attempt {attempt}/{retries} failed for {accession}: {exc}")
            if attempt < retries:
                time.sleep(delay * attempt)
    raise RuntimeError(f"Could not fetch {accession} after {retries} attempts.")


_ACCESSION_RE = re.compile(r"^>(?:sp|tr)\|([^|]+)\|")
_GENE_RE = re.compile(r"\bGN=(\S+)")
_TAXON_RE = re.compile(r"\bOX=(\S+)")
_ORGANISM_RE = re.compile(r"\bOS=(.*?)(?= OX=| GN=| PE=| SV=|$)")


def parse_uniprot_record(fasta_text: str) -> dict:
    """Read back what UniProt actually returned, from the bytes themselves.

    Returns accession, gene (None when the entry carries no GN=), taxon,
    organism and residue count. Every field comes from the response; nothing
    is carried over from the request, which is the whole point of this function.
    """
    lines = [line for line in fasta_text.strip().split("\n") if line.strip()]
    if not lines or not lines[0].startswith(">"):
        raise ArtifactIntegrityError("Response does not begin with a FASTA header line.")
    header = lines[0]
    accession_match = _ACCESSION_RE.match(header)
    if accession_match is None:
        raise ArtifactIntegrityError(f"Unparsable UniProt header: {header[:120]!r}")
    gene_match = _GENE_RE.search(header)
    taxon_match = _TAXON_RE.search(header)
    organism_match = _ORGANISM_RE.search(header)
    return {
        "accession": accession_match.group(1),
        "gene": gene_match.group(1) if gene_match else None,
        "taxon": taxon_match.group(1) if taxon_match else None,
        "organism": organism_match.group(1).strip() if organism_match else None,
        "length": sum(len(line.strip()) for line in lines[1:]),
    }


def verify_record(accession: str, short_name: str, expected: dict, returned: dict) -> None:
    """Fail loudly when the returned record is not the one the panel documents.

    Four independent axes, each reported separately so the message names its own
    cause. Gene and taxon are skipped only when the expectation is None, which
    means the entry genuinely carries no such field - never as a way to pass.
    """
    problems = []
    if returned["accession"] != accession:
        problems.append(
            f"accession: asked for {accession}, got {returned['accession']} "
            f"(a redirect or demerge has substituted a different record)"
        )
    expected_gene = expected.get("gene")
    if expected_gene is not None and returned["gene"] != expected_gene:
        problems.append(f"gene: documented GN={expected_gene}, returned GN={returned['gene']}")
    expected_length = expected.get("length")
    if expected_length is not None and returned["length"] != expected_length:
        problems.append(
            f"length: documented {expected_length} aa, returned {returned['length']} aa"
        )
    expected_taxon = expected.get("taxon")
    if expected_taxon is not None and returned["taxon"] != expected_taxon:
        problems.append(
            f"taxon: documented OX={expected_taxon}, returned OX={returned['taxon']} "
            f"(organism {returned['organism']!r})"
        )
    if problems:
        raise ArtifactIntegrityError(
            f"{accession} ({short_name}) does not match what this panel documents:\n  "
            + "\n  ".join(problems)
            + "\nNothing was written. Either the expectation in "
            "scripts/fetch_viral_proteomes.py is wrong, or the record has changed "
            "upstream. Do not relax the expectation to make this pass without "
            "establishing which."
        )


def build_panel_fasta(panel: list, panel_name: str, output_dir: str) -> str:
    """Download all proteins for a panel, concatenate into one FASTA file."""
    sequences = []
    sources = []
    for accession, short_name, expected in panel:
        print(f"  Fetching {accession} ({short_name})...")
        fasta = fetch_fasta(accession)
        returned = parse_uniprot_record(fasta)
        verify_record(accession, short_name, expected, returned)
        print(
            f"    verified: GN={returned['gene']} {returned['length']} aa "
            f"OX={returned['taxon']}"
        )
        # Ensure a blank line between entries
        sequences.append(fasta.rstrip("\n"))
        sources.append(
            {
                "accession": accession,
                "name": short_name,
                "expected": dict(expected),
                "returned": returned,
            }
        )

    out_path = os.path.join(output_dir, f"{panel_name}.fasta")
    with open(out_path, "w", newline="\n") as fh:
        fh.write("\n".join(sequences) + "\n")
    print(f"  Written: {out_path}")

    prov_path = os.path.join(output_dir, f"{panel_name}_provenance.json")
    provenance = {
        "panel": panel_name,
        "sources": sources,
        "fetched_utc": datetime.now(timezone.utc).isoformat(),
        "uniprot_base_url": UNIPROT_FASTA_URL,
    }
    with open(prov_path, "w") as fh:
        json.dump(provenance, fh, indent=2)
    print(f"  Provenance: {prov_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        default="data/proteomes",
        help="Directory to write FASTA and provenance files (default: data/proteomes)",
    )
    parser.add_argument(
        "--panels",
        nargs="+",
        choices=list(PANELS.keys()),
        default=list(PANELS.keys()),
        help="Which panels to fetch (default: all)",
    )
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    for panel_name in args.panels:
        print(f"\nFetching panel: {panel_name}")
        try:
            build_panel_fasta(PANELS[panel_name], panel_name, args.output_dir)
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(1)

    print("\nAll panels fetched successfully.")


if __name__ == "__main__":
    main()
