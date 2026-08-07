import pandas as pd
import os

# === CONFIGURATION ===
EXCEL_NEW_PROVINCES = r"districts.xls"              # Excel file 1: all districts with codes
EXCEL_EXISTING_PROVINCES = r"existing_provinces.xlsx"  # Excel file 2: existing database provinces
OUTPUT_SQL_FILE = r"migrate_provinces_codes.sql"     # Output migration script

# Database configuration
DATABASE = "QuizSystem"
PROVINCES_TABLE = "Provinces"
DISTRICTS_TABLE = "Districts"
USERS_TABLE = "AbpUsers"

# === DRY RUN MODE ===
DRY_RUN = True  # Set to False to apply changes for real

# ============================================================
# Step 1: Read Excel files
# ============================================================
print("Reading Excel files...")

# Read new provinces/districts data
df_new = pd.read_excel(EXCEL_NEW_PROVINCES, dtype=str).fillna("")
df_new.columns = df_new.columns.str.strip()

print(f"✓ Loaded {EXCEL_NEW_PROVINCES}")
print(f"  Columns: {list(df_new.columns)}")

# Read existing provinces from database export
df_existing = pd.read_excel(EXCEL_EXISTING_PROVINCES, dtype=str).fillna("")
df_existing.columns = df_existing.columns.str.strip()

print(f"✓ Loaded {EXCEL_EXISTING_PROVINCES}")
print(f"  Columns: {list(df_existing.columns)}")
print(f"  Existing provinces count: {df_existing['Id'].nunique()}")

# ============================================================
# Step 2: Parse existing provinces (needed for district matching)
# ============================================================
print("\nParsing existing provinces...")

# Parse existing provinces
existing_map = {}
for _, row in df_existing.iterrows():
    prov_id = int(row["Id"].strip())
    prov_name = row["Name"].strip()
    existing_map[prov_id] = prov_name

print(f"✓ Loaded {len(existing_map)} existing provinces")

# ============================================================
# Step 3: Parse new provinces and districts
# ============================================================
print("\nParsing new provinces and districts...")

# Build new province list with codes
province_map_new = {}
for _, row in df_new.iterrows():
    province_code = int(row["Mã TP"].strip())
    province_name = row["Tỉnh / Thành Phố"].strip()
    
    if province_code not in province_map_new:
        province_map_new[province_code] = province_name

provinces_new = [
    {"code": code, "name": name}
    for code, name in sorted(province_map_new.items())
]

print(f"✓ Found {len(provinces_new)} provinces in new data")

# Build district list with codes and ProvinceId from matching existing provinces
districts_new = []
for _, row in df_new.iterrows():
    province_code = int(row["Mã TP"].strip())
    province_name = province_map_new[province_code]  # Get the full province name from new data
    
    # Find matching existing province ID by comparing province names
    existing_prov_id = None
    for existing_id, existing_name in existing_map.items():
        # Try exact match and variants
        name_variants_existing = [
            existing_name,
            existing_name.replace("Tỉnh ", "").strip(),
            existing_name.replace("Thành phố ", "").strip(),
        ]
        name_variants_new = [
            province_name,
            province_name.replace("Tỉnh ", "").strip(),
            province_name.replace("Thành phố ", "").strip(),
        ]
        
        for var_existing in name_variants_existing:
            for var_new in name_variants_new:
                if var_existing == var_new:
                    existing_prov_id = existing_id
                    break
            if existing_prov_id is not None:
                break
        
        if existing_prov_id is not None:
            break
    
    districts_new.append({
        "code": int(row["Mã"].strip()),
        "name": row["Tên"].strip(),
        "provinceCode": province_code,
        "existingProvinceId": existing_prov_id
    })

print(f"✓ Found {len(districts_new)} districts in new data")

# ============================================================
# Step 4: Build mapping from existing provinces to new codes
# ============================================================
print("\nMatching provinces...")

# Match existing provinces with new provinces by name
# Trim common prefixes: "Tỉnh ", "Thành phố "
match_map = {}  # existing_id -> new_code
unmatched = []

for existing_id, existing_name in existing_map.items():
    found = False
    
    # Try exact match first
    for new_prov in provinces_new:
        if new_prov["name"] == existing_name:
            match_map[existing_id] = new_prov["code"]
            found = True
            break
    
    # Try with trimming common prefixes
    if not found:
        name_variants = [
            existing_name,
            existing_name.replace("Tỉnh ", "").strip(),
            existing_name.replace("Thành phố ", "").strip(),
            existing_name.replace("TP ", "").strip(),
            existing_name.replace("Tp.", "").strip(),
        ]
        
        for variant in name_variants:
            for new_prov in provinces_new:
                new_variants = [
                    new_prov["name"],
                    new_prov["name"].replace("Tỉnh ", "").strip(),
                    new_prov["name"].replace("Thành phố ", "").strip(),
                ]
                
                if variant in new_variants or variant == new_prov["name"]:
                    match_map[existing_id] = new_prov["code"]
                    found = True
                    break
            
            if found:
                break
    
    if not found:
        unmatched.append((existing_id, existing_name))

