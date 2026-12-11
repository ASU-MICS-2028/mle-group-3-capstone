# Contribution statement: Mubarak Tijani (Modelling lead)

I was the modelling lead. I started by extending the data pipeline after reviewing Clifford's
work (#39): three Harmattan seasons instead of one, checks that catch sensors stuck at zero,
flatlined or spiking, features that stop at 18:00, and the CAMS and weather inputs. I then made
the next-day labels and the season-based split (#40) and built the eight decision-time features
(#41).

I set up the naive rule "tomorrow = today" as the baseline and compared five model families
against it (#42), then built the rolling monthly validation, 13 folds with 80 set-ups, and the
tie rule we used to choose between models (#43). That chose a logistic regression with C = 0.1.
I set its warning line on the folds to aim for a recall of 0.80, and opened the locked test
season once (#44). I made the diagnostic charts, including the confusion matrix, the
precision-recall curve and the calibration plot (#50), and wrote the two derivations, the
logistic regression gradient and the Gini split of a decision tree, checking both against the
fitted models (#51). When the lecturer asked for a neural network comparison, I registered it
in the protocol before running it and tested two small networks (#73). Neither beat the
logistic regression.

On the website I did the design: the weather-app look, the "why this forecast" breakdown that
shows the model's weights for each forecast, the month-by-month record, the logo, and the live
page with readings and forecasts at 15 Accra sites (#65 to #70). Near the deadline I cleaned up
the repository, built the presentation deck and assembled the full report draft for the team to
review (#72 to #81). I presented slot 3, on the models, validation and results.
