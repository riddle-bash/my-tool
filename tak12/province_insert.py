import pandas as pd

# ============================================================
# Configuration
# ============================================================
EXCEL_FILE = "provinces.xlsx"
SHEET_NAME = "Results"  # Change if your sheet has a different name
OUTPUT_FILE = "province_insert.sql"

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
# Validate Name and Id columns exist
# ============================================================
required_columns = ["Id", "Name"]
missing_columns = [col for col in required_columns if col not in df.columns]
if missing_columns:
    print(f"✗ Error: Required columns not found: {missing_columns}")
    print(f"Available columns: {list(df.columns)}")
    exit(1)

# Extract province data and remove empty values
provinces = df[["Id", "Name"]].dropna()
provinces["Id"] = provinces["Id"].astype(str).str.strip()
provinces["Name"] = provinces["Name"].astype(str).str.strip()
provinces = provinces[provinces["Name"] != ""]  # Remove empty names

if provinces.empty:
    print("✗ Error: No valid provinces found in the Excel file")
    exit(1)

print(f"Found {len(provinces)} provinces to insert")

# ============================================================
# Generate SQL INSERT statements
# ============================================================
sql_lines = []
sql_lines.append("-- ============================================================")
sql_lines.append("-- Province Insert Script")
sql_lines.append("-- Purpose: Delete old provinces and insert new ones with ID")
sql_lines.append("-- Generated automatically from provinces.xlsx")
sql_lines.append("-- ============================================================")
sql_lines.append("")
sql_lines.append("BEGIN TRANSACTION;")
sql_lines.append("")
sql_lines.append("-- Drop foreign key constraint if it exists")
sql_lines.append("IF OBJECT_ID('FK_Orders_Provinces_ProvinceId', 'F') IS NOT NULL")
sql_lines.append("BEGIN")
sql_lines.append("    ALTER TABLE [Orders] DROP CONSTRAINT [FK_Orders_Provinces_ProvinceId];")
sql_lines.append("    PRINT 'Dropped FK constraint: FK_Orders_Provinces_ProvinceId';")
sql_lines.append("END")
sql_lines.append("")
sql_lines.append("-- Delete existing provinces")
sql_lines.append("DELETE FROM [Provinces];")
sql_lines.append("PRINT 'Deleted all existing provinces';")
sql_lines.append("")
sql_lines.append("-- Enable identity insert to set custom IDs")
sql_lines.append("SET IDENTITY_INSERT [Provinces] ON;")
sql_lines.append("")

for _, row in provinces.iterrows():
    province_id = row["Id"]
    province_name = row["Name"]
    # Escape single quotes in province names
    escaped_name = province_name.replace("'", "''")
    sql_lines.append(f"INSERT INTO [Provinces] ([Id], [Name]) VALUES ({province_id}, N'{escaped_name}');")

sql_lines.append("")
sql_lines.append("-- Disable identity insert after inserting")
sql_lines.append("SET IDENTITY_INSERT [Provinces] OFF;")
sql_lines.append("")
sql_lines.append("-- Recreate foreign key constraint")
sql_lines.append("ALTER TABLE [Orders]")
sql_lines.append("ADD CONSTRAINT [FK_Orders_Provinces_ProvinceId] FOREIGN KEY ([ProvinceId]) REFERENCES [Provinces]([Id]);")
sql_lines.append("PRINT 'Recreated FK constraint: FK_Orders_Provinces_ProvinceId';")
sql_lines.append("")
sql_lines.append("COMMIT TRANSACTION;")
sql_lines.append("")
sql_lines.append(f"-- Total provinces inserted: {len(provinces)}")

# ============================================================
# Write SQL to file
# ============================================================
try:
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(sql_lines))
    print(f"\n✓ Successfully generated {OUTPUT_FILE}")
    print(f"✓ Total INSERT statements: {len(provinces)}")
except Exception as e:
    print(f"✗ Error writing SQL file: {e}")
    exit(1)

print(f"\n✓ SQL script generated successfully!")
