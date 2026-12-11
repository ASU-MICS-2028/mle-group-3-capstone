# Contribution statement: Clifford Yeboah (Data lead)

I was the data lead. My job was to turn the sensors.AFRICA archive into data the team could use.

First, I wrote a downloader. It reads the archive's catalogue and fetches any range of monthly
files. Then I wrote a completeness check (`scripts/assess_data.py`). It counts the readings each
sensor has in each month. This showed that four main sensors reported every month and that
sensor 4847 was much sparser.

Next, I built the daily table. It makes one PM2.5 row per site per day. A day only counts if it
has readings in at least 18 of its 24 hours. I also added the Open-Meteo weather download.

After that, I wrote the first exploratory notebook (`notebooks/01_eda.ipynb`) and its six
figures. They show missing days, daily PM2.5, unhealthy days by site and by month, the Harmattan
comparison, and today's PM2.5 against tomorrow's. I also drafted the first leakage audit. It
flagged that today's full-day mean cannot be used in an evening forecast. The team later set the
decision time at 18:00.

Last, I expanded the README so a new teammate could follow the data and the pipeline.

Mubarak reviewed my work and extended the pipeline. I
presented the data and features in our talk.

Pull requests on GitHub: #38 (issues #1 to #5).
