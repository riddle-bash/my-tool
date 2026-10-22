"""Fetch TAK12 user exam/subscription report via API query and save directly to Excel.

Usage:
	python fetch_users.py
	python fetch_users.py --cookies cookies.txt --query query.sql --output users.xlsx
"""

from __future__ import annotations

import argparse
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any

import pandas as pd
import requests


API_URL = "https://school.tak12.com/api/tak12/query"


def read_text_file(path: Path) -> str:
	return path.read_text(encoding="utf-8").strip()


def parse_cookie_header(cookie_header: str) -> dict[str, str]:
	cookie = SimpleCookie()
	cookie.load(cookie_header)
	return {key: morsel.value for key, morsel in cookie.items()}


def fetch_rows(query: str, cookies: dict[str, str], timeout: int = 60) -> list[dict[str, Any]]:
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


def main() -> None:
	parser = argparse.ArgumentParser(description="Fetch TAK12 users report and save to Excel")
	parser.add_argument("--cookies", default="cookies.txt", help="Path to cookie header text file")
	parser.add_argument("--query", default="query.sql", help="Path to SQL query file")
	parser.add_argument("--output", default="users.xlsx", help="Path to output Excel file")
	parser.add_argument("--timeout", type=int, default=60, help="HTTP timeout in seconds")
	args = parser.parse_args()

	script_dir = Path(__file__).resolve().parent
	cookies_path = (script_dir / args.cookies).resolve() if not Path(args.cookies).is_absolute() else Path(args.cookies)
	query_path = (script_dir / args.query).resolve() if not Path(args.query).is_absolute() else Path(args.query)
	output_path = (script_dir / args.output).resolve() if not Path(args.output).is_absolute() else Path(args.output)

	cookie_header = read_text_file(cookies_path)
	query = read_text_file(query_path)

	cookies = parse_cookie_header(cookie_header)
	rows = fetch_rows(query=query, cookies=cookies, timeout=args.timeout)

	df = pd.DataFrame(rows)
	df.to_excel(output_path, index=False)

	print(f"Fetched rows: {len(rows)}")
	print(f"Saved: {output_path}")


if __name__ == "__main__":
	main()
