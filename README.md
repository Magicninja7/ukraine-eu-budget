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
xelatex Ukraine_EU_budget_short_v9.tex
xelatex supplementary_material_v9.tex && bibtex supplementary_material_v9 && xelatex supplementary_material_v9.tex && xelatex supplementary_material_v9.tex
```
