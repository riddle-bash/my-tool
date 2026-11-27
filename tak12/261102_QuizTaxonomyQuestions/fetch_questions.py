"""Fetch TAK12 question rows (by quiz ids + taxonomy), group answers by question, and save to JSON.

Usage:
	python fetch_questions.py
	python fetch_questions.py --cookies cookies.txt --query query.sql --output questions.json
"""

from __future__ import annotations

import argparse
import json
from collections import OrderedDict
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any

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


def group_questions(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
	grouped: OrderedDict[int, dict[str, Any]] = OrderedDict()

	for row in rows:
		qid = row.get("QuestionId")
		if qid is None:
			continue

		if qid not in grouped:
			grouped[qid] = {
				"ExamName": row.get("ExamName") or "",
				# query.sql returns the taxonomy as TaxonomyName; the HTML
				# renderer reads Topic, so map it here.
				"Topic": row.get("Topic") or row.get("TaxonomyName") or "",
				"QuestionId": qid,
				"QuestionType": row.get("QuestionType"),
				"QuestionText": row.get("QuestionText") or "",
				# NULL for questions without a Type 8 parent passage.
				"ParentQuestionText": row.get("ParentQuestionText") or "",
				"Answers": [],
				"Blanks": [],
				"Feedback": row.get("Feedback") or "",
			}

		question = grouped[qid]

		# Type 1: Multiple Choice
		aid = row.get("AnswerId")
		atext = row.get("AnswerText") or ""
		aiQuestionId = row.get("AnswerQuestionId")
		aiIsCorrect = row.get("AnswerIsCorrect")

		if aid is not None:
			# Prevent duplicates
			if not any(
				answer["AnswerId"] == aid
				for answer in question["Answers"]
			):
				question["Answers"].append({
					"AnswerId": aid,
					"AnswerText": atext,
					"QuestionId": aiQuestionId,
					"IsCorrect": aiIsCorrect,
				})

		# Type 3: Fill in Blank
		sub_question_id = row.get("SubQuestionId")
		sub_question_text = row.get("SubQuestionText")

		if sub_question_id is not None:
			# Prevent duplicates
			if not any(
				blank["QuestionId"] == sub_question_id
				for blank in question["Blanks"]
			):
				question["Blanks"].append({
					"QuestionId": sub_question_id,
					"Text": sub_question_text or "",
				})

	return list(grouped.values())


def main() -> None:
	parser = argparse.ArgumentParser(description="Fetch and group TAK12 questions by quiz ids + taxonomy")
	parser.add_argument("--cookies", default="cookies.txt", help="Path to cookie header text file")
	parser.add_argument("--query", default="query.sql", help="Path to SQL query file")
	parser.add_argument("--output", default="questions.json", help="Path to output JSON file")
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
	questions = group_questions(rows)

	output_path.write_text(json.dumps(questions, ensure_ascii=False, indent=2), encoding="utf-8")

	print(f"Fetched rows: {len(rows)}")
	print(f"Grouped questions: {len(questions)}")
	print(f"Saved: {output_path}")


if __name__ == "__main__":
	main()
