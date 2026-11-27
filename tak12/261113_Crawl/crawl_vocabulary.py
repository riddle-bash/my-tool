"""
Crawl Pearson GSE Teacher Toolkit vocabulary API and export to Excel.

Usage:
    python crawl_vocabulary.py
    python crawl_vocabulary.py --topics 1 --audiences YL --gse-from 10 --gse-to 90
    python crawl_vocabulary.py --topics 1 2 3 --out vocab.xlsx

    # sweep every level-1 topic from the topics API (each with its own audience)
    python crawl_vocabulary.py --all-topics --out vocabulary_all.xlsx
    python crawl_vocabulary.py --all-topics --only-audiences YL --resume
"""

import argparse
import json
import sys
import time
from urllib.parse import quote

import requests
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

API = "https://www.english.com/gse/teacher-toolkit/user/api/v1/vocabulary/search"
TOPICS_API = "https://www.english.com/gse/teacher-toolkit/user/api/v1/vocabulary/topics"
REFERER = "https://www.english.com/gse/teacher-toolkit/user/vocabulary"

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": REFERER,
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "X-Requested-With": "XMLHttpRequest",
}

COLUMNS = [
    ("itemId", "Item ID"),
    ("expression", "Expression"),
    ("expression_bre", "Expression (BrE)"),
    ("definition", "Definition"),
    ("example", "Example"),
    ("gse", "GSE"),
    ("cefr", "CEFR"),
    ("audience", "Audience"),
    ("grammatical_categories", "Grammatical Categories"),
    ("topic_level1", "Topic (Level 1)"),
    ("topic_level2", "Topic (Level 2)"),
    ("topics_full", "Topics (full path)"),
    ("collos", "Collocations"),
    ("variants", "Variants"),
    ("thesaurus", "Thesaurus"),
    ("audio_ame", "Audio (AmE)"),
    ("audio_bre", "Audio (BrE)"),
    ("region_label", "Region Label"),
    ("region_note", "Region Note"),
    ("region_variants", "Region Variants"),
    ("temporaryGse", "Temporary GSE"),
    ("source_topic_ids", "Source Topic IDs"),
    ("source_topics", "Source Topics"),
]

TOPIC_COLUMNS = [
    ("id", "Topic ID"),
    ("level", "Level"),
    ("audience", "Audience"),
    ("label", "Label"),
    ("parent_id", "Parent ID"),
    ("parent_label", "Parent Label"),
    ("root_id", "Root ID"),
    ("root_label", "Root Label"),
    ("path", "Full Path"),
]


def build_filters(gse_from, gse_to, topics, audiences, categories):
    """Filters are sent as a JSON blob in the query string."""
    return {
        "gseRange": {"from": str(gse_from), "to": str(gse_to)},
        "topics": [str(t) for t in topics],
        "audiences": list(audiences),
        "grammaticalCategories": list(categories),
    }


def fetch_page(session, filters, page, query_string, sort, retries=3, pause=0.5):
    # Keep the filters JSON compact and encoded exactly like the site does.
    filters_json = json.dumps(filters, separators=(",", ":"))
    url = (
        f"{API}?filters={quote(filters_json, safe='')}"
        f"&page={page}&query_string={quote(query_string, safe='')}&sort={sort}"
    )
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except Exception as err:  # noqa: BLE001 - retry on any transport/parse error
            last_err = err
            print(f"  ! page {page} attempt {attempt}/{retries} failed: {err}")
            time.sleep(pause * attempt * 2)
    raise RuntimeError(f"page {page} failed after {retries} attempts: {last_err}")


