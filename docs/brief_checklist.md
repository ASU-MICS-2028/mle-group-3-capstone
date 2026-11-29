# Brief and rubric checklist (internal)

Internal planning aid, not a submitted deliverable. Source: the ICS553 Final Project brief
(`ICS553_Final_Project.pdf`, shared by the lecturer). Check the PDF itself before relying on
any line here.

## Key dates

| Date | Milestone | Expected by then |
|---|---|---|
| Fri 20 Nov | Mid-check | Data in hand, EDA done, baseline model running |
| Week 12 | — | Feature engineering, at least 4 models compared |
| Fri 4 Dec | Project clinic | Validation, fairness analysis, first full report draft |
| Fri 11 Dec | Code repo due | Repo, report draft, ethics pack, artefact complete |
| 14–18 Dec | Presentations | Slides, live defence, final report |

## Assessment rubric (100 points = 40% of the course)

| Criterion | Points | Main evidence in this repo | Issues |
|---|---|---|---|
| A. Problem framing | 10 | `docs/problem_framing.md`, report Problem formulation & cost matrix | #23, #24 |
| B. Presentation | 10 | Slides, six slots, every member speaks | #32 |
| C. Technical understanding | 20 | Oral defence: everyone explains the whole system and both derivations | #15, #32 |
| D. Technical report | 20 | 8–12 page IEEE-style PDF with every required section (below) | #22, #31 |
| E. Code submission | 20 | README that reproduces end to end, `requirements.txt`, data code, notebooks, tests | #6, #34 |
| F. Deployment & usable artefact | 10 | Streamlit app a non-expert can run from the README | #27, #28, #29 |
| G. Process & contribution | 10 | PR and review history, ½-page contribution statements | #33 |

## Learning outcomes to make visible

| LO | What the brief asks for | Where it lives |
|---|---|---|
| LO1 | Decision, label, cost of errors, task type justified | Problem framing (#23, #24) |
| LO2 | Reproducible pipeline: data prep, features, model selection, evaluation, basic deployment | `src/`, notebooks, `scripts/run_all.sh` (#6) |
| LO3 | Derive at least two methods we use, with the maths | Methods section (#15) |
| LO4 | Right metrics, diagnostic plots, honest validation, uncertainty | #9, #11, #12, #13, #14 |
| LO5 | Datasheet, Model Card, disaggregated metrics, harm analysis, regulatory mapping, one mitigation | #16–#21 |
| LO6 | Report, user-facing explainer, clear talk with Q&A | #29, #31, #32 |
| LO7 | Ground 3–5 methodological choices in the literature | Related work (#22) |

## Required report sections (brief §5)

- [ ] Abstract
- [ ] Introduction
- [ ] Related work (LO7)
- [ ] Problem formulation & cost matrix
- [ ] Data & pipeline
- [ ] Methods (with derivations)
- [ ] Results & diagnostics
- [ ] Discussion, including the Ethical & fairness review
- [ ] Limitations
- [ ] Conclusion
- [ ] **Reproducibility statement** (no issue owns this yet; suggest Data + Modelling leads with #6)
- [ ] AI-use declaration
- [ ] References
- [ ] Appendix

## Other required deliverables

- [ ] Ethics pack: Datasheet, Model Card, disaggregated fairness results, proxy analysis, regulatory mapping
- [ ] `data/` note on where the data comes from (no private data committed)
- [ ] ½-page contribution statement per member, submitted with the repo
- [ ] AI-use declaration in **every** deliverable. Brief §9: a missing declaration is treated as
      an academic-honesty violation. Format:
      "AI-use declaration: We used [tool(s)] for [purpose(s)]. All design decisions, analysis and
      writing were reviewed and owned by the team. No private or personal data were uploaded to
      any AI tool."

## Points from the data review that affect grading

Full write-up and proposed changes: Roadmap #35 comment (29 Nov). Implemented on `data/review-fixes`.


- Three of the four main sensors (4827, 4829, 4831) share one position and read almost the same
  values. Per-site fairness (LO5) effectively compares two places, and pooled results count one
  place three times. State this in Data, Results and Limitations whichever way the team decides.
- The prediction cutoff time is not yet recorded. Until it is, the leakage audit cannot sign off
  same-day features, which the naive baseline and most features depend on.
