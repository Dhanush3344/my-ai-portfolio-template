import json
import math
import os
import re
from datetime import timedelta
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from groq import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    Groq,
    NotFoundError,
    RateLimitError,
)

load_dotenv()

APP_DIR = Path(__file__).resolve().parent
PROMPTS_DIR = APP_DIR / "prompts"

REQUIRED_COLUMNS = ["date", "city", "pm25", "pm10", "no2", "aqi"]
NUMERIC_COLUMNS = ["pm25", "pm10", "no2", "aqi"]

# Continuous official NAQI upper bounds (0-50, >50-100, >100-200, >200-300, >300-400, >400-500).
AQI_BANDS = [
    (0.0, 50.0, "Good"),
    (50.0, 100.0, "Satisfactory"),
    (100.0, 200.0, "Moderate"),
    (200.0, 300.0, "Poor"),
    (300.0, 400.0, "Very Poor"),
    (400.0, 500.0, "Severe"),
]
OFFICIAL_CATEGORIES = [label for _, _, label in AQI_BANDS]
ALL_CATEGORIES = OFFICIAL_CATEGORIES + ["Above 500"]

CATEGORY_COLORS = {
    "Good": "#2e8b57",
    "Satisfactory": "#9acd32",
    "Moderate": "#f0c419",
    "Poor": "#ff8c00",
    "Very Poor": "#e34a33",
    "Severe": "#8b0000",
    "Above 500": "#4a001f",
}

DEFAULT_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "Custom...",
]


def aqi_category(value):
    """Return the official AQI category for a scalar reading or weekly average."""
    if pd.isna(value):
        return "Unknown"
    value = float(value)
    if not math.isfinite(value) or value < 0:
        return "Invalid"
    if value <= 50.0:
        return "Good"
    for lower, upper, category in AQI_BANDS[1:]:
        if lower < value <= upper:
            return category
    return "Above 500"


def map_aqi_categories(series):
    """Map a pandas Series of AQI values to categories using pd.cut."""
    bins = [-1e-9, 50.0, 100.0, 200.0, 300.0, 400.0, 500.0, float("inf")]
    return pd.cut(series, bins=bins, labels=ALL_CATEGORIES, right=True).astype(str)


def read_csv_upload(uploaded_file):
    """Read an uploaded CSV file with clear error handling for empty or malformed files."""
    try:
        return pd.read_csv(uploaded_file)
    except pd.errors.EmptyDataError as error:
        raise ValueError("The uploaded CSV is empty.") from error
    except pd.errors.ParserError as error:
        raise ValueError("The uploaded file could not be parsed as valid CSV.") from error
    except UnicodeDecodeError as error:
        raise ValueError("The uploaded CSV is not valid UTF-8 text.") from error


def validate_and_clean(data):
    """Validate required CSV schema/types and compute row-level AQI categories with pandas."""
    if data is None or data.empty:
        raise ValueError("The uploaded CSV is empty.")

    missing = [column for column in REQUIRED_COLUMNS if column not in data.columns]
    if missing:
        raise ValueError("Missing required column(s): " + ", ".join(missing))

    df = data[REQUIRED_COLUMNS].copy()
    if df["city"].isna().any():
        raise ValueError("City names cannot be missing or empty.")

    df["city"] = df["city"].astype(str).str.strip()
    if (df["city"] == "").any():
        raise ValueError("City names cannot be empty.")

    raw_dates = df["date"].astype(str).str.strip()
    df["date"] = pd.to_datetime(raw_dates, format="%Y-%m-%d", errors="coerce")
    if df["date"].isna().any():
        raise ValueError("Some dates are invalid. Use YYYY-MM-DD format.")

    for column in NUMERIC_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce")
        if df[column].isna().any():
            raise ValueError(f"Column '{column}' contains missing or non-numeric values.")
        if not df[column].map(math.isfinite).all():
            raise ValueError(f"Column '{column}' contains non-finite values.")
        if (df[column] < 0).any():
            raise ValueError(f"Column '{column}' cannot contain negative values.")

    df["category"] = map_aqi_categories(df["aqi"])
    return df.sort_values(["city", "date"]).reset_index(drop=True)


