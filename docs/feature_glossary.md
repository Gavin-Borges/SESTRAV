# SESTRAV Feature Glossary

## 22-Feature Schema

SESTRAV extracts 22 features per peptide for immunogenicity prediction. Training uses 21 features (binding_score excluded); the full 22-feature set is available at inference.

### TCR Contact Positions

Positions p4-p8 are the peptide residues that face the T-cell receptor in the pMHC-TCR complex, following the Chowell et al. (2015) / PredIG convention.

| Position | Index Rule | 8-mer | 9-mer | 10-mer | 11-mer |
|----------|-----------|-------|-------|--------|--------|
| p4 | Fixed: index 3 | 3 | 3 | 3 | 3 |
| p5 | Fixed: index 4 | 4 | 4 | 4 | 4 |
| p6 | Fixed: index 5 | 5 | 5 | 5 | 5 |
| p7 | C-terminal: length - 3 | zero* | 6 | 7 | 8 |
| p8 | C-terminal: length - 2 | zero* | 7 | 8 | 9 |

*8-mers: p7 and p8 are both zero-imputed, but for DIFFERENT reasons. p7 would be
index 5, which is p6's own index, so it is rejected to avoid double-counting p6;
overlap is the correct reason for p7. p8 would be index 6, which on an 8-mer is an
ordinary interior residue: it does not collide with p6 (index 5) and it does not
reach the C-terminal anchor (index 7). Both of p8's own validity tests pass. p8 is
excluded only because the test for it in `get_tcr_positions()` (`src/features.py`)
begins with `p7_valid and`, so an invalid p7 drops p8 with it. The index values in
the table above are correct and are what the published features were built from;
the reason previously given here was wrong for p8, because it claimed overlap or
anchor contamination and neither applies.

**Interior residues that are never read.** p4-p6 are N-terminal-anchored while
p7-p8 are C-terminal-relative, so the two blocks stop being contiguous once the
peptide is longer than 9. The same index rules, read per length:

| Length | Indices read (0-based) | Interior indices never read |
|--------|------------------------|-----------------------------|
| 8 | 3, 4, 5 | 6 |
| 9 | 3, 4, 5, 6, 7 | none |
| 10 | 3, 4, 5, 7, 8 | 6 |
| 11 | 3, 4, 5, 8, 9 | 6, 7 |

"Interior" means at or after index 3 and below the C-terminal anchor at index
(length - 1). Indices 0-2 are the N-terminal region and sit outside the p4-p8
window by design. At every supported length (8 to 11) the C-terminal anchor
residue goes unread, which keeps anchor identity out of the TCR-contact
features; the `idx < length - 1` anchor test is applied to p7 and p8 only, so
this holds because of the supported lengths rather than because every position
is guarded. The 10-mer and 11-mer gaps are the documented behaviour of this
position convention, not a defect, and `src/features.py`'s module docstring
carries the same table.

### Properties at Each Position

| Feature | Scale | Range | Source |
|---------|-------|-------|--------|
| `p{4-8}_hydrophobicity` | Kyte-Doolittle | [-4.5, +4.5] | Kyte & Doolittle, 1982 |
| `p{4-8}_aromaticity` | Binary | {0, 1} | F, W, Y, H = 1; others = 0 |
| `p{4-8}_vdw_volume` | Van der Waals volume | [48, 163] Angstrom^3 | Zamyatnin, 1972 |
| `p{4-8}_charge` | Formal charge at pH 7 | {-1, 0, +1} | K/R = +1, D/E = -1, others = 0 |
| `p{4-8}_flexibility` | Vihinen flexibility | [0.904, 1.102] | Vihinen et al., 1994 |
| `p{4-8}_bulkiness` | Zimmerman bulkiness | [3.4, 21.67] | Zimmerman et al., 1968 |
| `p{4-8}_hydrophilicity`| Hopp & Woods | [-3.4, 3.0] | Hopp & Woods, 1981 |
| `p{4-8}_upward_prob` | Upward-facing proxy | [0.0, 0.9] | Structural alignment proxy |

