
import json
from pathlib import Path
from datetime import datetime


BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "captured_questions"
DATA_DIR.mkdir(exist_ok=True)


def extract_question(page):

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    page_data = page.evaluate("""() => {

        const visible = (el) => {
            const r = el.getBoundingClientRect();
            return r.width > 0 && r.height > 0;
        };

        return {
            title: document.title,
            url: location.href,
            body_text: document.body.innerText,

            headings: [...document.querySelectorAll(
                'h1,h2,h3,h4'
            )].filter(visible).map(el => el.innerText),

            tables: [...document.querySelectorAll('table')]
                .filter(visible).map(table =>
                    [...table.querySelectorAll('tr')].map(row =>
                        [...row.querySelectorAll('th,td')]
                            .map(cell => cell.innerText.trim())
                    )
                ),

            images: [...document.querySelectorAll('img')]
                .filter(visible).map(img => ({
                    alt: img.alt,
                    src: img.currentSrc || img.src,
                    width: img.naturalWidth,
                    height: img.naturalHeight
                })),

            svgs: [...document.querySelectorAll('svg')]
                .filter(visible).map(svg => ({
                    text: svg.textContent.trim(),
                    width: svg.getBoundingClientRect().width,
                    height: svg.getBoundingClientRect().height
                })),

            canvases: [...document.querySelectorAll('canvas')]
                .filter(visible).map(canvas => ({
                    width: canvas.width,
                    height: canvas.height
                }))
        };
    }""")

    json_file = DATA_DIR / f"question_{timestamp}.json"

    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(page_data, f, indent=4, ensure_ascii=False)

    screenshot_file = DATA_DIR / f"question_{timestamp}.png"

    page.screenshot(
        path=str(screenshot_file),
        full_page=True
    )

    html_file = DATA_DIR / f"question_{timestamp}.html"

    html_file.write_text(
        page.content(),
        encoding="utf-8"
    )

    print("\nQuestion extraction completed!")
    print("JSON:", json_file)
    print("Screenshot:", screenshot_file)
    print("HTML:", html_file)

    return json_file
