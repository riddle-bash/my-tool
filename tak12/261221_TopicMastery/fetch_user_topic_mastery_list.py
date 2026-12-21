"""Run query.sql through the TAK12 query API and report a user's topic progress.

query.sql returns one row per (Exam, Topic) pair -- a topic repeats across the programs it
belongs to, and each program's bands give it a different score. Two sheets come out of that:

  TopicExamPairs  every pair, as returned (the raw mastery input)
  TopicMastery    one row per topic: its best pair score, ordered by calculated progress
                  then by topic index (SortOrder, TopicId)

Usage:
	python fetch_user_topic_mastery_list.py
	python fetch_user_topic_mastery_list.py --email someone@example.com
	python fetch_user_topic_mastery_list.py --exam-ids 92 --include-empty
	python fetch_user_topic_mastery_list.py --output topic_mastery.xlsx --top 40
"""

from __future__ import annotations

import argparse
import re
import sys
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any

import pandas as pd
import requests


API_URL = "https://school.tak12.com/api/tak12/query"

# UserTopicRecord.UpdateTime is UTC and arrives as an ISO-8601 string, which Excel reads as
# text -- so its date filter offers plain string matching instead of a year/month/day tree.
# This column holds the same instant as a real datetime in the app's timezone (the one
# User.CalculateRemainingDayCount and friends use), ready to filter and sort on.
LOCAL_TIME_COLUMN = "LastUpdateTimeVN"
LOCAL_TIMEZONE = "Asia/Ho_Chi_Minh"

# Identifies a topic row once the exam dimension is collapsed away.
MASTERY_COLUMNS = (
	"TopicId",
	"TopicName",
	"TopicEnglishName",
	"TopicSortOrder",
	"ExamId",
	"ExamName",
	"TotalQuestions",
	"AnsweredQuestions",
	"CorrectQuestions",
	"IncorrectQuestions",
	"UnansweredQuestions",
	"ScoreRatio",
	"AccuracyPercentage",
	"OverallProgressPercentage",
	"LastUpdateTime",
	LOCAL_TIME_COLUMN,
)

PAIR_PREVIEW_COLUMNS = (
	"ExamId",
	"TopicId",
	"TopicName",
	"AnsweredQuestions",
	"CorrectQuestions",
	"ScoreRatio",
	"OverallProgressPercentage",
)

MASTERY_PREVIEW_COLUMNS = (
	"TopicId",
	"TopicName",
	"ExamId",
	"AnsweredQuestions",
	"CorrectQuestions",
	"AccuracyPercentage",
	"OverallProgressPercentage",
)


def read_text_file(path: Path) -> str:
	return path.read_text(encoding="utf-8").strip()


def parse_cookie_header(cookie_header: str) -> dict[str, str]:
	cookie = SimpleCookie()
	cookie.load(cookie_header)
	return {key: morsel.value for key, morsel in cookie.items()}


def strip_batch_syntax(query: str) -> str:
	"""The API runs a single batch, so drop the SSMS-only `USE [..]` / `GO` lines."""
	lines = [
		line
		for line in query.splitlines()
		if not re.match(r"^\s*(GO|USE\s+\[?\w+\]?)\s*$", line, flags=re.IGNORECASE)
	]
	return "\n".join(lines).strip()


def quote(value: str) -> str:
	return "N'" + value.replace("'", "''") + "'"


def nullable(value: str | None) -> str | None:
	"""An empty string on the CLI means "clear this filter" -> SQL NULL."""
	if value is None:
		return None
	return quote(value) if value.strip() else "NULL"


def override_params(query: str, values: dict[str, str | None]) -> str:
	"""Patch the `DECLARE @param <type> = value;` lines with the CLI values."""
	for name, value in values.items():
		if value is None:
			continue

		pattern = r"^(\s*DECLARE\s+@" + name + r"\s+[^=\n]*?=\s*)(.*?)(\s*;\s*)$"
		query, count = re.subn(
			pattern,
			lambda m, v=value: m.group(1) + v + m.group(3),
			query,
			flags=re.IGNORECASE | re.MULTILINE,
		)
		if count == 0:
			raise SystemExit(f"DECLARE @{name} not found in the query; cannot override it.")

	return query


def fetch_rows(query: str, cookies: dict[str, str], timeout: int = 120) -> list[dict[str, Any]]:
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

	if not response.ok:
		# The endpoint answers with {"error": "..."} - surface it instead of a bare 400.
		raise SystemExit(f"API {response.status_code}: {response.text.strip()[:500]}")

	data = response.json()
	if not isinstance(data, list):
		raise ValueError(f"Expected API response to be a JSON array, got: {data!r}")
	return data


def add_local_time(df: pd.DataFrame) -> pd.DataFrame:
	"""Add LOCAL_TIME_COLUMN next to LastUpdateTime as a tz-naive local datetime.

	Excel cannot store an offset, so the timezone is dropped after converting -- the column
	is local wall-clock time, and LastUpdateTime keeps the original UTC string beside it.
	"""
	if "LastUpdateTime" not in df.columns or LOCAL_TIME_COLUMN in df.columns:
		return df

	utc = pd.to_datetime(df["LastUpdateTime"], errors="coerce", utc=True)
	local = utc.dt.tz_convert(LOCAL_TIMEZONE).dt.tz_localize(None)
	df.insert(df.columns.get_loc("LastUpdateTime") + 1, LOCAL_TIME_COLUMN, local)

	return df


