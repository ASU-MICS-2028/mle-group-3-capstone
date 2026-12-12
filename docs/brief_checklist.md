# Brief and rubric: where each item is

Each line of the ICS553 Final Project brief (§5 deliverables, §7 rubric, §9 AI policy) and the
place in this repository that answers it.

## Assessment rubric (100 points)

| Criterion | Points | Evidence |
|---|---|---|
| A. Problem framing | 10 | `docs/problem_framing.md` (decision-maker, decision, label, cost of each error); the report's Problem Formulation and Cost Matrix section; every chosen number explained in `docs/numbers_and_choices.md` |
| B. Presentation | 10 | `reports/presentation/AirWatch_Accra_talk.pptx` (17 slides, every member presents a section, references slide, AI-use declaration on the last slide) |
| C. Technical understanding | 20 | Two derivations (logistic regression gradient, Gini split) in the report's Methods section, checked against the fitted models by `scripts/check_derivations.py` (`reports/derivation_checks.json`); leakage audit `docs/leakage_check.md` |
| D. Technical report | 20 | `reports/report/AirWatch_Accra_technical_report.pdf` (8 pages, IEEE format, all sections below); every number tagged with its source and checked by `scripts/check_report_sources.py` |
| E. Code submission | 20 | `README.md` (end-to-end reproduction), `requirements.txt`, `scripts/run_all.sh`, `src/`, notebooks 01 to 06, 132 tests run by GitHub Actions (`.github/workflows/tests.yml`) |
| F. Deployment and usable artefact | 10 | Website https://asu-mics-2028.github.io/mle-group-3-capstone/ (live page refreshed every 3 hours), Streamlit app `app/app.py`, plain-language `docs/user_guide.md` |
| G. Process and contribution | 10 | Pull request and review history on GitHub, closed issues, `reports/contributions/` (one statement per member) |

## Learning outcomes

| LO | Brief asks for | Evidence |
|---|---|---|
| LO1 | Decision, label, cost of errors, task type | `docs/problem_framing.md`, report Problem Formulation section |
| LO2 | Reproducible pipeline to a basic deployment | `scripts/run_all.sh`, `src/`, website and app |
| LO3 | Derive two methods we use | Report Methods section, `scripts/check_derivations.py` |
| LO4 | Right metrics, diagnostics, honest validation, uncertainty | PR-AUC and recall, season split, 13 rolling folds, week-block bootstrap intervals (`reports/results_final_ci.csv`), `notebooks/06_diagnostics.ipynb` |
| LO5 | Datasheet, model card, disaggregated metrics, harm analysis, regulation, a mitigation | `docs/datasheet.md`, `docs/model_card.md`, `docs/fairness.md` §2 (by site and season) and §2.3 (per-site threshold mitigation), `docs/regulatory.md` |
| LO6 | Report, user-facing explainer, talk | Report PDF, website "why this forecast" panel, `docs/user_guide.md`, slides |
| LO7 | Ground methodological choices in the literature | Report Related Work section; sources for each choice in `docs/numbers_and_choices.md` |

## Required report sections (brief §5)

- [x] Abstract
- [x] Introduction
- [x] Related work
- [x] Problem formulation and cost matrix
- [x] Data and pipeline
- [x] Methods, with two derivations
- [x] Results and diagnostics
- [x] Discussion, including the ethical and fairness review
- [x] Limitations
- [x] Conclusion
- [x] Reproducibility statement
- [x] AI-use declaration
- [x] References
- [x] Appendix

## Other deliverables

- [x] Ethics pack: datasheet, model card, disaggregated fairness results, proxy analysis
  (`docs/fairness.md` §3), regulatory mapping
- [x] `data/README.md`: where the data come from and their licences; no private data committed
- [x] Deployment artefact and slides
- [x] AI-use declaration in the brief's format in the README, the report and the slides
- [x] Contribution statements, one per member (`reports/contributions/`)
