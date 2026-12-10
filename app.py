"""Where should a finance graduate live? A county ranking website."""
from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

import scoring as sc

st.set_page_config(page_title="Where should a finance graduate live?", page_icon="🏡", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,800&family=Inter:wght@400;500;600&display=swap');
.stApp { font-family: 'Inter', sans-serif; }
.stApp h1, .stApp h2, .stApp h3 { font-family: 'Fraunces', Georgia, serif; letter-spacing: -0.01em; color: #134E4A; }
.stApp h1 { font-weight: 800; }
@keyframes rise { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: none; } }
@keyframes shimmer { 0% { background-position: 0% 50%; } 100% { background-position: 100% 50%; } }
.hero { background: linear-gradient(120deg, #0F766E, #134E4A, #0F766E); background-size: 200% 200%;
        animation: rise .8s ease both, shimmer 9s ease-in-out infinite alternate;
        color: #FFFBF5; padding: 1.3rem 1.6rem; border-radius: 18px; margin: .4rem 0 1.2rem 0;
        box-shadow: 0 8px 24px rgba(19, 78, 74, .25); }
.hero .eyebrow { text-transform: uppercase; letter-spacing: .12em; font-size: .75rem; opacity: .85; }
.hero .name { font-family: 'Fraunces', Georgia, serif; font-size: 2rem; font-weight: 800; line-height: 1.15; }
.hero .score { font-size: 1.05rem; margin-top: .2rem; }
.hero .facts { margin-top: .6rem; display: flex; flex-wrap: wrap; gap: .5rem; }
.hero .chip { background: rgba(255, 251, 245, .16); padding: .25rem .7rem; border-radius: 999px; font-size: .85rem; }
[data-testid="stMetric"] { background: #F0F5F1; padding: .6rem .9rem; border-radius: 12px; animation: rise .6s ease both; }
[data-testid="stSidebar"] { border-right: 1px solid #D7E3DC; }
.welcome { text-align: center; margin: 8vh auto 1rem auto; padding: 2.2rem 1.6rem; border-radius: 22px; max-width: 640px;
           background: linear-gradient(120deg, #0F766E, #134E4A, #0F766E); background-size: 200% 200%;
           animation: rise .9s ease both, shimmer 9s ease-in-out infinite alternate; color: #FFFBF5;
           box-shadow: 0 12px 32px rgba(19, 78, 74, .3); }
.welcome .eyebrow { text-transform: uppercase; letter-spacing: .14em; font-size: .78rem; opacity: .85; }
.welcome .big { font-family: 'Fraunces', Georgia, serif; font-size: 2.3rem; font-weight: 800; line-height: 1.12; margin: .4rem 0 .6rem 0; }
.welcome .sub { font-size: 1.05rem; opacity: .95; }
.welcome .chips { margin-top: 1rem; display: flex; flex-wrap: wrap; gap: .5rem; justify-content: center; }
.welcome .chip { background: rgba(255, 251, 245, .16); padding: .25rem .8rem; border-radius: 999px; font-size: .85rem; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- welcome screen (its click lets the browser play music)
def enter_site(with_music):
    st.session_state["entered"] = True
    st.session_state["music_on"] = with_music


if not st.session_state.get("entered"):
    st.markdown(
        """<div class="welcome"><div class="eyebrow">A county finder for finance graduates</div>
        <div class="big">Where should a finance graduate live?</div>
        <div class="sub">Tell the site what matters to you and it ranks US counties by how well each one fits,
        then lets you compare two side by side.</div>
        <div class="chips"><span class="chip">8 factors</span><span class="chip">Quick quiz</span>
        <span class="chip">County map</span><span class="chip">Side-by-side comparison</span></div></div>""",
        unsafe_allow_html=True)
    _, middle, _ = st.columns([1, 2, 1])
    with middle:
        st.button("Enter the site 🎵", type="primary", width="stretch", on_click=enter_site, args=(True,))
        st.button("Enter without music", width="stretch", on_click=enter_site, args=(False,))
        st.caption("The music is an original loop. You can pause it or turn it off in the sidebar at any time.")
    st.stop()


@st.cache_data
def load(file_stamp):
    """file_stamp is the data file's modified time, so the cache refreshes when the table is rebuilt."""
    return sc.load_data()


@st.cache_data
def load_music():
    return (Path(__file__).resolve().parent / "assets" / "pop_loop.wav").read_bytes()


df = load(sc.DATA_PATH.stat().st_mtime)
label_to_fips = dict(zip(df["label"], df["county_fips"]))

# ---------------------------------------------------------------- the visitor's input (sidebar form)
st.sidebar.header("What matters to you?")
st.sidebar.caption("Your answers become importances, and the importances become the weights in the ranking.")

family_choice = st.sidebar.selectbox(
    "County where your family lives (optional)",
    ["No family location"] + sorted(df["label"]),
    help="Used only for the Close to family factor. Leave as is if distance to family does not matter.")
family_fips = None if family_choice == "No family location" else label_to_fips[family_choice]

comfy_low, comfy_high = st.sidebar.slider(
    "Comfortable monthly average temperature (°F)", 20, 100, (60, 80),
    help="A month counts as comfortable when its average temperature is inside this range.")

QUIZ = [
    ("rent", "Your first paychecks will be modest. How do you feel about rent?",
     ["Keep it as low as possible", "Reasonable is fine", "I will pay more for the right place"]),
    ("jobs", "How much do you want a job market that is growing?",
     ["A lot, I want opportunity", "It would be nice", "Not a priority"]),
    ("unemployment", "How much does job security in the area matter?",
     ["A lot", "Somewhat", "Little"]),
    ("weather", "Do you want most months to feel comfortable?",
     ["Yes, weather matters a lot", "Somewhat", "I can live with anything"]),
    ("disasters", "How much do hurricanes, wildfires and floods worry you?",
     ["A lot", "Somewhat", "Not much"]),
    ("education", "How much do you want to live among people with some college education?",
     ["A lot", "Somewhat", "Not much"]),
    ("culture", "How much do arts, entertainment and recreation nearby matter to you?",
     ["A lot, I want things to do", "Somewhat", "Not much"]),
    ("family", "How much do you want to live near family?",
     ["Very close", "Within a day's drive", "Distance does not matter"]),
]
QUIZ_POINTS = {0: 9, 1: 5, 2: 1}  # first answer = importance 9, second = 5, third = 1

input_mode = st.sidebar.radio("How do you want to answer?", ["Sliders", "Quick quiz"], horizontal=True)
importance = {}
if input_mode == "Sliders":
    for f in sc.FACTORS:
        if f["key"] == "family" and family_fips is None:
            importance[f["key"]] = 0
            st.sidebar.slider(f"{f['label']} (choose a family county first)", 0, 10, 0,
                              key="imp_family_off", disabled=True)
        else:
            importance[f["key"]] = st.sidebar.slider(f["label"], 0, 10, 5, key=f"imp_{f['key']}")
else:
    with st.sidebar.form("quiz_form"):
        for key, question, options in QUIZ:
            answer = st.radio(question, options, index=1, key=f"quiz_{key}")
            points = QUIZ_POINTS[options.index(answer)]
            importance[key] = 0 if (key == "family" and family_fips is None) else points
        if st.form_submit_button("Show my ranking"):
            st.balloons()
    st.sidebar.caption("Answers count when you press the button. Each answer sets an importance of 9, 5 or 1.")
    if family_fips is None:
        st.sidebar.caption("The family answer counts only after you choose your family's county above.")

st.sidebar.divider()
if st.sidebar.toggle("🎵 Play music", key="music_on", help="A bouncy original loop. Switch it off to stop the music."):
    st.sidebar.audio(load_music(), format="audio/wav", loop=True, autoplay=True)
st.sidebar.caption("Music: an original loop made for this site.")

weights = sc.weights_from_importance(importance)

st.title("Where should a finance graduate live?")
st.write("Tell the sidebar what matters to you. The site ranks US counties by how well each one fits "
         "your answers, and lets you compare two counties side by side.")

if weights is None:
    st.warning("Every importance is 0, so there is nothing to rank. Raise at least one slider in the sidebar.")
    st.stop()

ranked = sc.score_counties(df, weights, comfy_low, comfy_high, family_fips)
n_ranked = len(ranked)
active = [f for f in sc.FACTORS if weights[f["key"]] > 0]
FACTOR_SCALE = alt.Scale(domain=[f["label"] for f in sc.FACTORS],
                         range=["#0F766E", "#F59E0B", "#2563EB", "#DB2777", "#7C3AED", "#16A34A", "#EA580C", "#64748B"])
COUNTY_SCALE = alt.Scale(range=["#0F766E", "#F59E0B"])
best = ranked.iloc[0]
facts = [f"Rent ${best['rent_sep2026']:,.0f} a month", f"Jobs {best['job_growth_pct_2018_2023']:+.1f}% since 2018",
         f"Unemployment {best['unemployment_rate_2023']:.1f}%", f"{best['months_comfortable']:.0f} comfortable months",
         f"{best['disasters_2016_2025']:.0f} disaster declaration" + ("" if best['disasters_2016_2025'] == 1 else "s"),
         f"{best['education_some_college_pct']:.0f}% some college", f"{best['arts_per_10k_2023']:.1f} arts businesses per 10,000"]
if family_fips:
    facts.append(f"{best['miles_to_family']:,.0f} miles from family")
st.markdown(
    f"""<div class="hero"><div class="eyebrow">Your best fit right now</div>
    <div class="name">{best['label']}</div>
    <div class="score">Fit score {best['fit_score']:.1f} out of 100, rank 1 of {n_ranked:,}</div>
    <div class="facts">{''.join(f'<span class="chip">{x}</span>' for x in facts)}</div></div>""",
    unsafe_allow_html=True)
tab_rank, tab_map, tab_compare, tab_method = st.tabs(
    ["Your ranking", "Map", "Compare two counties", "How this works"])

# ---------------------------------------------------------------- tab 1: weights, ranking table, charts
with tab_rank:
    st.subheader("The weights your answers produced")
    weight_table = pd.DataFrame({
        "Factor": [f["label"] for f in sc.FACTORS],
        "Your importance (0 to 10)": [importance[f["key"]] for f in sc.FACTORS],
        "Weight in the fit score (%)": [weights[f["key"]] for f in sc.FACTORS],
    })
    st.dataframe(weight_table, hide_index=True, width="stretch", column_config={
        "Weight in the fit score (%)": st.column_config.ProgressColumn(
            "Weight in the fit score (%)", min_value=0, max_value=100, format="%.1f%%"),
    })

    st.subheader("Best-fitting counties")
    top_n = st.slider("How many counties to show", 5, 100, 20)
    top = ranked.head(top_n)
    show = pd.DataFrame({
        "Rank": top["rank"],
        "County": top["county_name"],
        "State": top["state_abbr"],
        "Fit score (0 to 100)": top["fit_score"],
        "Rent ($ per month)": top["rent_sep2026"],
        "Job growth 2018 to 2023 (%)": top["job_growth_pct_2018_2023"],
        "Unemployment rate 2023 (%)": top["unemployment_rate_2023"],
        "Comfortable months (of 12)": top["months_comfortable"],
        "Disaster declarations 2016 to 2025": top["disasters_2016_2025"],
        "Some college (% of adults 25 to 44)": top["education_some_college_pct"],
        "Arts businesses per 10,000 residents": top["arts_per_10k_2023"],
    })
    if family_fips:
        show["Miles to family"] = top["miles_to_family"]
    st.dataframe(show, hide_index=True, width="stretch", column_config={
        "Fit score (0 to 100)": st.column_config.NumberColumn(format="%.1f"),
        "Rent ($ per month)": st.column_config.NumberColumn(format="$%.0f"),
        "Job growth 2018 to 2023 (%)": st.column_config.NumberColumn(format="%.1f"),
        "Unemployment rate 2023 (%)": st.column_config.NumberColumn(format="%.1f"),
        "Comfortable months (of 12)": st.column_config.NumberColumn(format="%d"),
        "Some college (% of adults 25 to 44)": st.column_config.NumberColumn(format="%.1f"),
        "Arts businesses per 10,000 residents": st.column_config.NumberColumn(format="%.1f"),
        "Miles to family": st.column_config.NumberColumn(format="%d"),
    })
    st.download_button("Download this table as CSV", show.to_csv(index=False), "my_county_ranking.csv", "text/csv")
    st.caption(f"Ranked out of {n_ranked:,} counties that have a value for every factor. "
               "See How this works for the counties left out.")

    st.subheader("Charts")
    c1, c2 = st.columns(2)
    chart_n = min(top_n, 20)
    bars = ranked.head(chart_n)
    with c1:
        st.markdown(f"**Fit score of the top {chart_n} counties**")
        st.altair_chart(
            alt.Chart(bars).mark_bar(color="#0F766E").encode(
                x=alt.X("fit_score:Q", title="Fit score (0 to 100)", scale=alt.Scale(domain=[0, 100])),
                y=alt.Y("label:N", sort=None, title=None, axis=alt.Axis(labelLimit=220)),
                tooltip=[alt.Tooltip("label:N", title="County"),
                         alt.Tooltip("fit_score:Q", title="Fit score", format=".1f"),
                         alt.Tooltip("rank:Q", title="Rank")],
            ).properties(height=22 * chart_n + 40), width="stretch")
    with c2:
        st.markdown("**What builds the fit score of the top 10 counties**")
        parts = ranked.head(10).melt(id_vars=["label"], value_vars=[f"points_{f['key']}" for f in active],
                                     var_name="key", value_name="points")
        parts["Factor"] = parts["key"].str.replace("points_", "").map(
            {f["key"]: f["label"] for f in sc.FACTORS})
        st.altair_chart(
            alt.Chart(parts).mark_bar().encode(
                x=alt.X("points:Q", title="Points of fit score (weight times factor score)"),
                y=alt.Y("label:N", sort=list(ranked.head(10)["label"]), title=None, axis=alt.Axis(labelLimit=220)),
                color=alt.Color("Factor:N", scale=FACTOR_SCALE),
                tooltip=[alt.Tooltip("label:N", title="County"), "Factor:N",
                         alt.Tooltip("points:Q", title="Points", format=".1f")],
            ).properties(height=22 * 10 + 60), width="stretch")

    st.markdown("**Every ranked county: rent against job growth, shaded by fit score**")
    st.altair_chart(
        alt.Chart(ranked).mark_circle(size=40, opacity=0.8).encode(
            x=alt.X("rent_sep2026:Q", title="Typical rent, September 2026 ($ per month)"),
            y=alt.Y("job_growth_pct_2018_2023:Q", title="Change in employed residents, 2018 to 2023 (%)"),
            color=alt.Color("fit_score:Q", title="Fit score", scale=alt.Scale(scheme="tealblues")),
            tooltip=[alt.Tooltip("label:N", title="County"),
                     alt.Tooltip("fit_score:Q", title="Fit score", format=".1f"),
                     alt.Tooltip("rent_sep2026:Q", title="Rent ($ per month)", format=",.0f"),
                     alt.Tooltip("job_growth_pct_2018_2023:Q", title="Job growth (%)", format=".1f")],
        ).properties(height=380).interactive(), width="stretch")

# ---------------------------------------------------------------- map tab
with tab_map:
    st.subheader("Where the best-fitting counties are")
    st.caption("Each dot is a ranked county. Gold dots fit less well and dark teal dots fit better; orange dots are the top counties. "
               "Hover over a dot for its details.")
    map_top = st.slider("How many top counties to highlight in orange", 5, 100, 20, key="map_top")
    m = ranked[["label", "lat", "lon", "fit_score", "rank", "rent_sep2026"]].copy()
    t = (m["fit_score"] / 100).clip(0, 1)
    m["r"] = (245 + (12 - 245) * t).round().astype(int)
    m["g"] = (200 + (80 - 200) * t).round().astype(int)
    m["b"] = (80 + (90 - 80) * t).round().astype(int)
    m["fit_text"] = m["fit_score"].map("{:.1f}".format)
    m["rent_text"] = m["rent_sep2026"].map("{:,.0f}".format)
    base = pdk.Layer("ScatterplotLayer", data=m, get_position=["lon", "lat"], get_fill_color=["r", "g", "b", 200],
                     get_radius=9000, radius_min_pixels=3, radius_max_pixels=16, pickable=True)
    hi = pdk.Layer("ScatterplotLayer", data=m[m["rank"] <= map_top], get_position=["lon", "lat"],
                   get_fill_color=[234, 88, 12, 235], get_line_color=[255, 255, 255], stroked=True,
                   line_width_min_pixels=1, get_radius=16000, radius_min_pixels=6, radius_max_pixels=22, pickable=True)
    tip = {"html": "<b>{label}</b><br/>Rank {rank}<br/>Fit score {fit_text}<br/>Rent ${rent_text} a month"}
    st.pydeck_chart(pdk.Deck(layers=[base, hi], tooltip=tip, map_style="light",
                             initial_view_state=pdk.ViewState(latitude=38.5, longitude=-96, zoom=3.1)),
                    width="stretch", height=560)

# ---------------------------------------------------------------- tab 2: compare two counties
with tab_compare:
    st.subheader("Compare two counties")
    st.caption(f"Pick from the {n_ranked:,} ranked counties. Scores and ranks use the weights from your answers.")
    options = sorted(ranked["label"])
    default_a = options.index("Benton County, AR") if "Benton County, AR" in options else 0
    default_b = options.index("Pulaski County, AR") if "Pulaski County, AR" in options else 1
    ca, cb = st.columns(2)
    name_a = ca.selectbox("First county", options, index=default_a)
    name_b = cb.selectbox("Second county", options, index=default_b)
    a = ranked[ranked["label"] == name_a].iloc[0]
    b = ranked[ranked["label"] == name_b].iloc[0]

    m1, m2 = st.columns(2)
    m1.metric(f"{name_a}: fit score", f"{a['fit_score']:.1f}")
    m1.caption(f"Rank {int(a['rank'])} of {n_ranked:,}")
    m2.metric(f"{name_b}: fit score", f"{b['fit_score']:.1f}")
    m2.caption(f"Rank {int(b['rank'])} of {n_ranked:,}")

    rows = []
    for f in sc.FACTORS:
        if f["key"] == "family" and family_fips is None:
            continue
        va, vb = a[f["column"]], b[f["column"]]
        if va == vb:
            winner = "Tie"
        elif (va > vb) == (f["better"] == "higher"):
            winner = name_a
        else:
            winner = name_b
        rows.append({
            "Factor": f["label"], "Unit": f["unit"],
            name_a: f["fmt"].format(va), name_b: f["fmt"].format(vb),
            "Better county": winner,
            "Weight (%)": f"{weights[f['key']]:.1f}",
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    long = []
    for f in sc.FACTORS:
        if f["key"] == "family" and family_fips is None:
            continue
        for nm, row in ((name_a, a), (name_b, b)):
            long.append({"Factor": f["label"], "County": nm, "Score": row[f"pct_{f['key']}"]})
    long = pd.DataFrame(long)
    d1, d2 = st.columns(2)
    with d1:
        st.markdown("**Score on each factor (100 is best, 0 is worst; tied counties share a position)**")
        st.altair_chart(
            alt.Chart(long).mark_bar().encode(
                y=alt.Y("Factor:N", title=None, sort=None),
                x=alt.X("Score:Q", title="Factor score (0 to 100)", scale=alt.Scale(domain=[0, 100])),
                yOffset="County:N", color=alt.Color("County:N", title="County", scale=COUNTY_SCALE),
                tooltip=["County:N", "Factor:N", alt.Tooltip("Score:Q", format=".1f")],
            ).properties(height=320), width="stretch")
    with d2:
        st.markdown("**Average temperature by month, 2015 to 2024 (shaded band is your comfortable range)**")
        temps = pd.DataFrame({
            "Month": sc.MONTH_NAMES * 2,
            "County": [name_a] * 12 + [name_b] * 12,
            "Temperature (°F)": list(a[sc.TEMP_COLS]) + list(b[sc.TEMP_COLS]),
        })
        band = alt.Chart(pd.DataFrame({"lo": [comfy_low], "hi": [comfy_high]})).mark_rect(
            opacity=0.15, color="green").encode(y="lo:Q", y2="hi:Q")
        lines = alt.Chart(temps).mark_line(point=True).encode(
            x=alt.X("Month:N", sort=sc.MONTH_NAMES, title=None),
            y=alt.Y("Temperature (°F):Q", scale=alt.Scale(zero=False)),
            color=alt.Color("County:N", title="County", scale=COUNTY_SCALE),
            tooltip=["County:N", "Month:N", alt.Tooltip("Temperature (°F):Q", format=".1f")])
        st.altair_chart((band + lines).properties(height=320), width="stretch")

# ---------------------------------------------------------------- tab 3: methodology
with tab_method:
    n_total = len(df)
    miss_rent = int(df["rent_sep2026"].isna().sum())
    miss_weather = int(df[sc.TEMP_COLS].isna().any(axis=1).sum())
    miss_jobs = int(df[["job_growth_pct_2018_2023", "unemployment_rate_2023"]].isna().any(axis=1).sum())
    miss_edu = int(df["education_some_college_pct"].isna().sum())
    miss_culture = int(df["arts_per_10k_2023"].isna().sum())
    best_disaster_score = float(ranked["pct_disasters"].max())
    n_tied_disasters = int((ranked["pct_disasters"] == ranked["pct_disasters"].max()).sum())
    st.header("How this works")
    st.write(
        "The site ranks US counties by how well each one fits what you said matters to you. Everything "
        "comes from public data, joined on the five-digit county code (state plus county, kept as text so "
        "codes such as 05007 keep their leading zero).")

    st.subheader("1. The factors, their sources and dates")
    st.dataframe(pd.DataFrame({
        "Factor": [f["label"] for f in sc.FACTORS],
        "What it measures": [f["meaning"] for f in sc.FACTORS],
        "Unit": [f["unit"] for f in sc.FACTORS],
        "Better when": [f["better"] + (" (more months)" if f["key"] == "weather" else "") for f in sc.FACTORS],
        "Source": [f["source"] for f in sc.FACTORS],
        "Date": [f["date"] for f in sc.FACTORS],
    }), hide_index=True, width="stretch")
    st.write(
        "Three factors come from sources added after the first county table: weather (NOAA), education "
        "(County Health Rankings) and culture (Census County Business Patterns), each joined by county code. "
        "NOAA numbers the states "
        "alphabetically (Arkansas is 03), so its state numbers were translated to Census order "
        "(Arkansas is 05) by state name before the join. County names and the list of counties come from "
        "the Census Bureau 2025 Gazetteer.")

    st.subheader("2. How your answers become weights")
    st.write(
        "With the sliders you give each factor an importance from 0 to 10. With the quick quiz each answer sets an "
        "importance of 9, 5 or 1 (strong, middle, weak preference). A factor's weight is its importance divided by "
        "the sum of all importances, times 100, so the weights always add up to 100%. Close to family only "
        "counts when you choose a county where your family lives; otherwise its weight is 0. "
        "Your current weights:")
    st.dataframe(weight_table, hide_index=True, width="stretch", column_config={
        "Weight in the fit score (%)": st.column_config.NumberColumn(format="%.1f%%")})

    st.subheader("3. How the fit score is computed")
    st.write(
        f"Each factor first turns into a score from 0 to 100 among the {n_ranked:,} ranked counties, based on "
        "the county's position when all ranked counties are sorted from worst to best on that factor. Best means "
        "highest for job outlook, comfortable weather, education and culture, and lowest for rent, unemployment, "
        "disasters and distance to family. A county that is alone in having the best value scores 100, and a county "
        "alone in having the worst value scores 0. Counties with exactly equal values share the average of the "
        "positions they occupy, so when several counties tie for best they all score a little below 100, and "
        "when several tie for worst they all score a little above 0. "
        f"For example, {n_tied_disasters:,} ranked counties tie for the fewest disaster declarations, so each of "
        f"them scores {best_disaster_score:.1f} on Few disasters, not 100. The fit score is the weighted "
        "average of a county's factor scores: the sum, over factors, of weight times factor score, divided "
        "by 100. A fit score of 100 would mean first place on every factor you care about. The ranking orders "
        "counties by fit score, and the rank of a county in the comparison is its place in the same list.")
    st.write(
        f"Comfortable weather counts the months (out of 12) whose average temperature from 2015 to 2024 falls "
        f"between {comfy_low} and {comfy_high} °F, the range you chose in the sidebar.")

    st.subheader("4. Caveats")
    st.markdown(
        f"- **Counties left out.** The table has {n_total:,} counties and county equivalents; {n_ranked:,} have a "
        f"value for every factor and are ranked. {miss_rent:,} lack a rent value (Zillow publishes rent only "
        f"for counties with enough rental data, so small rural counties are mostly missing), {miss_weather} lack "
        f"NOAA temperatures (Puerto Rico, the District of Columbia, one Virginia independent city, and Connecticut's "
        f"nine planning regions, because NOAA still uses Connecticut's old counties), {miss_jobs} lack a job "
        f"or unemployment value, and {miss_edu} lack an education value and {miss_culture} a culture value "
        "(Puerto Rico plus a few counties in Texas and Hawaii where the source has no figure). "
        "A county with any blank is not ranked.\n"
        "- **Scores are relative.** A factor score says where a county stands among the ranked counties, not "
        "whether the value is good in absolute terms. Changing the sliders or the temperature range changes "
        "the scores.\n"
        "- **No salary data.** The question is about a finance salary, but this site does not use pay. Job "
        "outlook is the change in all employed residents, not finance jobs or openings.\n"
        "- **Different dates.** Rent is from September 2026, jobs and unemployment from 2018 to 2023, weather "
        "from 2015 to 2024, disasters from 2016 to 2025, education from the 2025 County Health Rankings release "
        "and arts businesses from 2023.\n"
        "- **Culture favors resort counties.** Businesses per 10,000 residents is very high in tourism and "
        "resort counties (for example, Teton County, Wyoming has about 49 arts and recreation businesses per "
        "10,000 residents, while the typical ranked county has about 4). Because scores are positions in the "
        "sorted list, these counties take the top of the culture scale, and in a small county a handful of "
        "businesses can move the rate a lot. The count includes golf courses, ski resorts, fitness centers "
        "and similar businesses, not only theaters and museums.\n"
        "- **Education is an estimate.** The share of adults with some college comes from County Health "
        "Rankings and is a survey-based estimate, less precise for small counties.\n"
        "- **County averages hide local differences.** Large counties mix very different neighborhoods; rent "
        "and temperature are county-wide typical values.\n"
        "- **Disasters are counted, not sized.** Each distinct federal declaration that covered the county "
        "counts once, whether it was a small storm or a major flood. COVID-19 declarations are excluded "
        "because they are not physical disasters.\n"
        "- **Extreme rents.** A few resort counties have very high rents, such as Pitkin County, Colorado "
        "(about $12,100 a month, while the next highest county is about $4,800). These are real values from "
        "Zillow's data, not errors. They stretch the rent axis on the scatter chart, but they do not distort "
        "the fit score, which uses each county's position in the sorted list.\n"
        "- **Distance is straight-line.** Miles to family are measured between county centers, not by road.")
