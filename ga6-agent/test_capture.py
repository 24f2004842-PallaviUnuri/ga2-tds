from inspect_chart import inspect_chart
from playwright.sync_api import sync_playwright

from extractor import extract_question
from analyze_capture import analyze_question

from pathlib import Path


BASE_DIR = Path(__file__).parent
PROFILE_DIR = BASE_DIR / "browser_profile"

URL = "https://exam.sanand.workers.dev/tds-2026-09-ga6"


def main():

    with sync_playwright() as p:

        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False
        )

        page = (
            browser.pages[0]
            if browser.pages
            else browser.new_page()
        )

        page.goto(URL, wait_until="domcontentloaded")

        input("Check GA6, then press ENTER...")

        json_file = extract_question(page)
        print("\nInspecting chart elements...")
        inspection = inspect_chart(page)

        analyze_question(json_file)

        browser.close()


if __name__ == "__main__":
    main()
