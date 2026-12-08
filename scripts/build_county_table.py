"""Build the county table from files in data_raw/. Raw files are only read, never edited.

Run from the project folder:  python scripts/build_county_table.py
"""
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data_raw"
OUT = ROOT / "data"
OUT.mkdir(exist_ok=True)

# --- base: Census Gazetteer, one row per county, GEOID is the 5-digit county code (text)
with zipfile.ZipFile(RAW / "census_2025_Gaz_counties_national_2026-10-22.zip") as z:
    gaz = pd.read_csv(z.open("2025_Gaz_counties_national.txt"), sep="|", dtype=str)
gaz.columns = [c.strip() for c in gaz.columns]
table = pd.DataFrame({
    "county_fips": gaz["GEOID"],
    "state_abbr": gaz["USPS"],
    "county_name": gaz["NAME"],
    "land_sqmi": pd.to_numeric(gaz["ALAND_SQMI"]),
    "lat": pd.to_numeric(gaz["INTPTLAT"]),
    "lon": pd.to_numeric(gaz["INTPTLONG"]),
})
counts = {"counties in Gazetteer": len(table)}


def add(name, frame):
    """Left-join a frame keyed by county_fips and record how many counties got a value."""
    global table
    assert frame["county_fips"].is_unique, f"{name}: county_fips not unique"
    table = table.merge(frame, on="county_fips", how="left")
    first_value_col = [c for c in frame.columns if c != "county_fips"][0]
    counts[name] = int(table[first_value_col].notna().sum())


# --- Census population estimates, 2024
pop = pd.read_csv(RAW / "census_co-est2024-alldata_2026-11-03.csv", dtype=str, encoding="latin1")
pop = pop[pop["COUNTY"] != "000"]
add("population_2024", pd.DataFrame({
    "county_fips": pop["STATE"] + pop["COUNTY"],
    "state_name": pop["STNAME"],
    "population_2023": pd.to_numeric(pop["POPESTIMATE2023"]),
    "population_2024": pd.to_numeric(pop["POPESTIMATE2024"]),
}))

# --- Zillow ZORI, typical monthly rent, September 2026
zori = pd.read_csv(RAW / "zillow_zori_county_snapshot_2026-11-03.csv", dtype=str)
add("rent_sep2026", pd.DataFrame({
    "county_fips": zori["StateCodeFIPS"] + zori["MunicipalCodeFIPS"],
    "rent_sep2026": pd.to_numeric(zori["2026-09-30"]),
}))

# --- USDA ERS employment, unemployment, metro status
usda = pd.read_excel(RAW / "usda_ers_Unemployment2023_2026-11-03.xlsx",
                     sheet_name="Unemployment Med HH Income", header=4, dtype={"FIPS_Code": str})
usda = usda[~usda["FIPS_Code"].str.endswith("000")]
emp18 = pd.to_numeric(usda["Employed_2018"], errors="coerce")
emp23 = pd.to_numeric(usda["Employed_2023"], errors="coerce")
add("employed_2023", pd.DataFrame({
    "county_fips": usda["FIPS_Code"],
    "employed_2018": emp18,
    "employed_2023": emp23,
    "job_growth_pct_2018_2023": (emp23 / emp18 - 1) * 100,
    "unemployment_rate_2023": pd.to_numeric(usda["Unemployment_rate_2023"], errors="coerce"),
    "metro_2023": usda["Metro_2023"],
}))

# --- Census CBSA delineation: metro or micro area each county belongs to
cbsa = pd.read_excel(RAW / "census_cbsa_delineation_list1_2023_2026-11-03.xlsx",
                     header=2, dtype=str)
cbsa = cbsa[cbsa["FIPS State Code"].notna()]
add("cbsa_title", pd.DataFrame({
    "county_fips": cbsa["FIPS State Code"] + cbsa["FIPS County Code"],
    "cbsa_title": cbsa["CBSA Title"],
    "cbsa_type": cbsa["Metropolitan/Micropolitan Statistical Area"],
}).drop_duplicates("county_fips"))

# --- County Health Rankings 2025: share of adults 25 to 44 with some post-secondary education (v069)
# The first data row of the file holds variable names, so it is dropped; state rows have county code 000.
chr_ = pd.read_csv(RAW / "chr_analytic_data2025_v3_2026-12-08.csv", dtype=str)
chr_ = chr_.iloc[1:]
chr_ = chr_[chr_["County FIPS Code"] != "000"]
add("education_some_college_pct", pd.DataFrame({
    "county_fips": chr_["5-digit FIPS Code"],
    "education_some_college_pct": (pd.to_numeric(chr_["Some College raw value"], errors="coerce") * 100).round(1),
}))

