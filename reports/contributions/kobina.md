# Individual Contribution Statement: AirWatch Accra

**Student:** Kobina Adzeyena Opei Junior | **Role:** Ethics & Documentation Lead (Group 3)
**Course:** ICS553 Machine Learning Essentials | **GitHub:** `AdzeyenaOpei`
**Repository:** https://github.com/ASU-MICS-2028/mle-group-3-capstone

## Primary Role: Ethics, Fairness and Documentation (Ethics & Documentation Lead)

- **Datasheet and model card:** Wrote the datasheet for our dataset and the model card, so a reader can see how the data was collected, what it leaves out, how the model performs at each site and what it shouldn’t be used for.
- **Fairness by site:** Broke the test results down by site and season. At the north site (Legon) the model caught 29 of 39 scored bad days; at the south site (Asylum Down) it caught none of 9, and 3 more bad days there had no forecast at all. In the validation folds the south site’s recall was 0.75, so the gap belongs to the cleaner 2025/26 season.
- **Mitigation:** Tested a separate warning line for each site (south 0.4054, north 0.5904). It took the south from 0 to 2 of 9, and all sites to 30 of 48 with 11 false alarms. We’d already seen the test season by then, so we report it as a lead to re-test, not as proof.
- **Proxy analysis and regulation:** Showed that the model has no location input, but sensor placement still decides who gets a warning. Mapped the project against the Data Protection Act 2012 (Act 843), the EPA’s role as the official source of air alerts, the GS 1236:2019 limit and the CC BY terms on our data.
- **Presentation:** Presented ethics, fairness and regulation.

## Cross-Role Contributions

- **Report for the whole team:** Set up the IEEE report template, gave each section an owner, and added the check that every number in the report names the file it came from. Wrote the ethics subsections and the related-work paragraph on datasheets and model cards.
- **Supporting Data Lead (Clifford):** Compared our two sensors with the CAMS model and found they scale differently against it, which the datasheet records as a limit of the data.
- **Supporting Modelling Lead (Mubarak):** Checked the facts quoted across the ethics documents against the committed results, and turned the final model’s per-site results into the disaggregated tables in the report.
- **Supporting Problem Lead (Eric):** Confirmed the app and website hold no personal data, and worked through Eric’s review of the ethics follow-ups.

## Verified GitHub Pull Requests Authored and Merged (7 PRs)

Ethics pack: #45, #47, #48, #49, #57 | Report: #46, #61.

---

**AI-Use Declaration:** I used Claude to draft the first versions of #45–#49 (including `src/fairness.py` and the report skeleton) and to help structure and format this statement. I checked its output against our data and sources, and reviewed and edited the final text myself; no private data were uploaded.