def build_mastery(pairs: pd.DataFrame) -> pd.DataFrame:
	"""Collapse the exam dimension: a topic's mastery is its best-scoring pair.

	Matches how the app reads a topic's score when no single program is in play
	(GroupBy(TopicId).Max(OverallProgressPercentage) in the MasteryTopic achievement).
	"""
	if pairs.empty:
		return pairs

	best_idx = pairs.groupby("TopicId")["OverallProgressPercentage"].idxmax()
	mastery = pairs.loc[best_idx].copy()

	mastery["ExamCount"] = mastery["TopicId"].map(pairs.groupby("TopicId").size())

	columns = [c for c in MASTERY_COLUMNS if c in mastery.columns] + ["ExamCount"]
	mastery = mastery[columns]

	sort_keys = ["OverallProgressPercentage"] + [
		c for c in ("TopicSortOrder", "TopicId") if c in mastery.columns
	]
	mastery = mastery.sort_values(
		sort_keys,
		ascending=[False] + [True] * (len(sort_keys) - 1),
	)

	return mastery.reset_index(drop=True)


def print_table(df: pd.DataFrame, columns: tuple[str, ...], limit: int) -> None:
	available = [c for c in columns if c in df.columns]
	if df.empty or not available:
		print("(no rows)")
		return

	print(df[available].head(limit).to_string(index=False))
	if len(df) > limit:
		print(f"... and {len(df) - limit} more")


def resolve(script_dir: Path, value: str) -> Path:
	path = Path(value)
	return path if path.is_absolute() else (script_dir / path).resolve()


def main() -> None:
	parser = argparse.ArgumentParser(
		description="Fetch a user's topic / topic-exam progress via the TAK12 query API"
	)
	parser.add_argument("--cookies", default="cookies.txt", help="Path to cookie header text file")
	parser.add_argument("--query", default="query.sql", help="Path to SQL file to run")
	parser.add_argument(
		"--output",
		default="user_topic_mastery.xlsx",
		help="Output file (.xlsx writes both sheets; .csv/.json write the pair rows only)",
	)
	parser.add_argument("--email", help="Override @email (the account to report on)")
	parser.add_argument("--user-guid", help="Override @userGuid; wins over --email")
	parser.add_argument("--exam-ids", help="Override @examIds (comma separated, empty = all)")
	parser.add_argument("--topic-ids", help="Override @topicIds (comma separated, empty = all)")
	parser.add_argument(
		"--include-empty",
		action="store_true",
		help="Keep pairs with no matching record (@onlyWithRecords = 0)",
	)
	parser.add_argument("--top", type=int, default=25, help="Rows per console table")
	parser.add_argument("--timeout", type=int, default=120, help="HTTP timeout in seconds")
	parser.add_argument("--print-query", action="store_true", help="Print the SQL being sent")
	args = parser.parse_args()

	# Topic names are Vietnamese; the default Windows console codepage is not.
	sys.stdout.reconfigure(encoding="utf-8", errors="replace")

	script_dir = Path(__file__).resolve().parent

	query = strip_batch_syntax(read_text_file(resolve(script_dir, args.query)))
	query = override_params(query, {
		"email": None if args.email is None else quote(args.email),
		"userGuid": None if args.user_guid is None else quote(args.user_guid),
		"examIds": nullable(args.exam_ids),
		"topicIds": nullable(args.topic_ids),
		"onlyWithRecords": "0" if args.include_empty else None,
	})

	if args.print_query:
		print(query)
		print("-" * 60)

	cookie_header = read_text_file(resolve(script_dir, args.cookies))
	if not cookie_header:
		raise SystemExit(f"Cookie file is empty: {resolve(script_dir, args.cookies)}")

	cookies = parse_cookie_header(cookie_header)
	rows = fetch_rows(query=query, cookies=cookies, timeout=args.timeout)

	pairs = pd.DataFrame(rows)
	if pairs.empty:
		# A wrong email resolves @targetGuid to NULL, which returns nothing with the default filter.
		raise SystemExit(
			"No rows returned. Check the email/guid exists and has UserTopicRecords, "
			"or pass --include-empty to see the pairs regardless."
		)

	pairs = add_local_time(pairs)
	mastery = build_mastery(pairs)

	who = pairs.iloc[0]
	print(f"User: {who.get('Email')}  ({who.get('UserGuid')})")
	print(f"Topic-exam pairs: {len(pairs)}   Distinct topics: {len(mastery)}")
	print("-" * 60)
	print(f"Topic-exam pairs (top {args.top} by progress)")
	print_table(pairs, PAIR_PREVIEW_COLUMNS, args.top)
	print("-" * 60)
	print(f"Topic mastery -- best score per topic (top {args.top})")
	print_table(mastery, MASTERY_PREVIEW_COLUMNS, args.top)
	print("-" * 60)

	output_path = resolve(script_dir, args.output)
	suffix = output_path.suffix.lower()
	if suffix == ".csv":
		pairs.to_csv(output_path, index=False, encoding="utf-8-sig")
	elif suffix == ".json":
		pairs.to_json(output_path, orient="records", force_ascii=False, indent=2)
	else:
		with pd.ExcelWriter(output_path) as writer:
			pairs.to_excel(writer, sheet_name="TopicExamPairs", index=False)
			mastery.to_excel(writer, sheet_name="TopicMastery", index=False)

	print(f"Saved: {output_path}")


if __name__ == "__main__":
	main()
