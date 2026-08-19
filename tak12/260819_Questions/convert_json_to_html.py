"""Render TAK12 questions JSON into a standalone HTML file.

Usage:
    python convert_json_to_html.py
    python convert_json_to_html.py --input questions.json --output questions.html

No extra dependencies required (stdlib only). Open the resulting .html file
in any browser to view or print it. Using HTML instead of a PDF avoids the
xhtml2pdf/reportlab named-entity + font-embedding issues that caused
Vietnamese diacritics to render as black squares.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import string
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

BASE_URL = "https://tak12.com"
SCRIPT_DIR = Path(__file__).resolve().parent

ANSWER_LETTERS = string.ascii_uppercase


def rewrite_relative_img_src(raw_html: str, base_url: str) -> str:
    if not raw_html:
        return ""

    pattern = re.compile(
        r"(<img\b[^>]*\bsrc\s*=\s*)(['\"])(.*?)\2",
        flags=re.IGNORECASE | re.DOTALL,
    )

    def _replace(match: re.Match[str]) -> str:
        prefix, quote, src = match.group(1), match.group(2), match.group(3)
        src_trimmed = src.strip()

        if (
            src_trimmed.startswith("http://")
            or src_trimmed.startswith("https://")
            or src_trimmed.startswith("data:")
            or src_trimmed.startswith("file:")
        ):
            return f"{prefix}{quote}{src_trimmed}{quote}"

        absolute_src = urljoin(base_url.rstrip("/") + "/", src_trimmed)
        return f"{prefix}{quote}{absolute_src}{quote}"

    return pattern.sub(_replace, raw_html)


def safe_html(value: Any) -> str:
    """Return a value as an HTML fragment string.

    Source content stores rich text with named HTML entities (e.g. &ugrave;,
    &agrave;, &ecirc;) for Vietnamese characters. Browsers resolve the full
    named-entity table natively, so unlike xhtml2pdf we don't need to
    pre-decode entities - we can leave them as-is and let the browser render
    them. We still guard against None/non-str values.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return html.escape(str(value))


def render_answer(index: int, answer: dict[str, Any], base_url: str) -> str:
    letter = ANSWER_LETTERS[index] if index < len(ANSWER_LETTERS) else str(index + 1)
    answer_text = rewrite_relative_img_src(safe_html(answer.get("AnswerText", "")), base_url)
    is_correct = bool(answer.get("IsCorrect"))
    row_class = " correct-answer" if is_correct else ""
    return f"<p class='answer-row{row_class}'>{letter}. {answer_text}</p>"


def question_to_html(idx: int, question: dict[str, Any], base_url: str) -> str:
    exam_name = html.escape(str(question.get("ExamName", "")))
    topic = html.escape(str(question.get("Topic", "")))
    question_id = html.escape(str(question.get("QuestionId", "")))

    question_text = rewrite_relative_img_src(safe_html(question.get("QuestionText", "")), base_url)
    feedback = rewrite_relative_img_src(safe_html(question.get("Feedback", "")), base_url)

    answers = question.get("Answers", []) or []
    answers_html = "".join(render_answer(i, answer, base_url) for i, answer in enumerate(answers))
    if not answers_html:
        answers_html = "<p><i>Không có đáp án.</i></p>"

    meta_html = ""
    if exam_name or topic:
        meta_html = f"<p class='meta'>Nguồn: {exam_name}{' - ' + topic if topic else ''}</p>"

    feedback_html = ""
    if feedback.strip():
        feedback_html = (
            "<h3 class='section-label'>Giải thích</h3>"
            f"<div class='feedback'>{feedback}</div>"
        )

    return f"""
    <div class='question-block'>
        <p class='question-header'>
            <span class='question-number'>Câu {idx}</span>
            <span class='question-id'>(Question ID: {question_id})</span>
        </p>
        {meta_html}
        <div class='question-text'>{question_text}</div>
        <div class='answers'>{answers_html}</div>
        {feedback_html}
    </div>
    """


def questions_to_html(questions: list[dict[str, Any]], base_url: str) -> str:
    content = "".join(question_to_html(idx, q, base_url) for idx, q in enumerate(questions, start=1))

    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<title>Danh sách câu hỏi</title>
<style>
    /* Print-friendly page setup - works when printed to PDF from the browser too */
    @media print {{
        @page {{ size: A4; margin: 18mm; }}
        .question-block {{ break-inside: avoid; page-break-inside: avoid; }}
    }}

    body {{
        font-family: "Times New Roman", "Noto Serif", Georgia, serif;
        font-size: 16px;
        color: #1a1a1a;
        max-width: 900px;
        margin: 0 auto;
        padding: 24px;
        line-height: 1.5;
    }}

    h1 {{ font-size: 22px; margin: 0 0 18px 0; }}

    .question-block {{
        margin-bottom: 22px;
        padding-bottom: 14px;
        border-bottom: 1px solid #e5e5e5;
    }}
    .question-block:last-child {{ border-bottom: none; }}

    .question-header {{
        font-weight: bold;
        margin: 0 0 6px 0;
    }}
    .question-number {{ text-decoration: underline; }}
    .question-id {{ font-weight: bold; margin-left: 6px; }}

    .meta {{
        color: #555;
        font-size: 13px;
        margin: 0 0 8px 0;
    }}

    .question-text {{
        font-weight: bold;
        font-size: 16px;
        line-height: 1.5em;
        margin: 0 0 10px 0;
    }}

    .answers {{ margin: 0 0 8px 20px; }}
    .answer-row {{
        margin: 0 0 8px 0;
        line-height: 1.4em;
    }}
    .correct-answer {{
        font-weight: bold;
        color: #1C581F;
    }}

    .section-label {{
        font-size: 14px;
        margin: 8px 0 4px 0;
    }}
    .feedback {{ line-height: 1.5em; }}

    img {{
        max-width: 100%;
        height: auto;
    }}
</style>
</head>
<body>
    <h1>Danh sách câu hỏi ({len(questions)} câu)</h1>
    {content}
</body>
</html>
"""


def write_html(html_content: str, output_path: Path) -> None:
    output_path.write_text(html_content, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert TAK12 questions JSON to HTML")
    parser.add_argument("--input", default="questions.json", help="Path to grouped questions JSON")
    parser.add_argument("--output", default="questions.html", help="Output HTML path")
    parser.add_argument("--base-url", default=BASE_URL, help="Base URL for relative image src values")
    args = parser.parse_args()

    input_path = (SCRIPT_DIR / args.input).resolve() if not Path(args.input).is_absolute() else Path(args.input)
    output_path = (SCRIPT_DIR / args.output).resolve() if not Path(args.output).is_absolute() else Path(args.output)

    questions = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(questions, list):
        raise ValueError("Input JSON must be an array of question objects.")

    html_content = questions_to_html(questions, base_url=args.base_url)
    write_html(html_content, output_path)

    print(f"Loaded questions: {len(questions)}")
    print(f"Saved HTML: {output_path}")


if __name__ == "__main__":
    main()