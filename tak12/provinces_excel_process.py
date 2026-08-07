import pandas as pd

INPUT_FILE = "districts.xlsx"
OUTPUT_FILE = "locations.txt"

# Read Excel
df = pd.read_excel(INPUT_FILE, dtype=str).fillna("")

# Remove extra spaces
df.columns = df.columns.str.strip()

# ==========================
# Build province list
# ==========================
province_map = {}

for _, row in df.iterrows():
    province_code = int(row["Mã TP"].strip())
    province_name = row["Tỉnh / Thành Phố"].strip()

    if province_code not in province_map:
        province_map[province_code] = province_name

provinces = [
    {
        "code": code,
        "name": name
    }
    for code, name in sorted(province_map.items())
]

# ==========================
# Build district list
# ==========================
districts = []

for _, row in df.iterrows():
    districts.append({
        "code": int(row["Mã"].strip()),
        "name": row["Tên"].strip(),
        "provinceId": int(row["Mã TP"].strip())
    })

# ==========================
# Write output
# ==========================
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write("const provinces = [\n")
    for p in provinces:
        f.write(
            f'    {{ code: {p["code"]}, name: "{p["name"]}" }},\n'
        )
    f.write("];\n\n")

    f.write("const districts = [\n")
    for d in districts:
        f.write(
            f'    {{ code: {d["code"]}, name: "{d["name"]}", provinceId: {d["provinceId"]} }},\n'
        )
    f.write("];\n")

print(f"Done! Generated {len(provinces)} provinces and {len(districts)} districts.")