# Model card: association rules

Mined 2026-12-15 with `python -m ml.rules`.

## Task

Find which combinations of weather and calendar conditions go together with polluted or clean days, as readable if-then rules. Apriori is descriptive: a rule says what occurs together, not what causes what.

- **Strongest rule:** low boundary layer + dust transport + heating season → PM2.5 over WHO daily limit (confidence 0.73, lift 2.97).
- **The rules hold on later data:** 13 of the 15 reported rules still have lift above 1 on the days after the mining period.

## Data

One basket per city-day for the 81 provinces: 101,007 days before 2026-06-01 for mining, 14,823 days from then on to check the rules (the same split as the forecast).

Weather items are relative to each city, with thresholds learned on the mining period: low wind and low boundary layer are the city's lowest quarter of days, strong wind and humid days its highest quarter, dust transport its highest tenth. Rain is at least 1 mm, cold below 5 °C, hot at least 25 °C. Outcomes use fixed health thresholds: PM2.5 ≥ 15 µg/m³ and PM10 ≥ 45 µg/m³ (WHO 2021 24-hour guidelines), European AQI ≥ 40, and a clean day with PM2.5 < 10 µg/m³.

Share of baskets holding each item:

| item | support_mining | support_check |
| --- | --- | --- |
| clean day (PM2.5 < 10) | 0.474 | 0.670 |
| heating season | 0.436 | 0.164 |
| rain ≥ 1 mm | 0.316 | 0.265 |
| weekend | 0.286 | 0.284 |
| humid | 0.251 | 0.203 |
| strong wind | 0.250 | 0.250 |
| low wind | 0.250 | 0.224 |
| PM2.5 over WHO daily limit | 0.246 | 0.115 |
| AQI moderate or worse | 0.226 | 0.146 |
| low boundary layer | 0.214 | 0.145 |
| hot (≥ 25 °C) | 0.147 | 0.248 |
| cold (< 5 °C) | 0.140 | 0.022 |
| dust transport | 0.100 | 0.025 |
| public holiday | 0.042 | 0.016 |
| PM10 over WHO daily limit | 0.026 | 0.006 |

## Method

- Apriori, written in `ml/rules/apriori.py`: minimum support 0.005, itemsets of up to 4 items; 492 frequent itemsets.
- Rules with one outcome on the right and only conditions on the left, minimum confidence 0.4.
- A longer rule is kept only if it is more confident than every shorter rule inside it with the same outcome; otherwise the extra condition adds nothing.
- Support = P(conditions and outcome); confidence = P(outcome | conditions); lift = confidence / P(outcome).

## Strongest rules per outcome (52 rules in all)

Sorted by lift. "Later" columns measure the same rule on the check period.

### Then: PM2.5 over WHO daily limit

| if | support | confidence | lift | confidence later | lift later |
| --- | --- | --- | --- | --- | --- |
| low boundary layer + dust transport + heating season | 0.007 | 0.731 | 2.974 | 0.412 | 3.571 |
| low boundary layer + dust transport | 0.012 | 0.692 | 2.813 | 0.727 | 6.308 |
| dust transport + low wind | 0.013 | 0.682 | 2.774 | 0.690 | 5.986 |
| dust transport + heating season | 0.018 | 0.649 | 2.641 | 0.225 | 1.952 |
| dust transport + humid | 0.006 | 0.599 | 2.436 | 0.745 | 6.464 |

### Then: PM10 over WHO daily limit

No rule reaches the thresholds.

### Then: AQI moderate or worse

| if | support | confidence | lift | confidence later | lift later |
| --- | --- | --- | --- | --- | --- |
| low boundary layer + dust transport + heating season | 0.006 | 0.627 | 2.772 | 0.235 | 1.607 |
| dust transport + low wind | 0.012 | 0.619 | 2.737 | 0.563 | 3.848 |
| low boundary layer + dust transport | 0.010 | 0.602 | 2.662 | 0.573 | 3.912 |
| dust transport + heating season + weekend | 0.005 | 0.568 | 2.511 | 0.094 | 0.640 |
| dust transport + heating season | 0.016 | 0.564 | 2.493 | 0.100 | 0.683 |

### Then: clean day (PM2.5 < 10)

| if | support | confidence | lift | confidence later | lift later |
| --- | --- | --- | --- | --- | --- |
| cold (< 5 °C) + rain ≥ 1 mm + strong wind | 0.013 | 0.790 | 1.666 | 1.000 | 1.492 |
| cold (< 5 °C) + weekend + strong wind | 0.006 | 0.760 | 1.602 | 1.000 | 1.492 |
| cold (< 5 °C) + humid + strong wind | 0.009 | 0.747 | 1.575 | 0.950 | 1.417 |
| cold (< 5 °C) + strong wind | 0.024 | 0.738 | 1.555 | 0.951 | 1.418 |
| rain ≥ 1 mm + weekend + strong wind | 0.020 | 0.672 | 1.417 | 0.798 | 1.190 |

## Limitations

- Air quality is the CAMS model, at one point per province; rules describe the CAMS series, not roadside stations.
- The check period runs from June to November: few heating-season days, so winter rules are checked on November only.
- Days are not independent: an episode of several stagnant days counts several times, which raises support without adding independent evidence.
- Lift shows co-occurrence. Low wind and pollution share a cause (a stable high-pressure system); the rule does not separate them.