print(f"✓ Matched {len(match_map)} provinces")

if unmatched:
    print(f"⚠ Unmatched provinces ({len(unmatched)}):")
    for prov_id, prov_name in unmatched:
        print(f"    ID={prov_id}: {prov_name}")

# ============================================================
# Helper: Batch INSERT statements to avoid 1000+ row limit
# ============================================================
def append_insert_batches(sql_lines, table_name, columns_str, rows_list, batch_size=1000, indent="    "):
    """
    Chunk INSERT statements into batches to avoid SQL Server's 1000-row limit.
    
    Args:
        sql_lines: List to append SQL lines to
        table_name: Full table name (e.g., "[dbo].[TableName]")
        columns_str: Comma-separated column names (e.g., "Col1, Col2, Col3")
        rows_list: List of value rows as strings (e.g., ["(val1, val2, val3)", ...])
        batch_size: Number of rows per INSERT batch (default 1000)
        indent: Indentation string for SQL (default 4 spaces)
    """
    total_rows = len(rows_list)
    
    for i in range(0, total_rows, batch_size):
        batch = rows_list[i:i + batch_size]
        batch_num = (i // batch_size) + 1
        total_batches = (total_rows + batch_size - 1) // batch_size
        
        if total_batches > 1:
            sql_lines.append(f"{indent}-- Batch {batch_num}/{total_batches}")
        
        sql_lines.append(f"{indent}INSERT INTO {table_name} ({columns_str}) VALUES")
        sql_lines.append(",\n".join(batch) + ";")
        sql_lines.append("")

# ============================================================
# Step 5: Generate SQL migration script
# ============================================================
print(f"\nGenerating SQL migration script...")

sql_lines = [
    "-- Migration script: Migrate Provinces and Districts with new codes",
    "-- Purpose: Add Code column to Provinces and Districts tables,",
    f"--          update provinces to new codes,",
    f"--          insert new districts from EXCEL_NEW_PROVINCES.",
    "--",
    "-- Alter tables to add Code column if not exists",
    f"IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID('[{PROVINCES_TABLE}]') AND name = 'Code')",
    f"BEGIN",
    f"    ALTER TABLE [{PROVINCES_TABLE}] ADD Code INT NULL;",
    f"    PRINT 'Added Code column to {PROVINCES_TABLE} table.';",
    f"END",
    f"ELSE",
    f"BEGIN",
    f"    PRINT 'Code column already exists in {PROVINCES_TABLE} table.';",
    f"END",
    f"IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID('[{DISTRICTS_TABLE}]') AND name = 'Code')",
    f"BEGIN",
    f"    ALTER TABLE [{DISTRICTS_TABLE}] ADD Code INT NULL;",
    f"    PRINT 'Added Code column to {DISTRICTS_TABLE} table.';",
    f"END",
    f"ELSE",
    f"BEGIN",
    f"    PRINT 'Code column already exists in {DISTRICTS_TABLE} table.';",
    f"END",
    "",
    "SET NOCOUNT ON;",
    "",
    "-- ================================================================",
    f"-- DRY RUN MODE: Set @DryRun = 1 to preview changes without committing.",
    f"--               Set @DryRun = 0 to apply changes for real.",
    "-- ================================================================",
    f"DECLARE @DryRun BIT = {'1' if DRY_RUN else '0'};",
    "",
    "-- Clean up temp tables from any previous failed run",
    "IF OBJECT_ID('tempdb..#ProvinceMapping') IS NOT NULL DROP TABLE #ProvinceMapping;",
    "IF OBJECT_ID('tempdb..#NewDistrictsData') IS NOT NULL DROP TABLE #NewDistrictsData;",
    "",
    "BEGIN TRANSACTION;",
    "",
    "BEGIN TRY",
    "",
    "    -- ============================================================",
    "    -- Step 0: Capture BEFORE state for verification",
    "    -- ============================================================",
    "    DECLARE @BeforeProvinceCount INT = (SELECT COUNT(*) FROM [" + PROVINCES_TABLE + "]);",
    "    DECLARE @BeforeDistrictCount INT = (SELECT COUNT(*) FROM [" + DISTRICTS_TABLE + "]);",
    "    DECLARE @BeforeUsersCount INT = (SELECT COUNT(*) FROM [" + USERS_TABLE + "]);",
    "",
    "    -- ============================================================",
    "    -- Step 1: Check if Code columns exist, if not create them",
    "    -- ============================================================",
    "    IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID('[" + PROVINCES_TABLE + "]') AND name = 'Code')",
    "        ALTER TABLE [" + PROVINCES_TABLE + "] ADD Code INT NULL;",
    "",
    "    IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID('[" + DISTRICTS_TABLE + "]') AND name = 'Code')",
    "        ALTER TABLE [" + DISTRICTS_TABLE + "] ADD Code INT NULL;",
    "",
    "    -- ============================================================",
    "    -- Step 2: Create province mapping table",
    "    -- ============================================================",
    "    CREATE TABLE #ProvinceMapping (",
    "        ExistingId INT PRIMARY KEY,",
    "        NewCode INT NOT NULL,",
    "        ExistingName NVARCHAR(255),",
    "        NewName NVARCHAR(255)",
    "    );",
    "",
]

# Build province mapping rows
province_mapping_rows = []
for existing_id in sorted(match_map.keys()):
    new_code = match_map[existing_id]
    existing_name = existing_map[existing_id]
    
    # Find new province name
    new_name = next((p["name"] for p in provinces_new if p["code"] == new_code), "UNKNOWN")
    
    province_mapping_rows.append(
        f"        ({existing_id}, {new_code}, N'{existing_name.replace(chr(39), chr(39)+chr(39))}', N'{new_name.replace(chr(39), chr(39)+chr(39))}')"
    )

# Add province mappings using batch helper
append_insert_batches(
    sql_lines, 
    "#ProvinceMapping",
    "ExistingId, NewCode, ExistingName, NewName",
    province_mapping_rows,
    batch_size=1000
)

# Update provinces with codes
sql_lines.extend([
    "    -- ============================================================",
    "    -- Step 3: Update Provinces with new codes",
    "    -- ============================================================",
    "    UPDATE p",
    "    SET p.Code = pm.NewCode",
    "    FROM [" + PROVINCES_TABLE + "] p",
    "    INNER JOIN #ProvinceMapping pm ON p.Id = pm.ExistingId;",
    "",
])

# Create district mapping table
sql_lines.extend([
    "    -- ============================================================",
    "    -- Step 4: Create new districts mapping table (from EXCEL_NEW_PROVINCES)",
    "    -- ============================================================",
    "    CREATE TABLE #NewDistrictsData (",
    "        DistrictCode INT PRIMARY KEY,",
    "        DistrictName NVARCHAR(255) NOT NULL,",
    "        ProvinceId INT NULL",
    "    );",
    "",
])

# Build new districts data rows
new_districts_rows = []
for district in districts_new:
    prov_id = district['existingProvinceId'] if district['existingProvinceId'] is not None else 'NULL'
    new_districts_rows.append(
        f"        ({district['code']}, N'{district['name'].replace(chr(39), chr(39)+chr(39))}', {prov_id})"
    )

# Add new districts data using batch helper
if new_districts_rows:
    append_insert_batches(
        sql_lines,
        "#NewDistrictsData",
        "DistrictCode, DistrictName, ProvinceId",
        new_districts_rows,
        batch_size=1000
    )

# Update districts with new names and codes
sql_lines.extend([
    "    -- ============================================================",
    "    -- Step 5: Insert all new districts from EXCEL_NEW_PROVINCES",
    "    -- ============================================================",
    "",
    "    INSERT INTO [" + DISTRICTS_TABLE + "] (Name, Code, ProvinceId) ",
    "    SELECT DistrictName, DistrictCode, ProvinceId ",
    "    FROM #NewDistrictsData;",
    "",
])

# Verification
sql_lines.extend([
    "    -- ============================================================",
    "    -- Step 6: Verification",
    "    -- ============================================================",
    "    DECLARE @AfterProvinceCount INT = (SELECT COUNT(*) FROM [" + PROVINCES_TABLE + "]);",
    "    DECLARE @AfterDistrictCount INT = (SELECT COUNT(*) FROM [" + DISTRICTS_TABLE + "]);",
    "    DECLARE @ProvinceCodesSet INT = (SELECT COUNT(*) FROM [" + PROVINCES_TABLE + "] WHERE Code IS NOT NULL);",
    "    DECLARE @DistrictCodesSet INT = (SELECT COUNT(*) FROM [" + DISTRICTS_TABLE + "] WHERE Code IS NOT NULL);",
    "",
    "    PRINT '=== MIGRATION SUMMARY ===';",
    "    PRINT 'Provinces (before/after): ' + CAST(@BeforeProvinceCount AS NVARCHAR(10)) + ' / ' + CAST(@AfterProvinceCount AS NVARCHAR(10));",
    "    PRINT 'Districts (before/after): ' + CAST(@BeforeDistrictCount AS NVARCHAR(10)) + ' / ' + CAST(@AfterDistrictCount AS NVARCHAR(10));",
    "    PRINT 'Province Codes Set: ' + CAST(@ProvinceCodesSet AS NVARCHAR(10));",
    "    PRINT 'District Codes Set: ' + CAST(@DistrictCodesSet AS NVARCHAR(10));",
    "",
    "    -- Show sample of updated data",
    "    PRINT '=== SAMPLE PROVINCE CODES ===';",
    "    SELECT TOP 20 Id, Name, Code FROM [" + PROVINCES_TABLE + "] WHERE Code IS NOT NULL ORDER BY Code;",
    "",
    "    PRINT '=== NEWLY INSERTED DISTRICTS (sample) ===';",
    "    SELECT TOP 30 Id, Name, Code, ProvinceId FROM [" + DISTRICTS_TABLE + "] ORDER BY ProvinceId, Code;",
    "",
    "    -- ============================================================",
    "    -- Step 7: Clean up temp tables",
    "    -- ============================================================",
    "    DROP TABLE #ProvinceMapping;",
    "    DROP TABLE #NewDistrictsData;",
    "",
    "    -- ============================================================",
    "    -- Step 8: Commit or Rollback",
    "    -- ============================================================",
    "    IF @DryRun = 1",
    "    BEGIN",
    "        PRINT '';",
    "        PRINT '*** DRY RUN MODE *** Transaction will be ROLLED BACK.';",
    "        ROLLBACK TRANSACTION;",
    "    END",
    "    ELSE",
    "    BEGIN",
    "        PRINT '';",
    "        PRINT '*** APPLYING CHANGES ***';",
    "        COMMIT TRANSACTION;",
    "    END",
    "",
    "END TRY",
    "BEGIN CATCH",
    "    ROLLBACK TRANSACTION;",
    "",
    "    PRINT 'ERROR: ' + ERROR_MESSAGE();",
    "    PRINT 'Transaction rolled back. No changes were made.';",
    "",
    "    IF OBJECT_ID('tempdb..#ProvinceMapping') IS NOT NULL DROP TABLE #ProvinceMapping;",
    "    IF OBJECT_ID('tempdb..#NewDistrictsData') IS NOT NULL DROP TABLE #NewDistrictsData;",
    "",
    "    THROW;",
    "END CATCH",
])

# Write SQL to file
os.makedirs(os.path.dirname(OUTPUT_SQL_FILE) if os.path.dirname(OUTPUT_SQL_FILE) else ".", exist_ok=True)
with open(OUTPUT_SQL_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(sql_lines))

print(f"✓ SQL migration script generated: {OUTPUT_SQL_FILE}")

# ============================================================
# Print summary
# ============================================================
print("\n" + "="*60)
print("MIGRATION SUMMARY")
print("="*60)
print(f"Source Excel (All Districts): {EXCEL_NEW_PROVINCES}")
print(f"  - {len(provinces_new)} provinces")
print(f"  - {len(districts_new)} districts")
print(f"\nSource Excel (Existing Provinces): {EXCEL_EXISTING_PROVINCES}")
print(f"  - {len(existing_map)} existing provinces")
print(f"\nMapping Results:")
print(f"  - {len(match_map)} provinces successfully matched")
print(f"  - {len(unmatched)} provinces unmatched")
print(f"\nOutput:")
print(f"  - SQL Script: {OUTPUT_SQL_FILE}")
print("\nMigration Steps:")
print("  1. Add Code columns to Provinces and Districts tables")
print("  2. Update Provinces with codes from name matching")
print("  3. Insert all new districts from EXCEL_NEW_PROVINCES with codes and matched ProvinceIds")
print("  4. AbpUsers.DistrictId will be manually update later by users")
print("\nNext steps:")
print("1. Review the SQL migration script")
print("2. Test in a DEV environment with DRY_RUN = 1")
print("3. If results look good, set DRY_RUN = 0 and apply to production")
print(f"\nTo execute in SQL Server:")
print(f'sqlcmd -S <server> -d {DATABASE} -U <username> -P <password> -i "{OUTPUT_SQL_FILE}"')
