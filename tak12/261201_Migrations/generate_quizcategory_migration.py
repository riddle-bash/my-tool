
from openpyxl import load_workbook
from pathlib import Path
from datetime import datetime


def to_sql_bit(value):
    """Convert Excel Boolean values to SQL Server BIT values."""
    if isinstance(value, bool):
        return 1 if value else 0

    if isinstance(value, (int, float)) and value in (0, 1):
        return int(value)

    if isinstance(value, str):
        value = value.strip().upper()
        if value == "TRUE":
            return 1
        if value == "FALSE":
            return 0

    raise ValueError(f"Invalid Migrated IsLearn value: {value!r}")


def generate_migration(excel_path, output_path):
    workbook = load_workbook(excel_path, data_only=True)
    sheet = workbook.active

    # Read column headers
    headers = {
        str(cell.value).strip(): index
        for index, cell in enumerate(sheet[1])
        if cell.value is not None
    }

    required = ["Quiz Category ID", "Migrated IsLearn"]

    for column in required:
        if column not in headers:
            raise ValueError(f"Missing Excel column: {column}")

    id_col = headers["Quiz Category ID"]
    learn_col = headers["Migrated IsLearn"]

    records = []
    seen_ids = set()

    # Read migration data
    for row_number, row in enumerate(
        sheet.iter_rows(min_row=2, values_only=True), start=2
    ):
        category_id = row[id_col]
        is_learn = row[learn_col]

        if category_id is None and is_learn is None:
            continue

        if category_id is None:
            raise ValueError(f"Missing Quiz Category ID at row {row_number}")

        category_id = int(category_id)

        if category_id in seen_ids:
            raise ValueError(f"Duplicate Quiz Category ID: {category_id}")

        seen_ids.add(category_id)
        is_learn = to_sql_bit(is_learn)

        records.append((category_id, is_learn))

    if not records:
        raise ValueError("No migration records found.")

    # Generate SQL VALUES
    values = ",\n".join(
        f"    ({category_id}, {is_learn})"
        for category_id, is_learn in records
    )

    today = datetime.now().strftime("%d/%m/%y")

    sql = f"""----------------------
-- Migration For Quiz Category's IsLearn
-- {today}
----------------------

USE [QuizSystem]
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @Migration TABLE (
    Id INT PRIMARY KEY,
    IsLearn BIT NOT NULL
);

INSERT INTO @Migration (Id, IsLearn)
VALUES
{values};

BEGIN TRY
    BEGIN TRANSACTION;

    -- Update QuizCategories
    UPDATE qc
    SET qc.IsLearn = m.IsLearn
    FROM [dbo].[QuizCategories] qc
    INNER JOIN @Migration m ON qc.Id = m.Id;

    PRINT 'Updated QuizCategories.IsLearn successfully.';

    -- Verify updated records
    SELECT
        qc.Id,
        qc.Name,
        qc.IsLearn AS MigratedIsLearn
    FROM [dbo].[QuizCategories] qc
    INNER JOIN @Migration m ON qc.Id = m.Id
    ORDER BY qc.Id;

    -- Check IDs not found in database
    SELECT m.Id AS MissingQuizCategoryId
    FROM @Migration m
    LEFT JOIN [dbo].[QuizCategories] qc ON qc.Id = m.Id
    WHERE qc.Id IS NULL;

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

    excel_path = BASE_DIR / "quiz_category.xlsx"
    output_path = BASE_DIR / "Migration_QuizCategory_IsLearn.sql"

    if not excel_path.exists():
        raise FileNotFoundError(f"Excel file not found: {excel_path}")

    generate_migration(excel_path, output_path)

