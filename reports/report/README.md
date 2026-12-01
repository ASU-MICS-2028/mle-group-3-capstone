# Technical report (IEEE style)

Owner: Kobina (E7, #22) · Reviewer: Eric · Draft due: **Fri 4 Dec** (clinic) · Final: Fri 11 Dec

The brief asks for an 8–12 page report in IEEE conference style. This folder is the LaTeX source
(`IEEEtran` class). Each section is its own file so everyone can write at the same time without
merge conflicts.

## Build

- **Overleaf (easiest):** on GitHub, open branch `ethics/ieee-report` → Code → Download ZIP.
  Unzip, then zip **only** the `reports/report/` folder (so `main.tex` is at the top of the zip).
  In Overleaf: New Project → Upload Project → choose that zip. Menu → Main document: `main.tex`;
  Compiler: pdfLaTeX. `IEEEtran` is built in. When figures are added, upload `reports/figures/`
  into the project as a folder named `figures` (`\graphicspath` looks in both places).
  Until a section cites something, BibTeX warns "I found no \citation commands"; the PDF still builds.
- **Locally:** `cd reports/report && latexmk -pdf main.tex` (needs a TeX distribution with
  `IEEEtran`, e.g. TeX Live).

The PDF is not committed; it is attached to the release or shared with the lecturer.

## Who writes what

Owners come from `TASKS.md` §4. Each file starts with its owner and a length budget.

| File | Section | Owner | Budget |
|---|---|---|---|
| `sections/00_abstract.tex` | Abstract | All (Kobina assembles) | ~150 words |
| `sections/01_introduction.tex` | Introduction | Eric | 0.75 p |
| `sections/02_related_work.tex` | Related work (LO7) | Kobina coordinates; one paragraph per lead | 0.75 p |
| `sections/03_problem_formulation.tex` | Problem formulation & cost matrix | Eric | 1 p |
| `sections/04_data_pipeline.tex` | Data & pipeline | Clifford | 1.5 p |
| `sections/05_methods.tex` | Methods (with derivations) | Mubarak | 2 p |
| `sections/06_results.tex` | Results & diagnostics | Mubarak | 2 p |
| `sections/07_discussion_ethics.tex` | Discussion incl. ethical & fairness review | Kobina (ethics), Mubarak | 1.5 p |
| `sections/08_limitations.tex` | Limitations | Eric | 0.5 p |
| `sections/09_conclusion.tex` | Conclusion | All | 0.25 p |
| `sections/10_reproducibility.tex` | Reproducibility statement | Clifford + Mubarak (with D6, #6) | 0.25 p |
| `sections/11_ai_use.tex` | AI-use declaration | All (Kobina assembles) | short |
| `sections/12_appendix.tex` | Appendix | All | — |
| `references.bib` | References | Everyone adds; Kobina checks | — |

The budgets add up to about 10 pages, leaving room for figures.

## Rules for every section

1. **Own words.** Replace every `\YOURWORDS{...}` (shown in red in the PDF) with your own
   writing. Before submission, `grep -rn YOURWORDS reports/report/sections/` must return nothing.
2. **Every number has a source.** End each line that states a result with a comment naming where
   it came from:
   ```latex
   The final model caught 0.60 of unhealthy days. % src: reports/results_final.csv (notebooks/05_final.ipynb)
   ```
   Then run `python scripts/check_report_sources.py`. It lists lines that state a number with no
   `% src:` comment (it ignores names like PM2.5, years, labels and sizes). It cannot check that
   the cited file really holds the number, so the reviewer still spot-checks.
3. **Every reference is real and read.** `references.bib` marks each entry `checked` or `VERIFY`.
   Before citing a `VERIFY` entry, confirm its details against the paper and change the note.
4. **Figures** come from `reports/figures/` and are made by a script or notebook; the caption says
   which.

## Related work plan (LO7: 3–5 choices grounded in papers)

| Our choice | Candidate papers in `references.bib` | Paragraph owner |
|---|---|---|
| Split by season, rolling folds, block bootstrap | `bergmeir2012cv`, `cerqueira2020evaluating`, `kunsch1989jackknife` | Mubarak |
| Recall/precision/PR-AUC, not accuracy; Brier skill for the chance | `saito2015precision`, `brier1950verification` | Mubarak |
| Label wording and sensitivity check for low-cost sensor bias | `raheja2023accra`, `barkjohn2021purpleair` | Clifford / Kobina |
| Harmattan as the driver of bad-air days; split keeps a whole season | `alli2021accra` | Clifford |
| Datasheet and model card | `gebru2021datasheets`, `mitchell2019modelcards` | Kobina |

## Assembly checklist (Kobina)

- [ ] Every section file has text from its owner by Thu 3 Dec
- [ ] `check_report_sources.py` reports 0 lines
- [ ] No `YOURWORDS` left
- [ ] No `VERIFY` left in `references.bib` for any cited entry
- [ ] 8–12 pages in the PDF
- [ ] AI-use declaration present
- [ ] PDF shared before the clinic (Fri 4 Dec)

---

**AI-use declaration (for this folder's set-up):** [YOUR WORDS: e.g. "Claude Code set up the LaTeX
skeleton, the source-check script and the candidate reference list; Kobina checked each reference
and every section is written by its owner."]