### Global Features

| Feature | Description | Range |
|---------|-------------|-------|
| `binding_score` | MHCflurry presentation_score | [0, 1] (0 during training) |
| `peptide_length` | Amino acid count | {8, 9, 10, 11} |

### Feature Column Lists (Legacy 22-Feature Schema)

- `FEATURE_COLUMNS` (22): All features including binding_score
- `TRAIN_FEATURE_COLUMNS` (21): Excludes binding_score (used for legacy 21-feature model training)

## 30-Feature Schema (Legacy)

Replaces the single `binding_score` with 10 per-allele MHCflurry presentation scores: 20 physicochemical + 10 binding = 30 features. Superseded by feature_mode=31 as of 2026-06-18.

### Per-Allele Binding Features

| Feature | Allele | Source |
|---------|--------|--------|
| `bind_A0101` | HLA-A*01:01 | MHCflurry presentation_score |
| `bind_A0201` | HLA-A*02:01 | MHCflurry presentation_score |
| `bind_A0301` | HLA-A*03:01 | MHCflurry presentation_score |
| `bind_A1101` | HLA-A*11:01 | MHCflurry presentation_score |
| `bind_A2402` | HLA-A*24:02 | MHCflurry presentation_score |
| `bind_B0702` | HLA-B*07:02 | MHCflurry presentation_score |
| `bind_B0801` | HLA-B*08:01 | MHCflurry presentation_score |
| `bind_B2705` | HLA-B*27:05 | MHCflurry presentation_score |
| `bind_B3501` | HLA-B*35:01 | MHCflurry presentation_score |
| `bind_B4402` | HLA-B*44:02 | MHCflurry presentation_score |

- `FEATURE_COLUMNS_30` (30): 20 physicochemical + 10 per-allele binding

## 31-Feature Canonical Schema (Production Default)

The canonical production schema adds `peptide_length` to the 30-feature baseline. This closed the ablation gap between `full_31` (AUC-PR 0.864) and `combined_30` (AUC-PR 0.825) on the v3 dataset. `feature_mode: 31` is the config default as of 2026-06-18.

- `FEATURE_COLUMNS_31` (31): FEATURE_COLUMNS_30 + `peptide_length`
- Config: `feature_mode: 31`, trains `rf_31feature_integrated.joblib`

## 33-Feature Extended Schema (Antigen Processing Tier)

Adds two antigen processing columns to the 31-feature canonical baseline. **The claim that previously stood here - that these features "capture the proteasomal and TAP transport steps independently of the MHCflurry presentation_score" - is RETRACTED (2026-08-10, `docs/claims_register.md` D18):** the shipped values are mock, so they capture no proteasomal or transport step at all. See the disclosure below the table.

| Feature | Tool | Reference | Range |
|---------|------|-----------|-------|
| `netchop_score` | **MOCK** C-terminal cleavage score (named for NetChop 3.1; **not** its output - D18) | Nielsen et al., *Protein Sci* 2005;14(11):2759-2763 - cited for the mechanism the mock imitates, NOT as the source of these values | [0, 1] |
| `tap_score` | **MOCK** TAP transport score (named for TAPreg; **not** its output - D18) | Doytchinova et al., *BMC Bioinformatics* 2004;5:48 - as above | [0, ~1] |

> **Disclosure (2026-08-10, `docs/claims_register.md` D18).** The shipped
> `data/antigen_processing_cache.csv` contains locally generated mock values, not NetChop 3.1 or
> TAPreg output: `scripts/precompute_antigen_processing.py` calls both predictors with
> `mock_fallback=True`, which skips the real API entirely. The values come from a hand-coded
> hydrophobic/basic cleavage rule plus a per-process `hash()` jitter, so they are **not reproducible
> across runs**, and their feature importances must not be read as evidence for the cleavage or
> transport biology the generator already assumes. `docs/limitations_statement_v1.md` points readers
> to this glossary as the disclosure site, which is why the disclosure now lives here.

