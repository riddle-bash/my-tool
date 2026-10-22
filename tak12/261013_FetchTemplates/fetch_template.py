from __future__ import annotations

import argparse
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any

import requests
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter


API_URL = "https://school.tak12.com/api/tak12/query"

DEFAULT_QUERY = """SELECT
    AIPrompts.Name,
    AIPrompts.PromptTemplate,

    AIPrompts.CategoryId,
    AIPromptCategories.Name AS CategoryName,

    AIPrompts.HtmlBlockTemplateId,
    HtmlBlockTemplates.Name AS HtmlTemplateName,
    HtmlBlockTemplates.Content,

    CASE AIPrompts.PromptType
        WHEN 1 THEN 'Feedback'
        WHEN 2 THEN 'Review'
        WHEN 3 THEN 'Generate'
        WHEN 4 THEN 'Edit'
        WHEN 5 THEN 'Extract'
    END AS PromptTypeName

FROM QuizSystem.dbo.AIPrompts
LEFT JOIN QuizSystem.dbo.AIPromptCategories
    ON AIPrompts.CategoryId = AIPromptCategories.Id
LEFT JOIN QuizSystem.dbo.HtmlBlockTemplates
    ON AIPrompts.HtmlBlockTemplateId = HtmlBlockTemplates.Id
WHERE AIPrompts.IsDeleted = 0
"""


def read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def parse_cookie_header(cookie_header: str) -> dict[str, str]:
    cookie = SimpleCookie()
    cookie.load(cookie_header)
    return {key: morsel.value for key, morsel in cookie.items()}


def fetch_rows(
    query: str,
    cookies: dict[str, str],
    timeout: int = 60,
) -> list[dict[str, Any]]:
    payload = {"query": query}

    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Origin": "https://school.tak12.com",
        "Referer": "https://school.tak12.com/",
    }

    response = requests.post(
        API_URL,
        headers=headers,
        cookies=cookies,
        json=payload,
        timeout=timeout,
    )

    response.raise_for_status()
    data = response.json()

    if not isinstance(data, list):
        raise ValueError("Expected API response to be a JSON array.")

    return data


def write_excel(rows: list[dict[str, Any]], output_path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Templates"

    if not rows:
        ws.append(["No data"])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(output_path)
        return

    columns = list(rows[0].keys())
    ws.append(columns)

    for cell in ws[1]:
        cell.font = Font(bold=True)

    for row in rows:
        ws.append([row.get(column) for column in columns])

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    for column_index, column_name in enumerate(columns, start=1):
        max_length = len(str(column_name))

        for excel_row in ws.iter_rows(
            min_row=2,
            min_col=column_index,
            max_col=column_index,
        ):
            value = excel_row[0].value

            if value is not None:
                max_length = max(max_length, len(str(value)))

        width = min(max_length + 2, 70)
        ws.column_dimensions[get_column_letter(column_index)].width = width

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)


def resolve_query(query_path: Path) -> str:
    if query_path.exists():
        query = read_text_file(query_path)
        if not query:
            raise ValueError("SQL query file is empty.")
        return query

    return DEFAULT_QUERY.strip()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch TAK12 AI templates and save to Excel."
    )

    parser.add_argument(
        "--cookies",
        type=Path,
        default=Path("cookies.txt"),
        help="Path to cookies.txt",
    )

    parser.add_argument(
        "--query",
        type=Path,
        default=Path("query.sql"),
        help="Path to SQL query file; falls back to built-in query if file is missing.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("fetch_templates.xlsx"),
        help="Output Excel file",
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="HTTP request timeout in seconds",
    )

    args = parser.parse_args()

    cookie_header = read_text_file(args.cookies)
    cookies = parse_cookie_header(cookie_header)

    if not cookies:
        raise ValueError("No cookies found in cookies file.")

    query = resolve_query(args.query)

    print("Fetching templates...")
    print(f"Query file: {args.query}")
    print(f"Output:     {args.output}")

    rows = fetch_rows(
        query=query,
        cookies=cookies,
        timeout=args.timeout,
    )

    print(f"Fetched {len(rows):,} rows.")

    write_excel(
        rows=rows,
        output_path=args.output,
    )

    print(f"Saved Excel: {args.output}")


if __name__ == "__main__":
    main()