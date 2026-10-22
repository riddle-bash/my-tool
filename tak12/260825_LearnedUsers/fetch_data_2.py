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
	ws.title = "Attempts"

	if not rows:
		ws.append(["No data"])
		wb.save(output_path)
		return

	# Preserve the column order returned by the API.
	columns = list(rows[0].keys())

	# Header
	ws.append(columns)

	for cell in ws[1]:
		cell.font = Font(bold=True)

	# Data
	for row in rows:
		ws.append([
			row.get(column)
			for column in columns
		])

	# Freeze header
	ws.freeze_panes = "A2"

	# Enable autofilter
	ws.auto_filter.ref = ws.dimensions

	# Auto-size columns
	for column_index, column_name in enumerate(columns, start=1):
		max_length = len(str(column_name))

		for row in ws.iter_rows(
			min_row=2,
			min_col=column_index,
			max_col=column_index,
		):
			value = row[0].value

			if value is not None:
				max_length = max(
					max_length,
					len(str(value)),
				)

		# Prevent extremely wide columns
		width = min(max_length + 2, 50)

		ws.column_dimensions[
			get_column_letter(column_index)
		].width = width

	output_path.parent.mkdir(parents=True, exist_ok=True)
	wb.save(output_path)


def main() -> None:
	parser = argparse.ArgumentParser(
		description="Fetch TAK12 attempt rows and save to Excel."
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
		help="Path to SQL query file",
	)

	parser.add_argument(
		"--output",
		type=Path,
		default=Path("fetch_attempts.xlsx"),
		help="Output Excel file",
	)

	parser.add_argument(
		"--timeout",
		type=int,
		default=120,
		help="HTTP request timeout in seconds",
	)

	args = parser.parse_args()

	# Read cookies.txt
	cookie_header = read_text_file(args.cookies)
	cookies = parse_cookie_header(cookie_header)

	if not cookies:
		raise ValueError("No cookies found in cookies.txt.")

	# Read SQL
	query = read_text_file(args.query)

	if not query:
		raise ValueError("SQL query is empty.")

	print(f"Fetching attempts...")
	print(f"Query:  {args.query}")
	print(f"Output: {args.output}")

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