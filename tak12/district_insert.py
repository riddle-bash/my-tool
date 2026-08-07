import pandas as pd

# ============================================================
# Configuration
# ============================================================

EXCEL_FILE = "old_districts.xlsx"
SHEET_NAME = "Results"  # Change if your sheet has a different name
OUTPUT_FILE = "district_insert.sql"

# ============================================================
# Read Excel file
# ============================================================

print(f"Reading {EXCEL_FILE}...")

try:
    df = pd.read_excel(EXCEL_FILE, sheet_name=SHEET_NAME, dtype=str)
    df.columns = df.columns.str.strip()
    print(f"✓ Successfully read {len(df)} rows from {EXCEL_FILE}")
except FileNotFoundError:
    print(f"✗ Error: File '{EXCEL_FILE}' not found")
    exit(1)
except Exception as e:
    print(f"✗ Error reading Excel file: {e}")
    exit(1)

# ============================================================
# Validate required columns
# ============================================================

required_columns = ["Id", "Name", "ProvinceId"]
missing_columns = [col for col in required_columns if col not in df.columns]

if missing_columns:
    print(f"✗ Error: Required columns not found: {missing_columns}")
    print(f"Available columns: {list(df.columns)}")
    exit(1)

# ============================================================
# Extract district data
# ============================================================

districts = df[["Id", "Name", "ProvinceId"]].dropna()

districts["Id"] = districts["Id"].astype(str).str.strip()
districts["Name"] = districts["Name"].astype(str).str.strip()
districts["ProvinceId"] = districts["ProvinceId"].astype(str).str.strip()

districts = districts[
    (districts["Name"] != "")
    & (districts["Id"] != "")
    & (districts["ProvinceId"] != "")
]

if districts.empty:
    print("✗ Error: No valid districts found in the Excel file")
    exit(1)

print(f"Found {len(districts)} districts to insert")

# ============================================================
# Generate SQL
# ============================================================

sql_lines = []

sql_lines.append("-- ============================================================")
sql_lines.append("-- District Insert Script")
sql_lines.append("-- Purpose: Delete old districts and insert new ones with ID")
sql_lines.append("-- Generated automatically from existing_districts.xlsx")
sql_lines.append("-- ============================================================")
sql_lines.append("")
sql_lines.append("BEGIN TRANSACTION;")
sql_lines.append("")
sql_lines.append("-- Drop foreign key constraint if it exists")
sql_lines.append("IF OBJECT_ID('FK_Orders_Districts_DistrictId', 'F') IS NOT NULL")
sql_lines.append("BEGIN")
sql_lines.append("    ALTER TABLE [Orders] DROP CONSTRAINT [FK_Orders_Districts_DistrictId];")
sql_lines.append("    PRINT 'Dropped FK constraint: FK_Orders_Districts_DistrictId';")
sql_lines.append("END")
sql_lines.append("")
sql_lines.append("-- Delete existing districts")
sql_lines.append("DELETE FROM [Districts];")
sql_lines.append("PRINT 'Deleted all existing districts';")
sql_lines.append("")
sql_lines.append("-- Enable identity insert")
sql_lines.append("SET IDENTITY_INSERT [Districts] ON;")
sql_lines.append("")

for _, row in districts.iterrows():
    district_id = row["Id"]
    district_name = row["Name"].replace("'", "''")
    province_id = row["ProvinceId"]

    sql_lines.append(
        f"INSERT INTO [Districts] ([Id], [Name], [ProvinceId]) "
        f"VALUES ({district_id}, N'{district_name}', {province_id});"
    )

sql_lines.append("")
sql_lines.append("-- Disable identity insert")
sql_lines.append("SET IDENTITY_INSERT [Districts] OFF;")
sql_lines.append("")
sql_lines.append("-- Recreate foreign key constraint")
sql_lines.append("ALTER TABLE [Orders]")
sql_lines.append(
    "ADD CONSTRAINT [FK_Orders_Districts_DistrictId] "
    "FOREIGN KEY ([DistrictId]) REFERENCES [Districts]([Id]);"
)
sql_lines.append("PRINT 'Recreated FK constraint: FK_Orders_Districts_DistrictId';")
sql_lines.append("")
sql_lines.append("COMMIT TRANSACTION;")
sql_lines.append("")
sql_lines.append(f"-- Total districts inserted: {len(districts)}")

# ============================================================
# Write SQL file
# ============================================================

try:
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(sql_lines))

    print(f"\n✓ Successfully generated {OUTPUT_FILE}")
    print(f"✓ Total INSERT statements: {len(districts)}")

except Exception as e:
    print(f"✗ Error writing SQL file: {e}")
    exit(1)

print("\n✓ SQL script generated successfully!")