def weekly_summary(city_df):
    """Compute weekly pollutant averages, extrema, missing days, and AQI category with pandas."""
    ordered = city_df.sort_values("date")
    averages = ordered[NUMERIC_COLUMNS].mean()
    worst = ordered.loc[ordered["aqi"].idxmax()]
    best = ordered.loc[ordered["aqi"].idxmin()]
    days_recorded = int(ordered["date"].nunique())
    avg_aqi = round(float(averages["aqi"]), 2)
    return {
        "days_recorded": days_recorded,
        "missing_days": max(0, 7 - days_recorded),
        "averages": {key: round(float(value), 2) for key, value in averages.items()},
        "category": aqi_category(avg_aqi),
        "worst_day": {"date": worst["date"].strftime("%Y-%m-%d"), "aqi": round(float(worst["aqi"]), 2)},
        "best_day": {"date": best["date"].strftime("%Y-%m-%d"), "aqi": round(float(best["aqi"]), 2)},
    }


def get_client():
    """Create a Groq client from Streamlit Secrets or .env without ever storing keys in code."""
    api_key = None
    try:
        api_key = st.secrets.get("GROQ_API_KEY", None)
    except Exception:
        pass
    api_key = (api_key or os.getenv("GROQ_API_KEY") or "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise RuntimeError("Groq API key not found. Add GROQ_API_KEY to .env or Streamlit Secrets.")
    return Groq(api_key=api_key)


def load_prompt_template(filename):
    """Load a prompt template from the prompts/ directory."""
    path = PROMPTS_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Prompt template missing: {path}")
    return path.read_text(encoding="utf-8")


def build_prompt(city_name, summary, start_date, end_date, source_name):
    """Populate the weekly public report prompt with pandas-computed facts only."""
    template = load_prompt_template("weekly_report_prompt.txt")
    return template.format(
        city_name=city_name,
        start_date=start_date,
        end_date=end_date,
        days_recorded=summary["days_recorded"],
        pm25=summary["averages"]["pm25"],
        pm10=summary["averages"]["pm10"],
        no2=summary["averages"]["no2"],
        aqi=summary["averages"]["aqi"],
        category=summary["category"],
        worst_date=summary["worst_day"]["date"],
        worst_aqi=summary["worst_day"]["aqi"],
        best_date=summary["best_day"]["date"],
        best_aqi=summary["best_day"]["aqi"],
        source_name=source_name.strip() or "Uploaded CSV dataset",
    )


def build_comparison_prompt(city_a, summary_a, city_b, summary_b, start_date, end_date):
    """Populate the two-city comparison prompt with pandas-computed summaries only."""
    template = load_prompt_template("city_comparison_prompt.txt")
    return template.format(
        start_date=start_date,
        end_date=end_date,
        city_a=city_a,
        category_a=summary_a["category"],
        aqi_a=summary_a["averages"]["aqi"],
        pm25_a=summary_a["averages"]["pm25"],
        days_a=summary_a["days_recorded"],
        city_b=city_b,
        category_b=summary_b["category"],
        aqi_b=summary_b["averages"]["aqi"],
        pm25_b=summary_b["averages"]["pm25"],
        days_b=summary_b["days_recorded"],
    )


def call_groq(prompt, model):
    """Invoke Groq chat completions with clear error messages for API and empty-output failures."""
    if not model or not model.strip():
        raise ValueError("Please specify a Groq model name in the sidebar.")
    client = get_client()
    try:
        kwargs = {}
        if model.strip().startswith("openai/gpt-oss"):
            kwargs["reasoning_effort"] = "low"
        response = client.chat.completions.create(
            model=model.strip(),
            messages=[
                {
                    "role": "system",
                    "content": "Follow the supplied pandas statistics exactly. Never calculate or alter statistics or AQI categories.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=4096,
            **kwargs,
        )
    except AuthenticationError as error:
        raise RuntimeError("Invalid Groq API key. Check GROQ_API_KEY in .env or Streamlit Secrets.") from error
    except NotFoundError as error:
        raise RuntimeError(f"Groq model '{model}' was not found or is unavailable on your account.") from error
    except RateLimitError as error:
        raise RuntimeError("Groq API rate limit reached. Wait a moment and try again.") from error
    except APIConnectionError as error:
        raise RuntimeError("Could not reach the Groq API. Check your internet connection.") from error
    except APIError as error:
        raise RuntimeError(f"Groq API error: {error}") from error

    if not response.choices:
        raise RuntimeError("Groq returned an empty response.")
    choice = response.choices[0]
    if getattr(choice, "finish_reason", None) == "length":
        raise RuntimeError("Groq output was truncated before completion. Please try generating again.")
    content = (choice.message.content or "").strip()
    if not content:
        raise RuntimeError("Groq returned empty text.")
    return content


def extract_json(content):
    """Extract and parse a JSON object from raw model output."""
    cleaned = content.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            raise ValueError("AI output did not contain valid JSON.")
        return json.loads(match.group(0))


def find_conflicting_categories(text, allowed_categories):
    """Return any official/special category labels present in text that are not in allowed_categories."""
    allowed = set(allowed_categories)
    disallowed = [name for name in ALL_CATEGORIES if name not in allowed]
    # Sort longer multi-word names first (e.g., 'Very Poor' before 'Poor').
    disallowed.sort(key=len, reverse=True)
    found = []
    scrubbed = text
    for name in disallowed:
        pattern = re.compile(rf"\b{re.escape(name)}\b", re.IGNORECASE)
        if pattern.search(scrubbed):
            found.append(name)
            scrubbed = pattern.sub("", scrubbed)
    return found


def validate_ai_report(payload, expected_category):
    """Enforce Critical AI Rule: reject AI output if category, structure, or prose conflicts."""
    if not isinstance(payload, dict):
        raise ValueError("AI response is not a JSON object.")

    returned_category = payload.get("category")
    if returned_category != expected_category:
        raise ValueError(
            f"AI category mismatch. Pandas calculated '{expected_category}', "
            f"but AI returned '{returned_category}'. Output rejected."
        )

    report = payload.get("report")
    precautions = payload.get("precautions")
    if not isinstance(report, str) or len(report.strip()) < 50:
        raise ValueError("AI report is missing or too short.")
    if (
        not isinstance(precautions, list)
        or len(precautions) != 3
        or not all(isinstance(item, str) and item.strip() for item in precautions)
    ):
        raise ValueError("AI must return exactly 3 non-empty precautions.")

    conflicts = find_conflicting_categories(report, [expected_category])
    if conflicts:
        raise ValueError("AI report contains a conflicting AQI category: " + ", ".join(conflicts))

    return report.strip(), [item.strip() for item in precautions]


def validate_ai_comparison(text, category_a, category_b):
    """Validate that city comparison is one paragraph and preserves both pandas AQI categories."""
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("AI returned an empty city comparison.")

    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", cleaned) if part.strip()]
    if len(paragraphs) > 1:
        raise ValueError("AI comparison must be a single paragraph.")

    single_para = re.sub(r"\s*\n\s*", " ", paragraphs[0]).strip()
    for expected_label in (category_a, category_b):
        if not re.search(rf"\b{re.escape(expected_label)}\b", single_para):
            raise ValueError(f"AI comparison omitted the pandas category '{expected_label}'.")

    conflicts = find_conflicting_categories(single_para, [category_a, category_b])
    if conflicts:
        raise ValueError("AI comparison introduced a conflicting AQI category: " + ", ".join(conflicts))

    return single_para


def make_chart(city_df, city_name):
    """Create a Plotly AQI trend line chart shaded with official AQI category colour bands."""
    plot_df = city_df.sort_values("date")
    fig = go.Figure()

    bands = list(AQI_BANDS)
    max_aqi = float(plot_df["aqi"].max())
    if max_aqi > 500.0:
        upper_bound = max(550.0, round(max_aqi * 1.08, 1))
        bands.append((500.0, upper_bound, "Above 500"))

    for low, high, label in bands:
        fig.add_hrect(
            y0=low,
            y1=high,
            fillcolor=CATEGORY_COLORS[label],
            opacity=0.12,
            line_width=0,
            annotation_text=label,
            annotation_position="top left",
        )

    fig.add_trace(
        go.Scatter(
            x=plot_df["date"],
            y=plot_df["aqi"],
            mode="lines+markers",
            name="Daily AQI",
            line=dict(width=3, color="#1f4e78"),
            marker=dict(size=8, color="#1f4e78"),
            customdata=plot_df[["category"]],
            hovertemplate="%{x|%d %b %Y}<br>AQI: %{y}<br>Category: %{customdata[0]}<extra></extra>",
        )
    )
    fig.update_layout(
        title=f"AQI trend — {city_name}",
        xaxis_title="Date",
        yaxis_title="AQI",
        template="plotly_white",
        height=440,
        hovermode="x unified",
        yaxis=dict(rangemode="tozero"),
    )
    return fig


def build_download_text(city_name, date_range, summary, report, precautions, source_name, comparison_text=None):
    """Format the verified weekly report, stats, precautions, and source for TXT download."""
    lines = [
        "City Air Quality Weekly Report",
        "=" * 32,
        f"City: {city_name}",
        f"Date range: {date_range}",
        f"Dataset source: {source_name}",
        f"Days recorded: {summary['days_recorded']} of 7 (Missing days: {summary['missing_days']})",
        f"Pandas-verified AQI category: {summary['category']}",
        (
            f"Weekly averages: AQI {summary['averages']['aqi']}, "
            f"PM2.5 {summary['averages']['pm25']} µg/m³, "
            f"PM10 {summary['averages']['pm10']} µg/m³, "
            f"NO2 {summary['averages']['no2']} µg/m³"
        ),
        f"Worst day: {summary['worst_day']['date']} (AQI {summary['worst_day']['aqi']})",
        f"Best day: {summary['best_day']['date']} (AQI {summary['best_day']['aqi']})",
        "",
        "Public Weekly Report:",
        report,
        "",
        "Three General Precautions (informational only, not medical treatment):",
        *[f"- {item}" for item in precautions],
    ]
    if comparison_text:
        lines.extend(["", "Two-City Comparison:", comparison_text])
    return "\n".join(lines) + "\n"


def render_app():
    """Run the Streamlit UI."""
    st.set_page_config(page_title="City Air Quality Report Generator", page_icon="🌫️", layout="wide")
    st.title("🌫️ City Air Quality Report Generator")
    st.caption("Turn daily air-quality readings into a clear weekly public report.")

    with st.sidebar:
        st.header("Settings")
        selected_model = st.selectbox(
            "Groq model",
            options=DEFAULT_MODELS,
            index=0,
            help="Select an available Groq chat model or choose Custom... to enter another model ID.",
        )
        if selected_model == "Custom...":
            model_name = st.text_input("Custom Groq model ID", value="openai/gpt-oss-120b")
        else:
            model_name = selected_model

        source_name = st.text_input("Dataset source", value="Sample synthetic dataset (air_quality.csv)")
        st.caption("Keep your API key private. Never paste it into app.py or commit it to GitHub.")
        st.caption("Responsible AI: Precautions are general safety guidance, not medical treatment. Do not upload personal or confidential data.")

    uploaded_file = st.file_uploader("Upload air_quality.csv", type=["csv"])
    if uploaded_file is None:
        st.info("Upload a CSV containing: date, city, pm25, pm10, no2, aqi. A sample CSV is included in data/air_quality.csv.")
        st.stop()

    try:
        raw_df = read_csv_upload(uploaded_file)
        df = validate_and_clean(raw_df)
    except Exception as error:
        st.error(f"CSV validation error: {error}")
        st.stop()

    st.subheader("Dataset preview")
    st.dataframe(df, use_container_width=True)
    st.caption(f"{len(df)} valid rows · {df['city'].nunique()} cities · {df['date'].min().date()} to {df['date'].max().date()}")

    cities = sorted(df["city"].unique().tolist())
    col1, col2 = st.columns(2)
    with col1:
        selected_city = st.selectbox("Select city", cities)
    with col2:
        first_date = df["date"].min().date()
        default_monday = first_date - timedelta(days=first_date.weekday())
        selected_week_start = st.date_input("Week starting", value=default_monday)

    week_start = pd.Timestamp(selected_week_start)
    week_end = week_start + pd.Timedelta(days=6)
    week_df = df[(df["date"] >= week_start) & (df["date"] <= week_end)]
    city_week = week_df[week_df["city"] == selected_city].copy()

    if city_week.empty:
        st.warning("No records found for this city in the selected week.")
        st.stop()

    summary = weekly_summary(city_week)
    date_range_str = f"{week_start.date()} to {week_end.date()}"

    st.subheader(f"Weekly summary — {selected_city} ({date_range_str})")
    r1_c1, r1_c2, r1_c3, r1_c4 = st.columns(4)
    r1_c1.metric("Average AQI", summary["averages"]["aqi"])
    r1_c2.metric("AQI category", summary["category"])
    r1_c3.metric("Days recorded", f"{summary['days_recorded']} / 7")
    r1_c4.metric("Missing days", summary["missing_days"])

    r2_c1, r2_c2, r2_c3 = st.columns(3)
    r2_c1.metric("Average PM2.5", f"{summary['averages']['pm25']} µg/m³")
    r2_c2.metric("Average PM10", f"{summary['averages']['pm10']} µg/m³")
    r2_c3.metric("Average NO2", f"{summary['averages']['no2']} µg/m³")

    st.write(f"**Worst day:** {summary['worst_day']['date']} (AQI {summary['worst_day']['aqi']})")
    st.write(f"**Best day:** {summary['best_day']['date']} (AQI {summary['best_day']['aqi']})")

    if summary["days_recorded"] < 7:
        st.info(f"Partial week notice: Only {summary['days_recorded']} of 7 days have readings in this selected week.")
    if summary["category"] == "Above 500" or float(city_week["aqi"].max()) > 500.0:
        st.warning("Extreme AQI alert: One or more readings exceed 500 and are labeled 'Above 500' outside the standard 0–500 bands.")

    st.plotly_chart(make_chart(city_week, selected_city), use_container_width=True)

    report_key = f"{selected_city}|{week_start.date()}"
    comparison_key = f"cmp|{week_start.date()}"

    st.divider()
    st.subheader("AI weekly public report")
    if st.button("Generate weekly report", type="primary"):
        with st.spinner("Generating report with Groq..."):
            try:
                prompt = build_prompt(selected_city, summary, week_start.date(), week_end.date(), source_name)
                raw_output = call_groq(prompt, model_name)
                payload = extract_json(raw_output)
                report, precautions = validate_ai_report(payload, summary["category"])
                st.session_state["weekly_report_state"] = {
                    "key": report_key,
                    "city": selected_city,
                    "range": date_range_str,
                    "category": summary["category"],
                    "summary": summary,
                    "report": report,
                    "precautions": precautions,
                    "source": source_name.strip() or "Uploaded CSV dataset",
                }
                st.success("Report generated and pandas AQI category validation passed.")
            except Exception as error:
                st.error(f"Could not generate a valid report: {error}")

    saved_report = st.session_state.get("weekly_report_state")
    if saved_report and saved_report.get("key") == report_key:
        word_count = len(saved_report["report"].split())
        st.markdown(f"**Pandas-verified category:** `{saved_report['category']}` · **Word count:** {word_count} words")
        st.write(saved_report["report"])
        st.markdown("**Three general precautions** *(informational only — not medical treatment)*")
        for item in saved_report["precautions"]:
            st.write(f"• {item}")

        saved_cmp = st.session_state.get("comparison_state")
        cmp_text = saved_cmp["text"] if saved_cmp and saved_cmp.get("week_key") == comparison_key else None
        downloadable = build_download_text(
            saved_report["city"],
            saved_report["range"],
            saved_report["summary"],
            saved_report["report"],
            saved_report["precautions"],
            saved_report["source"],
            comparison_text=cmp_text,
        )
        safe_city = re.sub(r"[^a-zA-Z0-9_-]+", "_", saved_report["city"]).strip("_").lower() or "city"
        st.download_button(
            "Download report as TXT",
            downloadable,
            file_name=f"air_quality_report_{safe_city}_{week_start.date()}.txt",
            mime="text/plain",
        )

    st.divider()
    st.subheader("Compare two cities")
    compare_cities = [city for city in cities if not week_df[week_df["city"] == city].empty]
    if len(compare_cities) < 2:
        st.info("At least two cities with records in the selected week are needed for comparison.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            city_a = st.selectbox("First city", compare_cities, index=0, key="compare_a")
        with c2:
            city_b = st.selectbox("Second city", compare_cities, index=1, key="compare_b")
        if st.button("Compare cities"):
            if city_a == city_b:
                st.warning("Choose two different cities.")
            else:
                with st.spinner("Comparing cities with Groq..."):
                    try:
                        sum_a = weekly_summary(week_df[week_df["city"] == city_a])
                        sum_b = weekly_summary(week_df[week_df["city"] == city_b])
                        cmp_prompt = build_comparison_prompt(
                            city_a, sum_a, city_b, sum_b, week_start.date(), week_end.date()
                        )
                        raw_comparison = call_groq(cmp_prompt, model_name)
                        comparison = validate_ai_comparison(raw_comparison, sum_a["category"], sum_b["category"])
                        st.session_state["comparison_state"] = {
                            "week_key": comparison_key,
                            "pair": f"{city_a} vs {city_b}",
                            "text": comparison,
                        }
                    except Exception as error:
                        st.error(f"City comparison failed: {error}")

        saved_cmp = st.session_state.get("comparison_state")
        if saved_cmp and saved_cmp.get("week_key") == comparison_key:
            st.markdown(f"**{saved_cmp['pair']} ({date_range_str})**")
            st.write(saved_cmp["text"])


if __name__ == "__main__":
    render_app()
