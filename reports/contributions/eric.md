# Contribution statement: Eric Elikplim Sunu (Problem lead)

As problem lead, I defined the decision we were predicting for. I wrote the first problem framing: a school
head deciding at 18:00, a label of tomorrow's 24-hour PM2.5 above 35, and a missed bad day as
the worst error.

I also set up how the team worked. That meant the repository skeleton, tests that run on every
pull request, a pull request checklist, and one GitHub issue per task. When the open branches
had to come together, I merged them into main, added a one-command rebuild and
committed the built data and saved model.

I built the Streamlit app and connected it to the saved model at 18:00, then drafted the user
guide. After the first test result I wrote the experiment protocol and froze it before any run.
Round 2 changed one thing: a forecast now needs 6 hours of readings, not 14.

Two checks were mine. I ran the saved model at 15 Breathe Accra sites it had never seen, and I
wrote the data audit that explains the 60% recall in the test year. On the website I built
the replay site, its tests and the Pages workflow, and later the place search.

In the presentation I opened with the problem and closed with the app and its limits.

Pull requests on GitHub: #36, #37, #52, #53, #54, #62, #63, #64, #71.
