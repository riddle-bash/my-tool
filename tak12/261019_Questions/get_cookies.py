"""Open the TAK12 site in a browser, wait for the user to sign in,
and save the active cookies for later use by fetch_questions.py.

Usage:
    python get_cookies.py
    python get_cookies.py --url https://school.tak12.com --output cookies.txt --headless
"""

from __future__ import annotations

import argparse
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError as exc:  # pragma: no cover - runtime dependency guard
    raise SystemExit(
        "Playwright is not installed. Run:\n"
        "  python -m pip install playwright\n"
        "  python -m playwright install chromium"
    ) from exc


def save_cookies(cookies: list[dict[str, object]], output_path: Path) -> None:
    cookie_pairs: list[str] = []
    seen: set[str] = set()

    for cookie in cookies:
        name = str(cookie.get("name", "")).strip()
        value = str(cookie.get("value", "")).strip()
        if not name:
            continue
        if name in seen:
            continue
        seen.add(name)
        cookie_pairs.append(f"{name}={value}")

    if not cookie_pairs:
        raise RuntimeError("No cookies were found for the current browser session.")

    output_path.write_text("; ".join(cookie_pairs), encoding="utf-8")
    print(f"Saved {len(cookie_pairs)} cookies to: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Open TAK12 and save current browser cookies")
    parser.add_argument("--url", default="https://school.tak12.com", help="The page to open")
    parser.add_argument("--output", default="cookies.txt", help="Cookie output file")
    parser.add_argument("--headless", action="store_true", help="Open browser headless (not recommended for login)")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    output_path = (script_dir / args.output).resolve() if not Path(args.output).is_absolute() else Path(args.output)

    print(f"Opening {args.url} in a browser...")
    print("Please sign in to TAK12 in the browser window.")
    print("When login is complete, the script will save the current cookies automatically.")

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=args.headless)
        except Exception as exc:
            raise SystemExit(
                "Chromium for Playwright is not installed. Run:\n"
                "  python -m pip install playwright\n"
                "  python -m playwright install chromium\n\n"
                f"Original error: {exc}"
            ) from exc

        context = browser.new_context(viewport={"width": 1440, "height": 1200})
        page = context.new_page()

        page.goto(args.url, wait_until="domcontentloaded")
        page.wait_for_load_state("networkidle")

        while True:
            current_url = page.url.lower()
            if "school.tak12.com" in current_url and "login" not in current_url and "auth" not in current_url:
                break

            if page.is_closed():
                raise RuntimeError("Browser window closed before login completed.")

            try:
                page.wait_for_timeout(2000)
            except Exception:
                pass

        cookies = context.cookies()
        save_cookies(cookies, output_path)
        browser.close()


if __name__ == "__main__":
    main()
