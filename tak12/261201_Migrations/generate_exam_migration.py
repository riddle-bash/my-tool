
from openpyxl import load_workbook
from pathlib import Path
from datetime import datetime


def generate_migration(excel_path, output_path):
    workbook = load_workbook(excel_path, data_only=True)
    sheet = workbook.active

    headers = {
        str(cell.value).strip(): index
        for index, cell in enumerate(sheet[1])
        if cell.value is not None
    }

    required = ["ExamId", "Type"]

    for column in required:
        if column not in headers:
            raise ValueError(f"Missing Excel column: {column}")

    id_col = headers["ExamId"]
    type_col = headers["Type"]

    records = []
    seen_ids = set()

    for row_number, row in enumerate(
        sheet.iter_rows(min_row=2, values_only=True), start=2
    ):
        exam_id = row[id_col]
        exam_type = row[type_col]

        if exam_id is None and exam_type is None:
            continue

        if exam_id is None or exam_type is None:
            raise ValueError(f"Missing value at Excel row {row_number}")

        exam_id = int(exam_id)
        exam_type = int(exam_type)

        if exam_id in seen_ids:
            raise ValueError(f"Duplicate ExamId: {exam_id}")

        seen_ids.add(exam_id)
        records.append((exam_id, exam_type))

    if not records:
        raise ValueError("No migration records found.")

    values = ",\n".join(
        f"    ({exam_id}, {exam_type})"
        for exam_id, exam_type in records
    )

    today = datetime.now().strftime("%d/%m/%y")

    sql = f"""----------------------
-- Migration For Exam's ExamType
-- {today}
----------------------

USE [QuizSystem]
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @Migration TABLE (
    Id INT PRIMARY KEY,
    ExamType INT NOT NULL
);

INSERT INTO @Migration (Id, ExamType)
VALUES
{values};

BEGIN TRY
    BEGIN TRANSACTION;

    -- Update Exams
    UPDATE e
    SET e.ExamType = m.ExamType
    FROM [dbo].[Exams] e
    INNER JOIN @Migration m ON e.Id = m.Id;

    PRINT 'Updated Exams.ExamType successfully.';

    -- Verify updated records
    SELECT
        e.Id AS ExamId,
        e.ExamName,
        e.ExamType AS MigratedExamType
    FROM [dbo].[Exams] e
    INNER JOIN @Migration m ON e.Id = m.Id
    ORDER BY e.Id;

    -- Check IDs not found in database
    SELECT m.Id AS MissingExamId
    FROM @Migration m
    LEFT JOIN [dbo].[Exams] e ON e.Id = m.Id
    WHERE e.Id IS NULL;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
"""

    Path(output_path).write_text(sql, encoding="utf-8-sig")

    print(f"Excel records: {len(records)}")
    print(f"Generated SQL: {output_path}")


if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent

    excel_path = BASE_DIR / "exams.xlsx"
    output_path = BASE_DIR / "Migration_Exam_ExamType.sql"

    if not excel_path.exists():
        raise FileNotFoundError(f"Excel file not found: {excel_path}")

    generate_migration(excel_path, output_path)
