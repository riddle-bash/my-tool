"""Run direct_query.sql through the TAK12 query API and save the returned question rows.

The API rejects EXEC ("query_not_allowed"), so direct_query.sql holds the body of
[dbo].[GetTopicQuestionsForPracticeSession] (procedure.sql) rewritten as one SELECT
batch. It returns Questions rows:
	Id	CreationTime	QuestionText	ImagePath	QuestionType	DefaultMark	ParentQuestionId	FeedbackMessage	QuestionName	QuestionCategoryId	QuestionStatus	CreatorUserId	LastModificationTime	LastModifierUserId	AdminReviewText	UserReportText	SortOrder	VocabLevel	ReviewFeedbackStatus	HighLight	DragDrop	WordOrderSeeds	DragDropImageHeight	DragDropImageUrl	DragDropImageWidth	DragDropRedundantAnswer	Grade	EnableStepByStepGuide	DisplayNote	Note	ShowRelatedTopicDetail	StepByStepGuide	EssayAnswerLines	EnableShortAnswer	ShowOnQuizOnly	Difficulty	CognitiveLevel	DisplayNotePosition	QuestionTextSupplement	DisplayAllChildren	AIReviewText	QuestionState	Hint	SourceQuestionId	VariantNote	OriginId	AnswersPosition	SubQuestionType	SubjectId	DragDropAnswerHtml	WorkspaceId	HiddenDueToContentError	ContentErrorHiddenTime

Usage:
	python fetch_eligible_question.py
	python fetch_eligible_question.py --exam-id 92 --topics 414,425 --is-admin 0
	python fetch_eligible_question.py --cookies cookies.txt --query direct_query.sql --output eligible_questions.xlsx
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

# Excel's hard per-cell limit; QuestionText/StepByStepGuide can blow past it.
EXCEL_CELL_LIMIT = 32767

# Columns shown in the console preview; the full row set still goes to --output.
PREVIEW_COLUMNS = ("Id", "QuestionType", "ParentQuestionId", "QuestionStatus", "QuestionName")


def truncate_for_excel(df: pd.DataFrame) -> int:
	"""Excel silently cuts cells over 32767 chars - cut them visibly instead."""
	marker = "... [truncated]"
	truncated = 0

	for column in df.columns:
		# pandas 3 gives text columns the "str" dtype, older ones "object".
		if not pd.api.types.is_string_dtype(df[column]):
			continue
		too_long = df[column].map(lambda v: isinstance(v, str) and len(v) > EXCEL_CELL_LIMIT)
		if not too_long.any():
			continue
		truncated += int(too_long.sum())
		df.loc[too_long, column] = df.loc[too_long, column].str.slice(
			0, EXCEL_CELL_LIMIT - len(marker)
		) + marker

	return truncated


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

	if not response.ok:
		# The endpoint answers with {"error": "..."} - surface it instead of a bare 400.
		raise SystemExit(f"API {response.status_code}: {response.text.strip()[:500]}")

	data = response.json()
	if not isinstance(data, list):
		raise ValueError(f"Expected API response to be a JSON array, got: {data!r}")
	return data


def resolve(script_dir: Path, value: str) -> Path:
	path = Path(value)
	return path if path.is_absolute() else (script_dir / path).resolve()


def main() -> None:
	parser = argparse.ArgumentParser(
		description="Fetch the questions eligible for a practice session via the TAK12 query API"
	)
	parser.add_argument("--cookies", default="cookies.txt", help="Path to cookie header text file")
	parser.add_argument("--query", default="direct_query.sql", help="Path to SQL file to run")
	parser.add_argument(
		"--output",
		default="eligible_questions.xlsx",
		help="Output file (.xlsx, .csv or .json by extension)",
	)
	parser.add_argument("--exam-id", type=int, help="Override @examId")
	parser.add_argument("--user-guid", help="Override @userGuid")
	parser.add_argument("--is-admin", type=int, choices=(0, 1), help="Override @isAdmin")
	parser.add_argument("--topics", help="Override @topics (comma separated topic ids, empty = all)")
	parser.add_argument(
		"--question-status-types",
		help="Override @questionStatusTypes (1=unseen, 2=mastered, 3=learning, 4=wrong)",
	)
	parser.add_argument("--difficulties", help="Override @difficulties")
	parser.add_argument("--vocab-levels", help="Override @vocabLevels")
	parser.add_argument("--cognitive-levels", help="Override @cognitiveLevels")
	parser.add_argument("--grades", help="Override @grades")
	parser.add_argument("--quiz-filter-type", type=int, choices=(0, 1, 2), help="Override @quizFilterType")
	parser.add_argument("--timeout", type=int, default=120, help="HTTP timeout in seconds")
	parser.add_argument("--print-query", action="store_true", help="Print the SQL being sent")
	args = parser.parse_args()

	# Question text is Vietnamese; the default Windows console codepage is not.
	sys.stdout.reconfigure(encoding="utf-8", errors="replace")

	script_dir = Path(__file__).resolve().parent

	query = strip_batch_syntax(read_text_file(resolve(script_dir, args.query)))
	query = override_params(query, {
		"examId": None if args.exam_id is None else str(args.exam_id),
		"userGuid": None if args.user_guid is None else quote(args.user_guid),
		"isAdmin": None if args.is_admin is None else str(args.is_admin),
		"topics": nullable(args.topics),
		"questionStatusTypes": nullable(args.question_status_types),
		"difficulties": nullable(args.difficulties),
		"vocabLevels": nullable(args.vocab_levels),
		"cognitiveLevels": nullable(args.cognitive_levels),
		"grades": nullable(args.grades),
		"quizFilterType": None if args.quiz_filter_type is None else str(args.quiz_filter_type),
	})

	if args.print_query:
		print(query)
		print("-" * 60)

	cookie_header = read_text_file(resolve(script_dir, args.cookies))
	if not cookie_header:
		raise SystemExit(f"Cookie file is empty: {resolve(script_dir, args.cookies)}")

	cookies = parse_cookie_header(cookie_header)
	rows = fetch_rows(query=query, cookies=cookies, timeout=args.timeout)

	df = pd.DataFrame(rows)

	output_path = resolve(script_dir, args.output)
	suffix = output_path.suffix.lower()
	if suffix == ".csv":
		df.to_csv(output_path, index=False, encoding="utf-8-sig")
	elif suffix == ".json":
		df.to_json(output_path, orient="records", force_ascii=False, indent=2)
	else:
		truncated = truncate_for_excel(df)
		df.to_excel(output_path, index=False)
		if truncated:
			print(f"Truncated {truncated} cell(s) to Excel's {EXCEL_CELL_LIMIT} char limit "
			      "(use --output *.json for the full text)")

	preview = [c for c in PREVIEW_COLUMNS if c in df.columns]
	if preview and not df.empty:
		print(df[preview].head(20).to_string(index=False))
		if len(df) > 20:
			print(f"... and {len(df) - 20} more")
		print("-" * 60)

	print(f"Fetched rows: {len(rows)}")
	print(f"Saved: {output_path}")


if __name__ == "__main__":
	main()
