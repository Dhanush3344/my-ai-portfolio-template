# City Air Quality Report Generator (AI-16)

A Streamlit application that turns daily air-quality CSV readings into a clear weekly public report. Pandas computes all statistics and official AQI categories, and the Groq API writes a citizen-friendly weekly summary, three general safety precautions, and an optional two-city comparison.

---

## 1. Problem & Dataset Source
- **Problem:** Daily air-quality measurements (PM2.5, PM10, NO₂, and AQI) are difficult for residents to interpret as raw numbers. This app aggregates a selected city and 7-day window into verified statistics and translates them into a plain-language weekly public update without letting the LLM invent numbers or override official AQI categories.
- **Dataset source:** Bundled sample file `data/air_quality.csv` containing **180 synthetic rows** (3 cities — `Bengaluru`, `Chennai`, `Delhi` — across 60 days from `2026-10-01` to `2026-11-29`). It is intended for testing and demonstration; for real-world reporting, replace it with a public dataset (e.g., CPCB / Kaggle) and update the dataset source field in the sidebar.
- **Required CSV columns:** `date` (`YYYY-MM-DD`), `city`, `pm25`, `pm10`, `no2`, `aqi`.

---

## 2. AI Workflow & Prompts
1. **Validation & Pandas Mapping (`app.py`):** `validate_and_clean()` checks non-empty data, required columns, `YYYY-MM-DD` dates, non-empty city names, and non-negative numeric pollutants, then maps every row's AQI to an official category using `pandas.cut`:
   - `Good` (`0–50`), `Satisfactory` (`51–100`), `Moderate` (`101–200`), `Poor` (`201–300`), `Very Poor` (`301–400`), `Severe` (`401–500`), and `Above 500` (`> 500`).
2. **Weekly Summary (`weekly_summary()`):** Pandas filters the selected city and 7-day window and computes `days_recorded`, `missing_days`, weekly mean `pm25`/`pm10`/`no2`/`aqi`, `worst_day`, `best_day`, and the authoritative weekly AQI category.
3. **Minimal Data to Groq:** Only the computed weekly summary (never the raw CSV) is inserted into the prompt templates stored in `prompts/`:
   - [`prompts/weekly_report_prompt.txt`](prompts/weekly_report_prompt.txt) — generates JSON (`category`, ~150-word `report`, and 3 general `precautions`).
   - [`prompts/city_comparison_prompt.txt`](prompts/city_comparison_prompt.txt) — generates a single-paragraph comparison of two selected cities in the same week.
4. **Critical AI Rule Enforcement (`validate_ai_report()` & `validate_ai_comparison()`):** The app rejects any Groq response whose returned `category` differs from the pandas-computed category, whose report prose mentions a conflicting category label, or whose precaution list does not contain exactly 3 non-empty items.

---

## 3. Model Name Used
- **Default Groq model:** `openai/gpt-oss-120b` (selectable in the sidebar alongside `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, or a custom model ID).
- **Why this model:** Verified active on the connected Groq API account via `client.models.list()`, with `reasoning_effort="low"` and `max_tokens=4096` to avoid reasoning-token truncation.

---

## 4. Test Results (Pass / Fail)
18 test cases (offline validation + live Groq API tests) were executed and recorded in [`test-log.md`](test-log.md):
- **Passed (18 / 18):**
  - Sample CSV load (180 rows, 3 cities, 0 invalid categories)
  - Validation errors for empty CSV, missing `aqi` column, invalid date format, non-numeric `pm25`, and missing `city`
  - Boundary & fractional AQI mapping across all 19 checkpoints (`0` to `620`, including `50.5`, `100.5`, `200.5`)
  - Full 7-day summary (`Delhi`), partial week with missing days (`Chennai`, 4/7 days), and `AQI > 500` edge case (`TestMetro`, `Above 500`, 7-band chart)
  - Critical AI Rule rejection on mismatched category and conflicting prose category
  - Live Groq generation for 7-day week, missing-days week, `AQI > 500` edge case, two-city comparison, and invalid API key handling
  - TXT report download output check

---

## 5. Improvement & Re-Test
- **Baseline (v1) issues observed:** Reports were shorter than requested (`93` and `112` words instead of ~150 words), and the `AQI > 500` case truncated mid-JSON at `max_tokens=1200`.
- **ONE prompt change (v2):** Updated [`prompts/weekly_report_prompt.txt`](prompts/weekly_report_prompt.txt) to specify a `140 to 160 words (target ~150 words)` length band, require explicit coverage of all weekly metrics/source/date range/missing days, and forbid other AQI category words in prose. *(Also raised `max_tokens` to `4096` with `reasoning_effort="low"` for `openai/gpt-oss-*`.)*
- **Re-test outcome (honest assessment):** Length improved to `120–124` words with `0` category conflicts and `0` JSON truncations across all live tests; however, the model still undershoots 140 words slightly at `temperature=0.2`. Full before/after results are logged in [`test-log.md`](test-log.md).

---

## 6. Responsible AI Checks
- **General precautions only:** Prompts explicitly forbid medical treatment, diagnoses, or prescriptions; UI and downloaded TXT files label precautions as informational only.
- **Data provenance & timeframe:** Both the prompt instructions and the downloaded TXT report state the dataset source and exact date range.
- **No personal or confidential data:** CSV schema accepts only city-level environmental readings (`date`, `city`, `pm25`, `pm10`, `no2`, `aqi`).
- **No leaked secrets:** `.env` and `.streamlit/secrets.toml` are excluded via `.gitignore`; only `.env.example` and `.streamlit/secrets.toml.example` are committed.

---

## 7. Live App Link
- **Streamlit Community Cloud:** *(Pending deployment — after pushing to GitHub, deploy at [share.streamlit.io](https://share.streamlit.io/) with main file `app.py`, add `GROQ_API_KEY` in App Settings → Secrets, and paste the live URL here.)*

---

## Local Setup & Run
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```
Copy `.env.example` to `.env` and set `GROQ_API_KEY=...`, then run:
```bash
streamlit run app.py
```
