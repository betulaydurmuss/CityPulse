"""Turn city-days into baskets of items for association rule mining.

Weather items are relative to each city: "low wind" in İzmir and in Erzurum
means the windless quarter of that city's own days, so a rule is not just a
list of the provinces with calm air. The percentile thresholds are learned on
the mining period only and then applied unchanged to the check period.

Outcome items use fixed health thresholds, the same everywhere:

- PM2.5 at or above 15 µg/m³, the WHO 2021 24-hour guideline;
- PM10 at or above 45 µg/m³, the WHO 2021 24-hour guideline;
- European AQI at or above 40, "moderate" or worse;
- PM2.5 below 10 µg/m³, a clean day.
"""

import pandas as pd

CONDITIONS = {
    "wind_low": ("wind_speed_mean", "le", 0.25),
    "wind_high": ("wind_speed_mean", "ge", 0.75),
    "blh_low": ("blh_mean", "le", 0.25),
    "dust_high": ("dust", "ge", 0.90),
    "humid": ("humidity_mean", "ge", 0.75),
}
OUTCOMES = ("pm25_over_who", "pm10_over_who", "aqi_moderate", "clean_day")
PM25_WHO_DAILY = 15.0
PM10_WHO_DAILY = 45.0
AQI_MODERATE = 40.0
CLEAN_PM25 = 10.0
RAIN_MM = 1.0
COLD_C = 5.0
HOT_C = 25.0

LABELS = {
    "wind_low": ("low wind", "rüzgâr zayıf"),
    "wind_high": ("strong wind", "rüzgâr güçlü"),
    "blh_low": ("low boundary layer", "sınır tabaka alçak"),
    "dust_high": ("dust transport", "çöl tozu yüksek"),
    "humid": ("humid", "nem yüksek"),
    "rain": ("rain ≥ 1 mm", "yağış ≥ 1 mm"),
    "cold": ("cold (< 5 °C)", "soğuk (< 5 °C)"),
    "hot": ("hot (≥ 25 °C)", "sıcak (≥ 25 °C)"),
    "heating_season": ("heating season", "ısınma sezonu"),
    "weekend": ("weekend", "hafta sonu"),
    "holiday": ("public holiday", "resmî tatil"),
    "pm25_over_who": ("PM2.5 over WHO daily limit", "PM2.5 DSÖ günlük sınırının üstünde"),
    "pm10_over_who": ("PM10 over WHO daily limit", "PM10 DSÖ günlük sınırının üstünde"),
    "aqi_moderate": ("AQI moderate or worse", "AQI orta ya da kötü"),
    "clean_day": ("clean day (PM2.5 < 10)", "temiz gün (PM2.5 < 10)"),
}


def thresholds(days: pd.DataFrame) -> pd.DataFrame:
    """Per-city percentile thresholds for the relative weather items."""
    grouped = days.groupby("plate")
    columns = {
        item: grouped[column].quantile(share) for item, (column, _, share) in CONDITIONS.items()
    }
    return pd.DataFrame(columns)


def baskets(days: pd.DataFrame, limits: pd.DataFrame) -> pd.DataFrame:
    """One boolean row per city-day. A missing value never sets an item."""
    city = limits.reindex(days["plate"]).set_index(days.index)
    out = pd.DataFrame(index=days.index)
    for item, (column, side, _) in CONDITIONS.items():
        values = days[column]
        out[item] = values.le(city[item]) if side == "le" else values.ge(city[item])
    out["rain"] = days["precipitation_sum"].ge(RAIN_MM)
    out["cold"] = days["temperature_mean"].lt(COLD_C)
    out["hot"] = days["temperature_mean"].ge(HOT_C)
    out["heating_season"] = days["is_heating_season"].astype(bool)
    out["weekend"] = days["is_weekend"].astype(bool)
    out["holiday"] = days["is_holiday"].astype(bool)
    out["pm25_over_who"] = days["pm2_5"].ge(PM25_WHO_DAILY)
    out["pm10_over_who"] = days["pm10"].ge(PM10_WHO_DAILY)
    out["aqi_moderate"] = days["european_aqi"].ge(AQI_MODERATE)
    out["clean_day"] = days["pm2_5"].lt(CLEAN_PM25)
    return out.fillna(False).astype(bool)
