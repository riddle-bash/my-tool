
import pandas as pd

INPUT_FILE = "found_exams.xlsx"
OUTPUT_FILE = "swap_exam_button_names.sql"

df = pd.read_excel(INPUT_FILE)

sql_lines = [
    "BEGIN TRANSACTION;",
    "",
]

for exam_id in df["ExamId"].dropna().unique():
    exam_id = int(exam_id)

    sql_lines.append(
        f"""
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = {exam_id};
""".strip()
    )

sql_lines.extend([
    "",
    "-- Verify before committing",
    "SELECT Id, ExamName, IsLearnButtonDisplayName, QuizButtonDisplayName",
    "FROM dbo.Exams",
    f"WHERE Id IN ({', '.join(str(int(x)) for x in df['ExamId'].dropna().unique())});",
    "",
    "-- COMMIT TRANSACTION;",
    "-- ROLLBACK TRANSACTION;",
])

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(sql_lines))

print(f"Generated: {OUTPUT_FILE}")
