
import time
from pathlib import Path
from datetime import datetime

from playwright.sync_api import sync_playwright
from detector import detect_chart_or_question

URL = "https://exam.sanand.workers.dev/tds-2026-09-ga6"

CHECK_INTERVAL = 30

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "captured_questions"
DATA_DIR.mkdir(exist_ok=True)

PROFILE_DIR = BASE_DIR / "browser_profile"


def capture_page(page):

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    page.screenshot(
        path=str(DATA_DIR / f"question_{timestamp}.png"),
        full_page=True
    )

    (DATA_DIR / f"question_{timestamp}.html").write_text(
        page.content(),
        encoding="utf-8"
    )

    (DATA_DIR / f"question_{timestamp}.txt").write_text(
        page.locator("body").inner_text(),
        encoding="utf-8"
    )

    print("\nQuestion captured successfully!")


def main():

    with sync_playwright() as p:

        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={"width": 1366, "height": 900}
        )

        page = browser.pages[0] if browser.pages else browser.new_page()

        print("Opening GA6...")

        page.goto(URL, wait_until="domcontentloaded")

        input("Log in if required, then press ENTER here...")

        previous_text = page.locator("body").inner_text()

        print("\nVersion 2 detector started.")

        while True:

            try:

                page.reload(
                    wait_until="domcontentloaded",
                    timeout=60000
                )

                time.sleep(3)

                found, current_text, reason = (
                    detect_chart_or_question(
                        page,
                        previous_text
                    )
                )

                now = datetime.now().strftime("%H:%M:%S")

                print(f"[{now}] {reason}")

                if found:

                    print("\nPotential question detected!")

                    capture_page(page)

                    print("Review the captured files before solving.")

                    break

                previous_text = current_text

            except Exception as error:

                print("Error:", error)

            time.sleep(CHECK_INTERVAL)

        browser.close()


if __name__ == "__main__":
    main()
