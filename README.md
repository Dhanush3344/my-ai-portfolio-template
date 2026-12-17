# My AI Portfolio – Dhanush RK

This repository contains my practical work, AI-assisted coding activities and mini-project from the T.I.M.E. Generative AI Module.

## Student Information

- **Name:** Dhanush RK
- **Course:** [your course]
- **Programme:** T.I.M.E. Generative AI Module
- **Project ID:** AI-16
- **Project Name:** City Air Quality Report Generator

## About Me

I am Dhanush RK, a student interested in Python, Artificial Intelligence and Generative AI. In this module I used AI tools for prompt writing, coding, productivity and application development.

## Skills Practised

Python, Pandas, Streamlit, Groq API, Prompt Engineering, AI-assisted coding, Git and GitHub.

## My Work

| Day | Folder | What is inside |
|---|---|---|
| Day 1 | `day1/` | Hallucination log and AI tool comparison |
| Day 2 | `1-prompt-templates/` | Prompt template, score sheet and AI tool screenshots |
| Day 3–4 | `2-ai-coding/` | Invoice email extractor and its log |
| Day 4 | `3-productivity/` | Professional email and slide deck |
| Day 5 | `4.mini-project/` | City Air Quality Report Generator |
| Day 5 | `5-reflection.md` | Learning reflection |

## Mini Project: City Air Quality Report Generator

A Streamlit application that turns daily air-quality CSV readings into a weekly public report. Pandas calculates the statistics and AQI categories. The Groq API writes the summary and general safety precautions.

**Live app:** https://app-template-kit---44110150-9jmqdos8wnnps8ueo25xkn.streamlit.app/

### Objectives

- Make daily air-quality readings easy to understand.
- Calculate reliable weekly statistics with Pandas.
- Generate a plain-language public report with AI.
- Check AI output against the calculated AQI category.

### Technologies Used

Python, Streamlit, Pandas, Groq API, CSV.

### Features

- CSV upload with data validation
- City selection, weekly statistics and charts
- AI weekly report with three general precautions
- Optional two-city comparison
- Rejects AI output whose AQI category conflicts with the calculated one
- Report download as a text file

### Project Files

| File | Description |
|---|---|
| `app.py` | Main Streamlit application |
| `data/air_quality.csv` | Sample dataset |
| `prompts/` | Weekly report and city comparison prompts |
| `requirements.txt` | Python libraries |
| `test-log.md` | Test results |
| `README.md` | Project documentation |

### Dataset

The bundled `data/air_quality.csv` has 180 synthetic rows for Bengaluru, Chennai and Delhi. It is for demonstration, not real-world reporting.

### How to Run

```bash
git clone https://github.com/Dhanush3344/my-ai-portfolio-template.git
cd my-ai-portfolio-template/4.mini-project
pip install -r requirements.txt
streamlit run app.py
```

Provide your Groq API key as set up in the app. Never upload the key to GitHub.

### Testing

18 of 18 recorded test cases passed. See `4.mini-project/test-log.md`. The AI report is still slightly shorter than the 140-word minimum in the prompt.

### Improvements Made

- Refined the report prompt to ask for a clear length and all weekly figures.
- Raised the token limit to stop reports being cut off.

### Future Enhancements

- Use a real public air-quality dataset.
- Add more cities and longer trend comparisons.
- Export reports as PDF.

## Learning Outcomes

- Connecting a Python application to an AI API.
- Building interactive apps with Streamlit.
- Processing CSV data with Pandas.
- Testing and verifying AI output.

## Responsible AI

AI output can be wrong, so check it against the source data. The precautions are general information, not medical advice.

## Acknowledgement

I thank T.I.M.E. for the opportunity to learn Generative AI through practical activities and a mini-project.
