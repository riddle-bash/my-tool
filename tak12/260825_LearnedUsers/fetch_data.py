from __future__ import annotations

import argparse
import time
from datetime import datetime, timedelta
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any

import requests
from openpyxl import Workbook


API_URL = "https://school.tak12.com/api/tak12/query"


def read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def parse_cookie_header(cookie_header: str) -> dict[str, str]:
    cookie = SimpleCookie()
    cookie.load(cookie_header)

    return {
        key: morsel.value
        for key, morsel in cookie.items()
    }


def fetch_rows(
    query: str,
    cookies: dict[str, str],
    timeout: int = 120,
    retries: int = 3,
) -> list[dict[str, Any]]:

    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Origin": "https://school.tak12.com",
        "Referer": "https://school.tak12.com/",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 "
            "(KHTML, like Gecko) "
            "Chrome/151.0.0.0 Safari/537.36"
        ),
    }

    for attempt in range(1, retries + 1):
        try:
            response = requests.post(
                API_URL,
                headers=headers,
                cookies=cookies,
                json={"query": query},
                timeout=timeout,
            )

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, list):
                raise ValueError(
                    "Expected API response to be a JSON array."
                )

            return data

        except Exception as exc:
            print(
                f"Request failed "
                f"(attempt {attempt}/{retries}): {exc}"
            )

            if attempt == retries:
                raise

            time.sleep(2 ** (attempt - 1))

    return []


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--cookies",
        default="cookies.txt",
    )

    parser.add_argument(
        "--query",
        default="query.sql",
    )

    parser.add_argument(
        "--output",
        default="result.xlsx",
    )

    parser.add_argument(
        "--start-date",
        default="2026-07-07 17:00:00.000Z",
    )

    parser.add_argument(
        "--end-date",
        default="2026-08-21 17:00:00.000Z",
    )

    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent

    cookies_path = (
        script_dir / args.cookies
        if not Path(args.cookies).is_absolute()
        else Path(args.cookies)
    )

    query_path = (
        script_dir / args.query
        if not Path(args.query).is_absolute()
        else Path(args.query)
    )

    output_path = (
        script_dir / args.output
        if not Path(args.output).is_absolute()
        else Path(args.output)
    )

    cookies = parse_cookie_header(
        read_text_file(cookies_path)
    )

    base_query = read_text_file(query_path)

    start_date = datetime.strptime(
        args.start_date,
        "%Y-%m-%d %H:%M:%S.%fZ",
    )

    end_date = datetime.strptime(
        args.end_date,
        "%Y-%m-%d %H:%M:%S.%fZ",
    )

    workbook = Workbook(write_only=True)
    worksheet = workbook.create_sheet("Data")

    headers: list[str] | None = None

    current_date = start_date

    total_rows = 0

    while current_date < end_date:

        next_date = current_date + timedelta(days=1)

        # These are UTC boundaries.
        start_utc = current_date.strftime(
            "%Y-%m-%d %H:%M:%S.%fZ"
        )

        end_utc = next_date.strftime(
            "%Y-%m-%d %H:%M:%S.%fZ"
        )

        print(
            f"Fetching "
            f"{start_utc} -> {end_utc}"
        )

        query = (
            base_query
            .replace(
                "{startdateutc}",
                start_utc,
            )
            .replace(
                "{enddateutc}",
                end_utc,
            )
        )

        rows = fetch_rows(
            query=query,
            cookies=cookies,
        )

        print(
            f"  Received {len(rows):,} rows"
        )

        if rows:

            if headers is None:
                headers = list(rows[0].keys())
                worksheet.append(headers)

            for row in rows:
                worksheet.append([
                    row.get(column)
                    for column in headers
                ])

            total_rows += len(rows)

        current_date = next_date

        print(
            f"  Total rows: {total_rows:,}"
        )

        print()

    print("Saving Excel...")

    workbook.save(output_path)

    print(
        f"Done. "
        f"Total rows: {total_rows:,}"
    )

    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()