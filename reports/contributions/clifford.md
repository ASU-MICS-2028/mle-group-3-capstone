# Contribution statement: Clifford Yeboah (Data lead)

I was the data lead, so my job was to get the sensor data into a form the rest of the team could
model from. I wrote the downloader for the sensors.AFRICA archive, which reads the catalogue and
fetches any range of monthly files, and a completeness report that measures how many readings
each sensor has in each month (`scripts/assess_data.py`, `reports/data_completeness.csv`). That
report is how we found that four main sensors had data every month and that a fifth, 4847, was much
sparser. I then built the step that turns the raw readings into one PM2.5 row per site per
day, using a rule that a day needs readings in at least 18 of its 24 hours, and added the
Open-Meteo weather download.

I also wrote the first exploratory notebook (`notebooks/01_eda.ipynb`) and its six figures:
missing days, the spread of daily PM2.5, the share of unhealthy days by site and by month, the
Harmattan comparison, and the plot of today against tomorrow, which shows how closely one day
follows the next. I drafted the first leakage audit, which flagged that a full-day mean for
today cannot be used in a forecast made in the evening. The team later fixed the decision time
at 18:00. Finally, I expanded the README so that a new reader could
follow the dataset and the steps of the pipeline.

My work went in through pull request #38 (issues #1 to #5). Mubarak reviewed it and extended the
pipeline in #39 with three seasons, sensor fault checks and 18:00 features. I presented slot 2,
on the data and features.
