# Contribution statement: Kobina Adzeyena Opei Junior (Ethics and documentation lead)

I was the ethics and documentation lead. I wrote the ethics pack: the datasheet for our dataset
(#47), the model card (#49), and the regulatory mapping (#45), which covers the Data Protection
Act 2012 (Act 843), the role of the EPA as the official source of air alerts, the GS 1236:2019
limit and the CC BY licence terms for the data. In #48 I looked at who the model covers: the
sensor coverage across Accra, results by site and by season, a mitigation, and the proxy
analysis, which shows that where sensors sit decides who gets a warning even though location is
not an input to the model.

The fairness work found that the model caught 29 of 39 scored bad days at the north site but none
of the 9 at the south site. As a mitigation I tested a separate warning line per site, which
raised the south site from 0 to 2 of 9. Because the lines were set after we had seen the test
year, we report this only as a lead (#57). In the same pull request I checked the facts quoted in
the ethics documents and added a comparison of our two sensors with the CAMS model
(`reports/sensor_vs_cams.csv`), which showed that they scale differently against it. I then filled in the neighbourhood names, the EPA portal check and the Raheja et al.
findings, and addressed Eric's review of this work.

I set up the IEEE report: the LaTeX template, the section owners, and the check that every
number in the report names the file it came from (#46). I wrote the ethics and fairness
subsections of the discussion and the datasheets and model cards paragraph of the related work
(#61). I presented slot 4, on ethics, fairness and regulation.