# --- Census County Business Patterns 2023: arts, entertainment and recreation (NAICS 71) establishments.
# A county that appears in the file but has no NAICS 71 row has zero such establishments.
with zipfile.ZipFile(RAW / "census_cbp23co_2026-12-08.zip") as z:
    cbp = pd.read_csv(z.open("cbp23co.txt"), dtype=str, usecols=["fipstate", "fipscty", "naics", "est"])
cbp = cbp[cbp["fipscty"] != "999"]
cbp["county_fips"] = cbp["fipstate"] + cbp["fipscty"]
in_cbp = set(cbp["county_fips"])
arts = cbp[cbp["naics"] == "71----"].set_index("county_fips")["est"].astype(int)
table["arts_establishments_2023"] = table["county_fips"].map(arts)
table.loc[table["county_fips"].isin(in_cbp) & table["arts_establishments_2023"].isna(),
          "arts_establishments_2023"] = 0
table["arts_per_10k_2023"] = (table["arts_establishments_2023"] / table["population_2023"] * 10000).round(2)
counts["arts_per_10k_2023"] = int(table["arts_per_10k_2023"].notna().sum())

# --- NOAA nClimDiv county monthly average temperature (deg F), 2015 to 2024.
# NOAA numbers states alphabetically (Arkansas = 03), Census uses FIPS (Arkansas = 05),
# so the state code is translated by state name before building the county code.
# NOAA state order from the county readme (codes 01 to 50).
NOAA_ORDER = ["Alabama", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
              "Florida", "Georgia", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
              "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi",
              "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico",
              "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania",
              "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont",
              "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming", "Hawaii", "Alaska"]
assert len(NOAA_ORDER) == 50
census_state = (table.dropna(subset=["state_name"])
                .assign(st=lambda d: d["county_fips"].str[:2]).drop_duplicates("state_name")
                .set_index("state_name")["st"])
noaa_to_census = {f"{i + 1:02d}": census_state[name] for i, name in enumerate(NOAA_ORDER)}

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
noaa = pd.read_fwf(RAW / "noaa_climdiv-tmpccy-v1.0.0-20261207_2026-12-08.txt", header=None,
                   colspecs=[(0, 2), (2, 5), (5, 7), (7, 11)] + [(11 + 7 * i, 18 + 7 * i) for i in range(12)],
                   dtype={0: str, 1: str, 2: str, 3: str}, encoding="latin1")
noaa.columns = ["noaa_state", "county3", "element", "year"] + [f"temp_{m}_f" for m in MONTHS]
noaa = noaa[(noaa["element"] == "02") & noaa["year"].astype(int).between(2015, 2024)]
temp_cols = [f"temp_{m}_f" for m in MONTHS]
noaa[temp_cols] = noaa[temp_cols].where(noaa[temp_cols] > -90)  # -99.99 marks a missing month
noaa["county_fips"] = noaa["noaa_state"].map(noaa_to_census) + noaa["county3"]
add("temp_jan_f", noaa.groupby("county_fips")[temp_cols].mean().round(1).reset_index())

# --- FEMA: distinct disasters declared for each county, 2016 to 2025.
# Biological declarations (COVID-19) are left out: they are not physical disasters.
fema = pd.read_csv(RAW / "fema_disaster_declarations_snapshot_2026-11-03.csv", dtype=str)
fema = fema[(fema["fipsCountyCode"] != "000") & (fema["incidentType"] != "Biological")]
year = pd.to_numeric(fema["declarationDate"].str[:4])
fema = fema[(year >= 2016) & (year <= 2025)]
n = (fema.assign(county_fips=fema["fipsStateCode"] + fema["fipsCountyCode"])
         .groupby("county_fips")["disasterNumber"].nunique().rename("disasters_2016_2025").reset_index())
table = table.merge(n, on="county_fips", how="left")
table["disasters_2016_2025"] = table["disasters_2016_2025"].fillna(0).astype(int)
counts["disasters_2016_2025 (blank means zero)"] = int((table["disasters_2016_2025"] > 0).sum())

table.to_csv(OUT / "county_table.csv", index=False)
print(f"rows={len(table)} columns={table.shape[1]}")
for k, v in counts.items():
    print(f"{k}: {v}")
