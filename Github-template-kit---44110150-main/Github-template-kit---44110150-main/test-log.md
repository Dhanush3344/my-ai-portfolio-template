# Test Log — AI-16 (City Air Quality Report Generator)

All tests below were executed against `app.py` in Python (`pandas` validation/summary checks + live Groq API integration using model `openai/gpt-oss-120b`).

## Test Results (18 Test Inputs Executed)

| # | Test input / action | Expected result | Actual observed output | Result |
|---|---|---|---|---|
| 1 | Load `data/air_quality.csv` via `read_csv_upload` + `validate_and_clean` | CSV loads; 180 rows, 3 cities, all rows mapped to AQI categories | 180 rows, 3 cities (`Bengaluru`, `Chennai`, `Delhi`), 0 `Invalid` categories | **PASS** |
| 2 | Empty CSV (`""`) | Clear empty-file error | `ValueError: The uploaded CSV is empty.` | **PASS** |
| 3 | CSV missing `aqi` column | Missing-column error | `ValueError: Missing required column(s): aqi` | **PASS** |
| 4 | CSV with invalid date (`10/01/2026`) | Invalid-date error | `ValueError: Some dates are invalid. Use YYYY-MM-DD format.` | **PASS** |
| 5 | CSV with non-numeric `pm25` (`"abc"`) | Numeric validation error | `ValueError: Column 'pm25' contains missing or non-numeric values.` | **PASS** |
| 6 | CSV with missing/null `city` (`None`) | Missing-city error (not coerced to `"nan"`) | `ValueError: City names cannot be missing or empty.` | **PASS** |
| 7 | Full 7-day week summary (`Delhi`, `2026-10-05` to `2026-10-11`) | Weekly averages, best/worst days, and category computed by pandas | 7/7 days, Avg AQI `244.39` (`Poor`), worst `2026-10-11` (`282.6`), best `2026-10-07` (`200.5`) | **PASS** |
| 8 | **Edge case — week with missing days** (`Chennai`, `2026-09-28` to `2026-10-04`) | Partial week summarized accurately with missing-day count | 4/7 days (`3` missing), Avg AQI `134.55` (`Moderate`), worst `2026-10-02` (`141.6`), best `2026-10-04` (`120.5`) | **PASS** |
| 9 | Boundary & fractional AQI values (`0, 50, 50.5, 51, 100, 100.5, 101, 200, 200.5, 201, 300, 300.5, 301, 400, 400.5, 401, 500, 500.1, 620`) | Continuous mapping across all 6 official bands + `Above 500` via both `aqi_category()` and `pd.cut` | All 19 boundary and fractional values matched expected categories | **PASS** |
| 10 | **Edge case — AQI above 500** (`TestMetro`, 5 days, AQI `505–590`) | Weekly category `Above 500`, chart adds `Above 500` band above 500 | Avg AQI `542.0` (`Above 500`), Plotly chart rendered 7 category bands | **PASS** |
| 11 | Deliberately mismatched AI category (`Poor` expected, AI returns `Moderate`) | Output rejected by `validate_ai_report` | Rejected: `AI category mismatch. Pandas calculated 'Poor', but AI returned 'Moderate'. Output rejected.` | **PASS** |
| 12 | AI prose containing a conflicting category label (`Good` inside `Poor` report) | Output rejected by `validate_ai_report` | Rejected: `AI report contains a conflicting AQI category: Good` | **PASS** |
| 13 | Downloadable TXT formatting (`build_download_text`) | Contains report, pandas-verified category, stats, precautions, source, disclaimer | Verified all fields + non-medical disclaimer present | **PASS** |
| 14 | Live Groq report — `Delhi` 7-day week (`Poor`, Prompt v2) | Valid JSON, exact category `Poor`, ~150-word report, 3 general precautions | Category `Poor`, 121 words, 3 non-medical precautions, source & range included | **PASS** |
| 15 | Live Groq report — **missing-days week** (`Chennai` 4/7 days, `Moderate`, Prompt v2) | Valid JSON, exact category `Moderate`, explicitly notes missing days | Category `Moderate`, 124 words, explicitly noted 4 of 7 days & missing days, 3 precautions | **PASS** |
| 16 | Live Groq report — **AQI > 500** (`TestMetro` 5/7 days, `Above 500`, Prompt v2) | Valid JSON, exact category `Above 500` (not relabeled), notes missing days | Category `Above 500`, 120 words, no relabeling, 3 general precautions | **PASS** |
| 17 | Live Groq two-city comparison (`Delhi` vs `Bengaluru`, `2026-10-05` to `2026-10-11`) | Single paragraph retaining both pandas categories (`Poor`, `Satisfactory`) | 85 words, 1 paragraph, both `Poor` (`244.39`) and `Satisfactory` (`71.96`) retained | **PASS** |
| 18 | Invalid Groq API key (`gsk_invalid_test_key_123`) | Clear authentication error shown in UI without crashing | `RuntimeError: Invalid Groq API key. Check GROQ_API_KEY in .env or Streamlit Secrets.` | **PASS** |

