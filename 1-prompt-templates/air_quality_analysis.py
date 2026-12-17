import pandas as pd

DATA_FILE = "air_quality.csv"

df = pd.read_csv(DATA_FILE)

print("First five records:")
print(df.head())

print("\nDataset information:")
print(df.info())

numeric_columns = df.select_dtypes(include="number").columns
print("\nAverage numeric measurements:")
print(df[numeric_columns].mean())

if "city" in df.columns:
    print("\nAverage measurements by city:")
    print(df.groupby("city")[numeric_columns].mean())
