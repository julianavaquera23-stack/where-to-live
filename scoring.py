"""Factors, percentile scores and fit score for the county ranking website."""
from pathlib import Path

import numpy as np
import pandas as pd

DATA_PATH = Path(__file__).resolve().parent / "data" / "county_table.csv"
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
TEMP_COLS = [f"temp_{m.lower()}_f" for m in MONTH_NAMES]

# One entry per factor. "better" is the direction: higher or lower values are better.
# The weather factor counts the months inside the visitor's comfortable range, so more months is better.
FACTORS = [
    dict(key="rent", label="Rent", column="rent_sep2026", unit="$ per month", better="lower",
         fmt="${:,.0f}",
         meaning="Typical monthly asking rent in the county, September 2026.",
         source="Zillow Research, Zillow Observed Rent Index (ZORI), county file",
         date="Rent for September 2026; file pulled 2026-10-22"),
    dict(key="jobs", label="Job outlook", column="job_growth_pct_2018_2023", unit="% change, 2018 to 2023",
         better="higher", fmt="{:+.1f}%",
         meaning="Change in the number of employed residents from 2018 to 2023.",
         source="USDA Economic Research Service, Unemployment and Median Household Income (from U.S. Bureau of Labor Statistics data)",
         date="2018 and 2023 annual averages; file pulled 2026-11-03"),
    dict(key="unemployment", label="Low unemployment", column="unemployment_rate_2023", unit="% of labor force, 2023",
         better="lower", fmt="{:.1f}%",
         meaning="Share of the civilian labor force without a job in 2023.",
         source="USDA Economic Research Service, Unemployment and Median Household Income (from U.S. Bureau of Labor Statistics data)",
         date="2023 annual average; file pulled 2026-11-03"),
    dict(key="weather", label="Comfortable weather", column="months_comfortable", unit="months out of 12",
         better="higher", fmt="{:.0f}",
         meaning="Number of months whose average temperature, averaged over 2015 to 2024, falls inside the visitor's comfortable range.",
         source="NOAA National Centers for Environmental Information, nClimDiv county monthly average temperature",
         date="Years 2015 to 2024; file version 20261207, pulled 2026-12-08"),
    dict(key="disasters", label="Few disasters", column="disasters_2016_2025", unit="declarations, 2016 to 2025",
         better="lower", fmt="{:.0f}",
         meaning="Number of different federal disaster declarations that covered the county, excluding COVID-19.",
         source="FEMA, OpenFEMA Disaster Declarations Summaries",
         date="Declared 2016 to 2025; file pulled 2026-11-03"),
    dict(key="education", label="Education", column="education_some_college_pct",
         unit="% of adults 25 to 44", better="higher", fmt="{:.1f}%",
         meaning="Share of adults aged 25 to 44 with some education after high school.",
         source="County Health Rankings & Roadmaps, 2025 national data (Some College measure)",
         date="2025 release (file analytic_data2025_v3); pulled 2026-12-08"),
    dict(key="culture", label="Culture", column="arts_per_10k_2023",
         unit="businesses per 10,000 residents", better="higher", fmt="{:.1f}",
         meaning="Arts, entertainment and recreation businesses (NAICS sector 71) per 10,000 residents.",
         source="U.S. Census Bureau, County Business Patterns 2023 (businesses) and Population Estimates, Vintage 2024 (2023 residents)",
         date="2023; files pulled 2026-12-08 and 2026-11-03"),
    dict(key="family", label="Close to family", column="miles_to_family", unit="miles",
         better="lower", fmt="{:,.0f}",
         meaning="Straight-line distance from the county's center to the center of the county where the visitor's family lives.",
         source="U.S. Census Bureau, 2025 county Gazetteer (latitude and longitude of county centers)",
         date="2025 Gazetteer; file pulled 2026-10-22"),
]
FACTOR_BY_KEY = {f["key"]: f for f in FACTORS}

# A county needs a value for each of these columns to be ranked.
REQUIRED_COLUMNS = ["rent_sep2026", "job_growth_pct_2018_2023", "unemployment_rate_2023",
                    "disasters_2016_2025", "education_some_college_pct", "arts_per_10k_2023"] + TEMP_COLS


def load_data():
    df = pd.read_csv(DATA_PATH, dtype={"county_fips": str})
    df["label"] = df["county_name"] + ", " + df["state_abbr"]
    return df


def haversine_miles(lat1, lon1, lat2, lon2):
    """Straight-line distance over the earth's surface, in miles."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * np.arcsin(np.sqrt(a))


def add_visitor_columns(df, comfy_low, comfy_high, family_fips):
    """Add the two factor columns that depend on the visitor: months in range and miles to family."""
    out = df.copy()
    temps = out[TEMP_COLS]
    in_range = (temps >= comfy_low) & (temps <= comfy_high)
    out["months_comfortable"] = in_range.sum(axis=1).where(temps.notna().all(axis=1))
    if family_fips:
        fam = df.loc[df["county_fips"] == family_fips].iloc[0]
        out["miles_to_family"] = haversine_miles(out["lat"], out["lon"], fam["lat"], fam["lon"])
    else:
        out["miles_to_family"] = np.nan
    return out


def percentile_score(values, better):
    """0 to 100 on one factor: the best county scores 100 and the worst scores 0.
    Counties with equal values share the average position."""
    ranks = values.rank(method="average", ascending=(better == "higher"))
    return (ranks - 1) / (len(values) - 1) * 100


def weights_from_importance(importance):
    """Turn the visitor's 0 to 10 importance answers into weights that add up to 100 percent."""
    total = sum(importance.values())
    if total == 0:
        return None
    return {k: v / total * 100 for k, v in importance.items()}


def score_counties(df, weights, comfy_low, comfy_high, family_fips):
    """Return the ranked counties with percentile scores, the fit score and the rank."""
    full = add_visitor_columns(df, comfy_low, comfy_high, family_fips)
    ranked = full.dropna(subset=REQUIRED_COLUMNS).copy()
    fit = pd.Series(0.0, index=ranked.index)
    for f in FACTORS:
        key = f["key"]
        w = weights[key]
        if ranked[f["column"]].notna().all():
            ranked[f"pct_{key}"] = percentile_score(ranked[f["column"]], f["better"])
        else:  # no family county chosen, so there is no distance to score
            ranked[f"pct_{key}"] = np.nan
        fit += (w / 100) * ranked[f"pct_{key}"].fillna(0)
        ranked[f"points_{key}"] = (w / 100) * ranked[f"pct_{key}"].fillna(0)
    ranked["fit_score"] = fit
    ranked = ranked.sort_values("fit_score", ascending=False)
    ranked["rank"] = np.arange(1, len(ranked) + 1)
    return ranked
