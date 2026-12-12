
def detect_chart_or_question(page, previous_text):

    current_text = page.locator("body").inner_text()

    # Check whether the chart is still unavailable
    unavailable = (
        "No chart currently available" in current_text
    )

    if unavailable:
        return False, current_text, "No chart available"

    # Check for a change in question content
    text_changed = current_text.strip() != previous_text.strip()

    # Look for large visual elements
    visuals = page.locator("canvas, svg, img")

    chart_found = False

    for i in range(visuals.count()):

        element = visuals.nth(i)

        if not element.is_visible():
            continue

        size = element.bounding_box()

        if size:
            width = size["width"]
            height = size["height"]

            if width >= 150 and height >= 100:
                chart_found = True
                break

    if chart_found:
        return True, current_text, "Large chart-like visual detected"

    if text_changed and len(current_text.strip()) > 100:
        return True, current_text, "Question content changed"

    return False, current_text, "Waiting for question"