- `FEATURE_COLUMNS_33` (33): FEATURE_COLUMNS_31 + `netchop_score` + `tap_score`
- Config: `feature_mode: 33`, requires `antigen_processing_cache_path` (built by `scripts/precompute_antigen_processing.py`)
- Missing scores are median-imputed at training time via `load_antigen_processing_cache()` in `src/features.py`

## 50-Feature Expanded Schema

The expanded schema (`FEATURE_COLUMNS_50`) utilizes all 8 properties at each of the 5 TCR contact positions (40 physicochemical features) plus the 10 per-allele binding scores. It is available as a configurable track for experimental model training.

## 166-Feature Allele-Aware Schema

The allele-aware schema (`FEATURE_COLUMNS_ALLELE`) builds on the 30-feature legacy base by appending 136 HLA pocket pseudo-sequence features (34 canonical pocket residues x 4 properties: hydrophobicity, aromaticity, volume, charge). This enables pan-allele training methodologies.

All lists are defined in `src/features.py` and imported by all downstream modules.

## Ablation Study Feature Groups

The following feature groups are defined in `src/ablation_study.py` for systematic evaluation of feature contributions:

| Group | Count | Composition |
|-------|-------|-------------|
| `physico_20` | 20 | TCR-contact physicochemical features only (p4-p8 x 4 properties) |
| `binding_10` | 10 | Per-allele MHC binding features only |
| `sestrav_21` | 21 | physico_20 + peptide_length (legacy training track) |
| `combined_30` | 30 | physico_20 + binding_10 (legacy comparator track) |
| `full_31` | 31 | combined_30 + peptide_length |

## Evaluation Metrics

All metrics are computed by `src/evaluate_metrics.py`. The `evaluate()` function returns a 10-key dictionary:

**Core metrics (used in all reports):**
- `auc_roc` - Area Under the ROC Curve
- `auc_pr` - Area Under the Precision-Recall Curve (primary metric)
- `issr_10` - Immune-Stimulating Success Rate at top 10%: the fraction of the
  top-10%-ranked peptides that are true positives. This is precision within the top
  decile, not recall of all positives, and is numerically identical to `precision_10`
  (`precision_at_k` in `src/evaluate_metrics.py` calls `issr_at_k` directly).
- `issr_25` - ISSR at top 25%, same definition applied to the top quartile

**Extended metrics (added in v2.0):**
- `precision_10`, `precision_25` - Precision at top 10%/25%
- `recall_10`, `recall_25` - Recall captured at top 10%/25%
- `ndcg_10`, `ndcg_25` - Normalized DCG at top 10%/25%

## Feature Migration Table

| Mode | Feature count | CLI flag | Config value | Status | Notes |
|------|--------------|---------|--------------|--------|-------|
| 21 | 21 | `--feature-mode 21` | `feature_mode: 21` | Legacy | Sequence-only (physico_20 + peptide_length); v1 dataset |
| 30 | 30 | `--feature-mode 30` | `feature_mode: 30` | Legacy | physico_20 + binding_10; superseded by 31 |
| **31** | **31** | `--feature-mode 31` | `feature_mode: 31` | **Canonical** | 30 + peptide_length; AUC-PR 0.864 on v3 ablation |
| 33 | 33 | `--feature-mode 33` | `feature_mode: 33` | Extended (cache required) | 31 + netchop_score + tap_score; cache built by precompute script |
| 50 | 50 | `--feature-mode 50` | `feature_mode: 50` | Experimental | Expanded physico (40) + binding_10 |
| 166 | 166 | `--feature-mode 166` | `feature_mode: 166` | Experimental | 30 + 136 HLA pocket pseudo-seq; allele-aware |
