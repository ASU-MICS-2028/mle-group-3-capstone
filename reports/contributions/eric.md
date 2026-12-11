# Contribution statement: Eric Elikplim Sunu (Problem lead)

I was the problem lead. I set up the project at the start: the repository skeleton, the
automatic tests that run on every pull request, the pull request checklist, and the issues that
linked each task to its owner. I wrote the first version of the problem framing, which fixed the
user (a school head deciding at 18:00), the label (tomorrow's 24-hour PM2.5 above 35) and the
ranking of errors, with a missed bad day as the worst.

I built the Streamlit app, first with a placeholder prediction and then connected to the saved
model at the 18:00 decision time, and drafted the user guide. I merged all the open branches
into main (#52) and added the one-command reproduction script with an updated README (#54). I also committed the built data
files and the saved model so the results could be checked without the 2 GB raw download.

After the first test result I ran the experiments. I wrote the protocol and froze it before any
run, then tested the challengers, the leakage demonstrations and the extra 2019 to 2021 data, and
ran round 2, which was adopted: forecasting with 6 hours of readings instead of 14 (#63). I
tested the saved model on the 15 Breathe Accra sensors through OpenAQ and wrote the data audit
that explains why the model caught only about 60% of bad days in the test year (#62). On the
website I built the static replay site, its data builder, tests and the GitHub Pages workflow
(#64), and later the place search on the live page (#71). I also reviewed Kobina's ethics work.
I presented slots 1 and 5, on the problem and the app.
