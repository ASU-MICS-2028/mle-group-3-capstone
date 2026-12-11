# Contribution statement: Kobina Adzeyena Opei Junior (Ethics and documentation lead)

I looked after the ethics side: which schools the model serves well and where it falls short. I wrote our datasheet, model card, fairness analysis and regulatory mapping. The mapping covers the Data Protection Act 2012 (Act 843), the EPA as the official source of air alerts, the GS 1236 limit and the CC BY terms on our data.

The finding I am most proud of is our site-level blind spot. I located the sensors on Google Maps (Legon, and Asylum Down near Samora Machel Road) and split the 2025/26 test results by site. At the north site the model caught 29 of 39 scored bad days; at the south site it caught none of 9. A separate warning line for each site took the south from 0 to 2 of 9, but we had already seen the test year, so I report it only as a lead.

I checked the facts quoted across the ethics documents, compared our two sensors with the CAMS model, worked through Eric’s review on #57, and opened issue #58 for Clifford and Mubarak. Mubarak approved my text in #61.

On the report, I set up the IEEE template, gave each section an owner, and added the check that every number names its source file. I wrote the ethics subsections and the related-work paragraph on datasheets and model cards, and I presented ethics, fairness and regulation.

I learned that honest documentation means stating limits plainly, such as missing our 0.80 recall target, rather than hiding behind one overall score. As our AI-use declaration says, I used Claude: it made the first drafts of #45–#49 and helped me combine two versions of this statement. I checked its output against the sources and edited the final text myself.

Pull requests on GitHub: #45, #46, #47, #48, #49, #57, #61.
