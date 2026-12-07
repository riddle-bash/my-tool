
import pandas as pd
from pathlib import Path

# =========================
# CONFIGURATION
# =========================

INPUT_FILE = "names.xlsx"
OUTPUT_FILE = "found_exams.xlsx"

SHEET_NAME = 0

# Column names
COL_FOUND_RESULT = "FoundResult"
COL_EXAM_ID = "ExamId"
COL_EXAM_NAME = "ExamName"
COL_IS_LEARN = "IsLearnButtonDisplayName"
COL_QUIZ = "QuizButtonDisplayName"


def normalize(value):
    """Normalize text for case-insensitive matching."""
    if pd.isna(value):
        return ""
    return str(value).strip().casefold()


def main():
    df = pd.read_excel(INPUT_FILE, sheet_name=SHEET_NAME)

    required_columns = [
        COL_FOUND_RESULT,
        COL_EXAM_ID,
        COL_EXAM_NAME,
        COL_IS_LEARN,
        COL_QUIZ,
    ]

    missing = [col for col in required_columns if col not in df.columns]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    # Build ExamName -> Exam records mapping
    # Only include exams having both button display names
    exam_map = {}

    for _, row in df.iterrows():
        name = normalize(row[COL_EXAM_NAME])

        is_learn = normalize(row[COL_IS_LEARN])
        quiz = normalize(row[COL_QUIZ])

        if name and is_learn and quiz:
            exam_map.setdefault(name, []).append(row)

    # Process unique FoundResult values
    unique_results = df[COL_FOUND_RESULT].dropna().unique()

    output = []
    matched_ids = set()

    for found_result in unique_results:
        search_name = normalize(found_result)

        # Exact matching first, then partial matching
        matches = []

        if search_name in exam_map:
            matches = exam_map[search_name]
        else:
            matches = [
                row
                for exam_name, rows in exam_map.items()
                if search_name in exam_name
                for row in rows
            ]

        for row in matches:
            exam_id = row[COL_EXAM_ID]

            # Avoid exporting the same exam multiple times
            if exam_id in matched_ids:
                continue

            matched_ids.add(exam_id)

            output.append({
                "FoundResult": found_result,
                "ExamId": exam_id,
                "ExamName": row[COL_EXAM_NAME],
                "IsLearnButtonDisplayName": row[COL_IS_LEARN],
                "QuizButtonDisplayName": row[COL_QUIZ],
            })

    result_df = pd.DataFrame(output)

    result_df.to_excel(OUTPUT_FILE, index=False)

    print(f"Total unique FoundResult: {len(unique_results)}")
    print(f"Total matched exams: {len(result_df)}")
    print(f"Output: {OUTPUT_FILE}")

    if len(result_df):
        print(result_df.to_string(index=False))


if __name__ == "__main__":
    main()
