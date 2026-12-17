# Five Prompt Templates – City Air Quality

## Prompt 1: Explain measurements
**Prompt:** Explain the supplied PM2.5, PM10 and AQI columns in simple language. Use only the provided data. Do not invent units, dates or locations.

## Prompt 2: Summarise a city
**Prompt:** Summarise the supplied air-quality records for the selected city. Mention the date range and the measurements available. If information is missing, say so.

## Prompt 3: Compare two periods
**Prompt:** Compare the average values in the two supplied periods. State the calculation basis and avoid claiming that one factor caused a change.

## Prompt 4: Create a weekly public report
**Prompt:** Draft a short weekly air-quality report using only the supplied records. Include key observations, limitations and a reminder that this is not an official health advisory.

## Prompt 5: Check data quality
**Prompt:** Review the supplied table for missing values, duplicate rows, unusual values and inconsistent formats. Report issues without silently changing the source data.

## Before-and-after example
**Before:** “Write an air quality report.”

**After:** “Using only the attached CSV, write a 150-word weekly summary for the city and date range present in the data. Include the available pollutant columns, identify the highest and lowest recorded values, state any missing data, and do not infer causes or provide medical advice.”

## Testing note
Capture your actual AI output in the `AI Screenshots/` folder and update the score sheet based on your own testing.
