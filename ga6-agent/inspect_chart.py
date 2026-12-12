
import json
from pathlib import Path
from datetime import datetime


def inspect_chart(page):
    """
    Inspect the current page for chart-related elements.
    """

    result = page.evaluate("""() => {
        const visible = (el) => {
            const r = el.getBoundingClientRect();
            const s = getComputedStyle(el);
            return r.width > 0 && r.height > 0 &&
                   s.display !== 'none' &&
                   s.visibility !== 'hidden';
        };

        const elements = [
            ...document.querySelectorAll(
                'canvas, svg, img, table, iframe'
            )
        ];

        return {
            title: document.title,
            url: location.href,
            bodyText: document.body.innerText,

            elements: elements
                .filter(visible)
                .map(el => {
                    const r = el.getBoundingClientRect();

                    return {
                        tag: el.tagName,
                        width: r.width,
                        height: r.height,
                        text: el.innerText || '',
                        alt: el.alt || '',
                        src: el.src || '',
                        svg: el.tagName === 'svg'
                            ? el.outerHTML
                            : null
                    };
                })
        };
    }""")

    output_dir = Path(__file__).parent / "captured_questions"
    output_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"inspection_{timestamp}.json"

    output_file.write_text(
        json.dumps(result, indent=4),
        encoding="utf-8"
    )

    print("Inspection saved:", output_file)
    print("Detected elements:", len(result["elements"]))

    for element in result["elements"]:
        print(
            element["tag"],
            element["width"],
            "x",
            element["height"]
        )

    return result


if __name__ == "__main__":
    print("Import this function into test_capture.py")
