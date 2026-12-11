# Contribution statement: Kobina Adzeyena Opei Junior (Ethics and documentation lead)

I looked after the ethics side: which schools the model serves well and where it falls short. I wrote our
datasheet, the model card and the regulatory mapping. The mapping covers the
Data Protection Act 2012 (Act 843), the EPA as the official source of air alerts, the GS 1236
limit and the CC BY terms on our data.

The fairness review found a gap between our two sites. At the north site the model caught
29 of 39 scored bad days. At the south site it caught none of 9. I tried a separate warning line
for each site, which took the south from 0 to 2 of 9. We'd already seen the test year by then,
so I report it only as a lead. The proxy analysis makes a related point: the
model doesn't use location, but where a sensor sits still decides who gets a warning.

I also checked the facts quoted across the ethics documents, compared our two sensors with the
CAMS model, and worked through Eric's review.

On the report, I set up the IEEE template, gave each section an owner, and added the check that
every number names the file it came from. I wrote the ethics subsections and the related
work paragraph on datasheets and model cards, and I presented ethics, fairness and regulation.

Pull requests on GitHub: #45, #46, #47, #48, #49, #57, #61.
