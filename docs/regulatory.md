# Regulatory mapping — AirWatch Accra (E5)

Owner: Kobina (Ethics & documentation lead) · Reviewer: Eric · Issue: #20 · Status: **draft skeleton**

> How to use this file: every factual claim below is filled in and cites a source in §6.
> Every `[YOUR WORDS: …]` is an argument or judgement that Kobina must write in his own voice
> (lecturer's AI policy). Delete each prompt once it is answered. Items marked **CHECK** are
> facts we could not confirm from a primary source yet; confirm or remove them before submission.

## 1. Summary table

| Rule or body | Does it apply to us? | What we do about it | Source |
|---|---|---|---|
| Data Protection Act, 2012 (Act 843) | Not as a data controller: we process no personal data (§2) | Keep it that way: no user accounts, no logging of who uses the app | [1] |
| Environmental Protection Authority (formerly Agency) and Act 1124 | The EPA is the official body for air-quality monitoring and public information; we are not | Label every output as advice, not an official alert (§3) | [2], [3] |
| GS 1236:2019 ambient air-quality standard | Our 35 µg/m³ threshold equals its 24-hour PM2.5 limit, but our sensors are not compliance monitors | Do not describe a warning as a breach of the national standard (§3.2) | [4] |
| CC BY (sensors.AFRICA archive, version unconfirmed, §4); CC BY 4.0 (Open-Meteo) | Yes: we redistribute derived data and show it in the app | Attribution block in README, app and report (§4) | [5], [6], [7] |
| WHO 2021 air-quality guidelines | Not binding; context only | Quoted as context, never as our label | [8] |

We don't collect any personal data right now (see the table in §2). The real risk here is people
trusting our app too much. Because we use the exact same number (35) as Ghana's national air
quality limit (GS 1236), users might think our warning is an official government alert.

## 2. Ghana Data Protection Act, 2012 (Act 843)

**What the Act says (relevant parts).**
- It establishes the Data Protection Commission (s.1(1)) [1].
- "A data controller who intends to process personal data shall register with the Commission"
  (s.27(1)) [1].
- s.96 (interpretation) defines "personal data" as "data about an individual who can be
  identified, (a) from the data, or (b) from the data or other information in the possession of, or
  likely to come into the possession of the data controller", and a "data subject" as "an individual
  who is the subject of personal data" [1]. The Act was assented to on 10 May 2012 and commenced on
  16 October 2012 [1].
- Data kept for historical, statistical or research purposes is exempt from the retention limit
  (s.24(2)) and from the collection notice (s.27(4)(h)), and further processing for research is
  compatible with the original purpose if results do not reveal a data subject's identity
  (s.25(3)(e)) [1]. We do not rely on these exemptions, because we hold no personal data at all.

**Why we hold no personal data.** Evidence from our own pipeline:

| Data we use | What one row is | Could it identify a person? |
|---|---|---|
| sensors.AFRICA archive (`data/raw/`) | One reading from one sensor: sensor id, location id, latitude, longitude, timestamp, PM value | No person is recorded. See the caveat on sensor hosts below. |
| `data/processed/daily_pm25.csv` | One site-day mean | No |
| Open-Meteo weather and CAMS (`exogenous_daily.csv`) | Gridded weather and air-quality model values at a coordinate | No |
| The Streamlit app (`app/app.py`, PR #37) | The user picks a sensor from a list; nothing is typed in, stored or logged | No |

**Caveat: sensor hosts.** A low-cost sensor is often mounted at a school, office or home. Its
coordinates are already published by sensors.AFRICA, but a precise position next to a name could
point to a host. We name sites by position rounded to 3 decimal places (about 110 m), e.g.
`5.651_-0.186` (`src/data.py`, `position_name`, in PR #39), and never attach a host's name.
We round the sensor coordinates to 3 decimal places, which puts them within about 110 metres. Those
coordinates are already public on openAFRICA and we don't list any host names, so you can't tell
who owns the house or building. Still, we should decide if 3 decimals is vague enough or if we
want to round further.

**What would change this.** If a later version logged users, let parents sign up for alerts, or
stored phone numbers, the team would become a data controller under s.27 and must register with the
Commission before collecting anything [1].
If we ever add SMS or WhatsApp alerts for parents, we would have to collect their phone numbers.
That would make us a data controller under Ghana's Data Protection Act (Act 843), meaning we'd
have to register with the Data Protection Commission under section 27(1).

## 3. Environmental Protection Authority: who issues official air-quality information

### 3.1 The body and its role
- Ghana's Environmental Protection Act, 2025 (Act 1124) creates the Environmental Protection
  Authority to replace the Environmental Protection Agency and vests the Agency's rights, assets
  and liabilities in it [2]. It is dated 6 January 2025 and replaces the Environmental
  Protection Agency Act, 1994 (Act 490) [2]. We have not read the Act's own text; **CHECK** the
  repeal section and any air-quality provisions there before quoting section numbers.
- In June 2026 the EPA reported a monitoring network of 15 regulatory monitors and 28 local sensors
  across Accra, Tema, Kumasi, Sekondi-Takoradi and Tamale, with real-time data on the Ghana Air
  Quality Portal, and said particulate levels exceed the national standard at most monitoring
  locations [3]. These are the EPA's own figures, as reported by the press.
- The same report mentions Air Quality Management Regulations (LI 2507), published in 2025, and a
  relaunched Greater Accra Air Quality Management Plan (2024) [3]. **CHECK:** LI 2507 was not on
  GhaLII on 2 Dec 2026 (searched the legislation index and 2025 subsidiary legislation), so we have
  not read it. If you find the text, check it for any rule on who may issue public air-quality
  alerts and cite it directly; otherwise cite it only as "reported by [3]".

### 3.2 The national standard and our threshold
- GS 1236:2019, *Environment and Health Protection – Requirements for Ambient Air Quality and
  Point Source/Stack Emissions*, sets an ambient limit for PM2.5 of 35 µg/m³ averaged over 24 hours,
  and 70 µg/m³ for PM10 over 24 hours (Table 2) [4].
- Our label is "tomorrow's 24-hour mean PM2.5 at the sensor is above 35 µg/m³"
  (`src/config.py`, `PM25_THRESHOLD`). The number is the same as the national limit.
- But our readings come from uncorrected low-cost sensors, which read higher than reference
  monitors, especially in humid air (`data/README.md`). In Sep–Nov at the start of each season our sensors read
  2.2 to 3.0 times the CAMS model at the same position, at both sites in all three seasons (`reports/sensor_vs_cams.csv`,
  `scripts/sensor_vs_cams.py`). A sensor day above 35 is therefore **not** evidence that the GS 1236
  limit was breached.

### 3.3 How the tool stays on the right side of this
1. The app ends every forecast with "Advice only, not an official Ghana EPA alert." and the user
   guide says the same (`app/app.py`, `docs/user_guide.md`; Problem lead: P7, #29).
2. **Not done yet:** a link from the app to the Ghana Air Quality Portal for official readings
   [3] (P7, #29).
3. The report calls the label "sensor 24-hour mean above 35", never "unhealthy by the national
   standard".

Using 35 as our cutoff makes a warning sound like an official legal limit, even though it isn't.
Our low-cost sensors read roughly two to three times as high as the CAMS model
(`reports/sensor_vs_cams.csv`). The EPA is the actual regulator here, running 15 official
regulatory monitors and 28 sensors across the network [3].

## 4. Data licences and what attribution we owe

| Source | Licence | What we must do | Where we do it |
|---|---|---|---|
| sensors.AFRICA Air Quality Archive, Accra (openAFRICA) | CC BY (per `data/README.md`) [5] | Credit the creator, link the licence and the dataset, say we changed it (cleaned, daily means, merged co-located sensors) [6] | README, app footer, report Data section |
| Open-Meteo historical weather and air-quality APIs | CC BY 4.0 [7] | Credit Open-Meteo, link the licence, say if changed; show "Weather data by Open-Meteo.com" next to any displayed weather [7] | Same, plus next to any weather in the app |
| CAMS and ERA5 via Open-Meteo | Copernicus licence, linked from [7] | **CHECK:** open the "Licence" PDF linked next to Copernicus on [7] in a browser (it would not load from our build machine) and copy its required credit line | Report Data section |

What CC BY 4.0 s.3(a)(1) requires when we share the material, changed or not [6]:
- keep the creator's identification, any copyright notice, a notice referring to the licence and to
  its disclaimer of warranties, and a link to the material where reasonably practicable;
- indicate if we modified it;
- say it is licensed under CC BY 4.0 and link the licence text.
s.3(a)(2) lets us meet these "in any reasonable manner based on the medium" [6].

**CHECK (Clifford):** confirm the exact licence version on the openAFRICA dataset page in a browser;
the page blocks scripts (Cloudflare check, #54), so we could not read it. `data/README.md` says "CC-BY" without a version.

Proposed attribution block (README and app footer):

> PM2.5 data: sensors.AFRICA Air Quality Archive (Accra), via openAFRICA, licensed under CC BY
> [version]. Cleaned and aggregated to daily means by AirWatch Accra.
> Weather data by Open-Meteo.com (CC BY 4.0), including Copernicus CAMS and ERA5 data.

## 5. What we are not

We are not a government regulator, we don't give medical advice, and our numbers can't be used to
check legal compliance. For official readings, people should go to the EPA or the Ghana Air
Quality Portal [3].

## 6. Sources

[1] Republic of Ghana, *Data Protection Act, 2012 (Act 843)*. GhaLII.
https://ghalii.org/akn/gh/act/2012/843/eng@2012-05-18 (sections 1, 24, 25, 27 and 96 read).

[2] Afriwise, "Highlights of Ghana's new Environmental Protection Act", 18 Jun 2025.
https://www.afriwise.com/blog/highlights-of-ghanas-new-environmental-protection-act ; record of the
Act: UNEP LEAP, *Environmental Protection Act, 2025 (Act 1124)*.
https://leap.unep.org/en/countries/gh/national-legislation/environmental-protection-act-2025-act-1124
Templars, "Ghana passes the Environmental Protection Act, 2025" (date of the Act, replaces Act 490).
https://www.templars-law.com/knowledge-centre/ghana-passes-the-environmental-protection-act-2025
(Prefer the Act's own text once we find it.)

[3] M. Asharley, "Air pollution exceeds EPA's own standards across most of Ghana – Authority
reveals", MyJoyOnline, 30 Jun 2026.
https://www.myjoyonline.com/air-pollution-exceeds-epas-own-standards-across-most-of-ghana-authority-reveals/

[4] *GS 1236:2019 Environment and Health Protection – Requirements for Ambient Air Quality and Point
Source/Stack Emissions*, Table 2. GhaLII.
https://ghalii.org/akn/gh/act/standard/2019/1236/eng@2019-12-31

[5] sensors.AFRICA, *Air Quality Archive – Accra*, openAFRICA.
https://open.africa/dataset/sensorsafrica-airquality-archive-accra (licence per `data/README.md`;
see CHECK in §4).

[6] Creative Commons, *Attribution 4.0 International Public License*, s.3(a).
https://creativecommons.org/licenses/by/4.0/legalcode.en

[7] Open-Meteo, "Licence". https://open-meteo.com/en/licence

[8] World Health Organization, *WHO global air quality guidelines: particulate matter (PM2.5 and
PM10), ozone, nitrogen dioxide, sulfur dioxide and carbon monoxide*, 2021. 24-hour PM2.5 guideline
15 µg/m³ (`src/config.py`, `WHO_24H_GUIDELINE`).

---

## AI-use declaration

Claude Code wrote the analysis code, drafted the document skeletons, checked the figures in the repository, and put my text into the files, correcting figures and spelling. I gathered the evidence points, and Gemini wrote the prose text based on my notes. I reviewed and edited everything before committing. No private or personal data were uploaded to any AI tool.
