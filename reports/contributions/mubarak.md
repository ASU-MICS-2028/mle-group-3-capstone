# Contribution statement: Mubarak Tijani (Modelling lead)

I led the modelling, from the features through to the final test result: recall 0.60 on the
test year, against a target of 0.80.

Reviewing Clifford's pipeline, I extended it in #39 to three Harmattan
seasons, added sensor fault checks, and cut every feature off at 18:00. From there I built the
labels and the season split (#40), the eight features (#41), and the naive rule "tomorrow =
today", which I compared against five model families (#42). I wrote the tie rule before the
comparison. It picked logistic regression with C = 0.1 over the 13 rolling folds (#43). I set
its warning line on those folds and opened the locked test year once (#44).

The test year was much cleaner than the years we trained on. My diagnostics (#50) show that the
model's ranking still held, with ROC-AUC
0.956 on the folds and 0.948 on the test year. I also wrote the two derivations and checked them
against the fitted models (#51), and ran the neural network comparison the lecturer asked for
(#73). Neither network beat the logistic regression.

On the website I did the design: the weather-app look, the "why this forecast" breakdown and the
live page at 15 sites (#65 to #70). At the end I built the slides and assembled the report draft.
I presented slot 3.
