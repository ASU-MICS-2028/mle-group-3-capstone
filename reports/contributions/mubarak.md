# Contribution statement: Mubarak Tijani (Modelling lead)

I led the modelling, from the features through to the final test result: recall 0.60 on the
test year, against a target of 0.80.

Reviewing Clifford's pipeline, I extended it to three Harmattan
seasons, added sensor fault checks, and cut every feature off at 18:00. From there I built the
labels and the season split, the eight features, and the naive rule "tomorrow =
today", which I compared against five model families. I wrote the tie rule before the
comparison. It picked logistic regression with C = 0.1 over the 13 rolling folds. I set
its warning line on those folds and opened the locked test year once.

The test year was much cleaner than the years we trained on. My diagnostics show that the
model's ranking still held, with ROC-AUC
0.956 on the folds and 0.948 on the test year. I also wrote the two derivations and checked them
against the fitted models, and ran the neural network comparison the lecturer asked for. Neither network beat the logistic regression.

On the website I did the design: the weather-app look, the "why this forecast" breakdown and the
live page at 15 sites. At the end I built the slides and assembled the report draft.
In the presentation I covered the models, validation and results.

Pull requests on GitHub: #39 to #44, #50, #51, #65 to #70, #73.