def fetch_topics(session=None):
    """Full topic taxonomy (level 1 -> 2 -> 3), each root tagged with its audience."""
    session = session or requests.Session()
    resp = session.get(TOPICS_API, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.json().get("data") or []


def flatten_topics(tree):
    """Depth-first walk of the taxonomy into flat rows carrying parent/root/path."""
    rows = []

    def walk(node, parent, root, path):
        here = path + [node.get("label", "")]
        rows.append(
            {
                "id": node.get("id", ""),
                "level": node.get("level", ""),
                # Only roots carry an audience; children inherit it.
                "audience": node.get("audience") or (root or {}).get("audience", ""),
                "label": node.get("label", ""),
                "parent_id": (parent or {}).get("id", ""),
                "parent_label": (parent or {}).get("label", ""),
                "root_id": (root or node).get("id", ""),
                "root_label": (root or node).get("label", ""),
                "path": " > ".join(p for p in here if p),
            }
        )
        for child in node.get("children") or []:
            walk(child, node, root or node, here)

    for root in tree:
        walk(root, None, None, [])
    return rows


def crawl_all_topics(tree, args):
    """Crawl every level-1 topic in turn, merging results and deduping by itemId."""
    wanted = {a.upper() for a in args.only_audiences} if args.only_audiences else None
    roots = [
        t for t in tree
        if not wanted or (t.get("audience", "").upper() in wanted)
    ]
    print(f"Sweeping {len(roots)} level-1 topics"
          + (f" (audiences {sorted(wanted)})" if wanted else ""))

    merged = {}
    done = set()
    if args.resume:
        merged, done = load_checkpoint(args.checkpoint)
        if done:
            print(f"Resuming: {len(done)} topics already done, {len(merged)} items cached")

    for idx, topic in enumerate(roots, start=1):
        tid, label = topic.get("id", ""), topic.get("label", "")
        audience = topic.get("audience", "")
        if tid in done:
            print(f"[{idx}/{len(roots)}] skip {tid} {label} (done)")
            continue

        print(f"[{idx}/{len(roots)}] topic {tid} ({audience}) {label}")
        filters = build_filters(args.gse_from, args.gse_to, [tid], [audience], args.categories)
        try:
            rows, _ = crawl(filters, args.query, args.sort, args.pause, args.max_pages,
                            indent="    ")
        except Exception as err:  # noqa: BLE001 - one bad topic shouldn't kill the sweep
            print(f"    ! topic {tid} failed: {err} (skipping)")
            continue

        tag = f"{tid}: {label}"
        for row in rows:
            key = row["itemId"] or (row["expression"], row["gse"])
            existing = merged.get(key)
            if existing:
                # Same word can sit under several topics - accumulate the sources.
                merge_source(existing, tid, tag)
            else:
                row["source_topic_ids"] = tid
                row["source_topics"] = tag
                merged[key] = row

        done.add(tid)
        print(f"    +{len(rows)} rows, unique so far {len(merged)}")
        if args.checkpoint:
            save_checkpoint(args.checkpoint, merged, done)

    return list(merged.values())


def merge_source(row, tid, tag):
    ids = [x for x in row.get("source_topic_ids", "").split(" | ") if x]
    if tid in ids:
        return
    ids.append(tid)
    tags = [x for x in row.get("source_topics", "").split(" | ") if x]
    tags.append(tag)
    row["source_topic_ids"] = " | ".join(ids)
    row["source_topics"] = " | ".join(tags)


def save_checkpoint(path, merged, done):
    payload = {"done_topics": sorted(done), "rows": list(merged.values())}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)


def load_checkpoint(path):
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, ValueError):
        return {}, set()
    merged = {}
    for row in payload.get("rows") or []:
        merged[row.get("itemId") or (row.get("expression"), row.get("gse"))] = row
    return merged, set(payload.get("done_topics") or [])


def crawl(filters, query_string, sort, pause, max_pages, indent=""):
    session = requests.Session()
    rows = []
    seen = set()
    total = None
    page = 1

    while True:
        payload = fetch_page(session, filters, page, query_string, sort)
        if total is None:
            total = payload.get("count", 0)
            print(f"{indent}Total items reported by API: {total}")

        data = payload.get("data") or []
        if not data:
            print(f"{indent}Page {page}: empty, stopping.")
            break

        new = 0
        for item in data:
            key = item.get("itemId") or (item.get("expression"), item.get("gse"))
            if key in seen:
                continue
            seen.add(key)
            rows.append(flatten(item))
            new += 1

        print(f"{indent}Page {page}: {len(data)} items ({new} new)"
              f" - total collected {len(rows)}")

        # Stop once every reported item is in hand, or the page stopped adding anything.
        if total and len(rows) >= total:
            break
        if new == 0:
            print(f"{indent}  no new items on this page, stopping.")
            break
        if max_pages and page >= max_pages:
            print(f"{indent}  reached --max-pages {max_pages}, stopping.")
            break

        page += 1
        time.sleep(pause)

    return rows, total


def flatten(item):
    """Turn one API record into a flat dict of scalar cells."""
    audio = item.get("audioFiles") or {}
    region = item.get("region") or {}
    topic_groups = item.get("topics") or []

    level1, level2, full = [], [], []
    for group in topic_groups:
        path = [t.get("description", "") for t in group]
        full.append(" > ".join(p for p in path if p))
        for t in group:
            desc = t.get("description", "")
            if not desc:
                continue
            if t.get("level") == "1" and desc not in level1:
                level1.append(desc)
            elif t.get("level") == "2" and desc not in level2:
                level2.append(desc)

    return {
        "itemId": item.get("itemId", ""),
        "expression": item.get("expression", ""),
        "expression_bre": item.get("expression_bre", ""),
        "definition": item.get("definition", ""),
        "example": item.get("example", ""),
        "gse": item.get("gse", ""),
        "cefr": item.get("cefr", ""),
        "audience": item.get("audience", ""),
        "grammatical_categories": ", ".join(item.get("grammaticalCategories") or []),
        "topic_level1": " | ".join(level1),
        "topic_level2": " | ".join(level2),
        "topics_full": " | ".join(full),
        "collos": " | ".join(as_text(c) for c in (item.get("collos") or [])),
        "variants": " | ".join(as_text(v) for v in (item.get("variants") or [])),
        "thesaurus": as_text(item.get("thesaurus", "")),
        "audio_ame": audio.get("ame", ""),
        "audio_bre": audio.get("bre", ""),
        "region_label": region.get("label", ""),
        "region_note": region.get("note", ""),
        "region_variants": " | ".join(as_text(v) for v in (region.get("variants") or [])),
        "temporaryGse": item.get("temporaryGse", ""),
    }


