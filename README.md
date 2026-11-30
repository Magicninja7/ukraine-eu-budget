# What would Ukraine get from the EU budget?

Policy brief, technical appendix and replication files.

Jan Ptaszek (2026). Zenodo. [doi:10.5281/zenodo.24657039](https://doi.org/10.5281/zenodo.24657039). Licence: CC BY 4.0.

The Zenodo record is the version of record; this repository mirrors it.

## Contents

| Folder | Content |
|---|---|
| `paper/` | LaTeX sources of the policy brief and the technical appendix, the bibliography, and the PDFs |
| `replication/` | `replicate.py`, input data and generated output; see [`replication/README.md`](replication/README.md) |

## Reproduce the numbers

```
cd replication
python3 replicate.py
```

Python 3.8 or later, standard library only. Expected output: `327 checks, 327 pass, 0 fail`.

## Build the PDFs

Compile both `.tex` files in `paper/` with XeLaTeX. The appendix also needs BibTeX:

```
cd paper
xelatex Ukraine_EU_budget_short_v10.tex
xelatex supplementary_material_v10.tex && bibtex supplementary_material_v10 && xelatex supplementary_material_v10.tex && xelatex supplementary_material_v10.tex
```

## Changes

**v10 (30 November 2026).** Corrections only; no results changed.
- Short brief, Figure 2: redrawn. Each way of counting aid (grants only, reference case, all civilian loans, with the defence loan) is shown as its floor-to-cap range against the formula result; the old figure set one case's floor beside another case's cap.
- Technical appendix, Appendix 10: the cross-reference to Figure 2 listed €55bn, a figure the report does not use; it now lists the values the figure shows.
- Technical appendix, Table 10.1: added the reference-case row for 2021–27 (B = €67.8bn, cap €71.2bn) and noted the defence-loan case (B = €186.1bn, cap €195.4bn).
