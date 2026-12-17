import pandas as pd

df = pd.read_csv("air_quality.csv")

required = {"city", "date"}
missing = required - set(df.columns)
if missing:
    raise ValueError(f"Missing required columns: {sorted(missing)}")

print("Rows and columns:", df.shape)
print("\nMissing values:")
print(df.isna().sum())

numeric = df.select_dtypes(include="number").columns
if len(numeric):
    print("\nSummary statistics:")
    print(df[numeric].describe())

print("\nRecords by city:")
print(df["city"].value_counts())