def as_text(value):
    """Collos/variants/thesaurus are sometimes strings, sometimes small objects."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("expression", "value", "text", "description", "label"):
            if value.get(key):
                return str(value[key])
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return " / ".join(as_text(v) for v in value)
    return str(value)


def write_sheet(ws, columns, rows, widths):
    keys = [k for k, _ in columns]
    ws.append([label for _, label in columns])
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(vertical="center")
    ws.freeze_panes = "A2"

    for row in rows:
        ws.append([row.get(k, "") for k in keys])

    for idx, (_, label) in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = widths.get(label, 18)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{ws.max_row}"


def export(rows, path, topic_rows=None):
    wb = Workbook()
    ws = wb.active
    ws.title = "Vocabulary"

    widths = {
        "Definition": 55,
        "Example": 55,
        "Topics (full path)": 50,
        "Topic (Level 1)": 28,
        "Topic (Level 2)": 32,
        "Audio (AmE)": 40,
        "Audio (BrE)": 40,
        "Item ID": 38,
        "Source Topics": 45,
        "Source Topic IDs": 20,
        "Label": 45,
        "Parent Label": 40,
        "Root Label": 40,
        "Full Path": 70,
    }
    write_sheet(ws, COLUMNS, rows, widths)

    if topic_rows:
        write_sheet(wb.create_sheet("Topics"), TOPIC_COLUMNS, topic_rows, widths)

    wb.save(path)


def main():
    p = argparse.ArgumentParser(description="Crawl GSE vocabulary into Excel.")
    p.add_argument("--gse-from", default=10)
    p.add_argument("--gse-to", default=90)
    p.add_argument("--topics", nargs="*", default=["1"], help="topic ids, e.g. --topics 1 277")
    p.add_argument("--audiences", nargs="*", default=["YL"], help="e.g. YL AL PY")
    p.add_argument("--categories", nargs="*", default=[], help="grammatical categories")
    p.add_argument("--query", default="*")
    p.add_argument("--sort", default="gse")
    p.add_argument("--pause", type=float, default=0.4, help="seconds between pages")
    p.add_argument("--max-pages", type=int, default=0, help="0 = no limit")
    p.add_argument("--out", default="vocabulary.xlsx")
    p.add_argument("--json-out", default="", help="also dump raw flattened rows to JSON")
    p.add_argument("--all-topics", action="store_true",
                   help="crawl every level-1 topic from the topics API")
    p.add_argument("--only-audiences", nargs="*", default=[],
                   help="with --all-topics, restrict to these audiences (GL YL SSGL)")
    p.add_argument("--no-topics-sheet", action="store_true",
                   help="skip the Topics taxonomy sheet")
    p.add_argument("--checkpoint", default="crawl_checkpoint.json",
                   help="progress file written after each topic ('' to disable)")
    p.add_argument("--resume", action="store_true",
                   help="reuse --checkpoint and skip topics already crawled")
    args = p.parse_args()

    topic_rows = None
    tree = None
    if args.all_topics or not args.no_topics_sheet:
        try:
            tree = fetch_topics()
            topic_rows = flatten_topics(tree)
            print(f"Topic taxonomy: {len(tree)} level-1, {len(topic_rows)} nodes total")
        except Exception as err:  # noqa: BLE001 - taxonomy is optional for single crawls
            print(f"! could not fetch topics: {err}")
            if args.all_topics:
                return 1

    if args.all_topics:
        rows = crawl_all_topics(tree, args)
        total = None
    else:
        filters = build_filters(
            args.gse_from, args.gse_to, args.topics, args.audiences, args.categories
        )
        print(f"Filters: {json.dumps(filters, ensure_ascii=False)}")
        rows, total = crawl(filters, args.query, args.sort, args.pause, args.max_pages)

    if not rows:
        print("No data collected.")
        return 1

    export(rows, args.out, None if args.no_topics_sheet else topic_rows)
    print(f"Wrote {len(rows)} rows -> {args.out}")
    if total and len(rows) != total:
        print(f"WARNING: API reported {total} items but {len(rows)} were collected.")

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=2)
        print(f"Wrote raw rows -> {args.json_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