---

## Prompt Improvement & Re-Test (Honest Evaluation)

### Baseline Prompt (v1)
- **Prompt wording**: Asked for `"about 150 words, plain-language weekly report"` and listed the official ranges, but did not restrict the narrative prose from reusing other category words and did not give an explicit target band (`140 to 160 words`).
- **Baseline test observations** (`openai/gpt-oss-120b`, `max_tokens=1200`):
  - `Delhi` (7 days, `Poor`): `cat_match=True`, **112 words** (notably shorter than 150 words), 3 precautions.
  - `Chennai` (4 missing days, `Moderate`): `cat_match=True`, **93 words** (well below 150 words), 3 precautions.
  - `TestMetro` (AQI > 500, `Above 500`): **FAIL** (`Unterminated string` JSON parse error — reasoning tokens consumed the 1200-token limit mid-JSON).

### ONE Prompt Change Made (v2 — `prompts/weekly_report_prompt.txt`)
- **What changed in the prompt**: Replaced `"about 150 words, plain-language weekly report"` and loose rules with an explicit `140 to 160 words (target ~150 words)` length instruction, a structured checklist of required facts, and an explicit rule forbidding other AQI category words (`Good`, `Satisfactory`, `Moderate`, `Poor`, `Very Poor`, `Severe`) in prose in favor of neutral alternatives (`clean`, `healthy`, `elevated`, `unhealthy`).
- *(Alongside the prompt edit, `call_groq` in `app.py` was updated to `max_tokens=4096` with `reasoning_effort="low"` for `openai/gpt-oss-*` models so reasoning tokens no longer truncate JSON output.)*

### Re-Test Results (v2)
- `Delhi` (7 days, `Poor`): **PASS** — `121 words` (up from 112), `0` conflicting categories, 3 general precautions.
- `Chennai` (4 days, `Moderate`): **PASS** — `124 words` (up from 93), `0` conflicting categories, explicitly noted 4/7 recorded days.
- `TestMetro` (AQI > 500, `Above 500`): **PASS** — `120 words` (up from JSON truncation failure), exact category `Above 500`, 3 general precautions.

### Honest Assessment: Did it help?
- **Yes, partially.** The prompt change noticeably increased report length and completeness (Chennai rose from 93 to 124 words; Delhi rose from 112 to 121 words) and kept conflicting category prose words at zero across all live runs. Combined with raising `max_tokens` and setting `reasoning_effort="low"`, the >500 edge-case JSON truncation disappeared completely.
- **Remaining limitation:** Even with an explicit `140 to 160 words` prompt instruction, the model at `temperature=0.2` still converged around **120–124 words** rather than strictly hitting 140–160 words. Rather than rejecting slightly shorter valid reports or artificially padding text, `app.py` displays the exact word count alongside the report and enforces strict validation on category accuracy, 3 precautions, and non-conflicting prose.
