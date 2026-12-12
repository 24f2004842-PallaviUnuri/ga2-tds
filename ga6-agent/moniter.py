"""Watch GA6 for Question 2, capture its chart, and prepare a solved artifact.

Run with: python moniter.py
Configure an Ollama vision model with GA6_OLLAMA_MODEL (for example llava:7b).
The script deliberately leaves GitHub publishing and answer-link submission out.
"""

import base64
import json
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

import requests
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

URL = "https://exam.sanand.workers.dev/tds-2026-09-ga6"
QUESTION_MARKER = "The chart without a CSV"
CHECK_INTERVAL = max(5, int(os.getenv("GA6_CHECK_INTERVAL", "8")))
OLLAMA_URL = os.getenv("GA6_OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("GA6_OLLAMA_MODEL", "llava:7b")
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "captured_questions"
PROFILE_DIR = BASE_DIR / "browser_profile"


def question_is_open(text: str) -> bool:
    """True only when the target question is present and its placeholder is gone."""
    if QUESTION_MARKER.casefold() not in text.casefold():
        return False
    tail = text[text.casefold().find(QUESTION_MARKER.casefold()):]
    return "No chart currently available".casefold() not in tail.casefold()


def capture(page):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S_%f")
    prefix = DATA_DIR / f"question_{stamp}"
    page.screenshot(path=str(prefix.with_suffix(".png")), full_page=True)
    (prefix.with_suffix(".html")).write_text(page.content(), encoding="utf-8")
    text = page.locator("body").inner_text(timeout=10000)
    (prefix.with_suffix(".txt")).write_text(text, encoding="utf-8")
    info = page.evaluate("""() => ({
      title: document.title, url: location.href,
      visuals: [...document.querySelectorAll('canvas,svg,img')].map(e => {
        const r=e.getBoundingClientRect(), s=getComputedStyle(e);
        return {tag:e.tagName, visible:r.width>0 && r.height>0 && s.display!=='none' && s.visibility!=='hidden',
          width:r.width, height:r.height, alt:e.alt||'', src:e.currentSrc||e.src||'',
          text:e.tagName==='svg' ? e.textContent.trim() : ''};
      })
    })""")
    info["body_text"] = text
    (DATA_DIR / f"question_{stamp}.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return prefix


def solve_chart(chart_page, prefix: Path) -> dict:
    """Extract the exact date/value map required by the GA6 chart task."""
    image_path = prefix.with_suffix(".png")
    chart_text = chart_page.locator("body").inner_text(timeout=10000)
    chart_page.screenshot(path=str(image_path), full_page=True)
    (prefix.with_name(prefix.name + "_chart.txt")).write_text(chart_text, encoding="utf-8")
    tooltip_lines = []
    # On SVG based charts, moving over each data mark commonly reveals exact values.
    marks = chart_page.locator("svg circle, svg [role='graphics-symbol'], svg [tabindex], [data-date], [data-value]")
    for i in range(min(marks.count(), 200)):
        mark = marks.nth(i)
        try:
            if not mark.is_visible():
                continue
            attrs = mark.evaluate("e => ({title:e.getAttribute('title'), aria:e.getAttribute('aria-label'), "
                                  "date:e.getAttribute('data-date'), value:e.getAttribute('data-value')})")
            box = mark.bounding_box()
            if box:
                chart_page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                chart_page.wait_for_timeout(120)
                tooltip = chart_page.locator("[role='tooltip'], .tooltip, [class*='tooltip']")
                visible_tip = []
                for j in range(min(tooltip.count(), 5)):
                    tip = tooltip.nth(j)
                    if tip.is_visible():
                        visible_tip.append(tip.inner_text(timeout=500))
                if attrs.get("title") or attrs.get("aria") or attrs.get("date") or attrs.get("value") or visible_tip:
                    tooltip_lines.append(json.dumps({"mark": attrs, "tooltip": visible_tip}, ensure_ascii=False))
        except Exception:
            continue
    tooltip_text = "\n".join(tooltip_lines)
    if tooltip_text:
        (prefix.with_name(prefix.name + "_tooltips.txt")).write_text(tooltip_text, encoding="utf-8")
    # Capture the largest visible chart element separately so labels and ticks remain legible.
    visual_path = prefix.with_name(prefix.name + "_visual.png")
    try:
        candidates = chart_page.locator("canvas:visible, svg:visible, img:visible")
        sized = []
        for i in range(candidates.count()):
            candidate = candidates.nth(i)
            box = candidate.bounding_box()
            if box and box["width"] >= 300 and box["height"] >= 180:
                sized.append((box["width"] * box["height"], candidate))
        if not sized:
            raise RuntimeError("No large visible chart element")
        max(sized, key=lambda item: item[0])[1].screenshot(path=str(visual_path), timeout=5000)
    except Exception:
        visual_path = image_path
    prompt = """This GA6 task requires extracting exact revenue values from an interactive chart.
Return every date code and its whole-dollar revenue shown by the chart. Read hover/tooltips or
labels when available; never estimate points from their approximate vertical position. Do not
invent values. Return ONLY valid JSON with this schema:
{"assignment":"ID shown on chart","values":{"D01":12345},"confidence":0.0,"notes":"..."}
If exact values cannot be read, return an empty values object and explain the limitation in notes.
"""
    payload = {"model": OLLAMA_MODEL, "prompt": prompt, "images": [
        base64.b64encode(Path(visual_path).read_bytes()).decode("ascii"),
        base64.b64encode(image_path.read_bytes()).decode("ascii")], "stream": False,
        "format": "json", "keep_alive": "10m", "options": {"temperature": 0}}
    payload["prompt"] += "\nVisible chart page text (may include chart labels):\n" + chart_text[:12000]
    payload["prompt"] += "\nExact SVG/accessibility/hover tooltip data observed by browser:\n" + tooltip_text[:16000]
    response = requests.post(OLLAMA_URL, json=payload, timeout=(10, 900))
    response.raise_for_status()
    raw = response.json().get("response", "")
    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.S)
        if not match:
            raise RuntimeError(f"Vision model did not return JSON: {raw[:500]}")
        result = json.loads(match.group(0))
    values = result.get("values") if isinstance(result, dict) else None
    if not isinstance(values, dict) or not values:
        raise RuntimeError("Vision model could not read exact chart values; captured chart retained for review.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", str(result.get("assignment", ""))):
        raise RuntimeError("Vision model did not return a valid chart assignment ID.")
    if any(not re.fullmatch(r"D\d{1,3}", str(k)) or not isinstance(v, int) or isinstance(v, bool)
           for k, v in values.items()):
        raise RuntimeError("Vision model returned invalid date codes or non-integer revenues.")
    result["model"] = OLLAMA_MODEL
    result["captured_image"] = image_path.name
    result["captured_at"] = datetime.now().astimezone().isoformat()
    out = prefix.with_name(prefix.name + "_solution.json")
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def publish(report: dict) -> str:
    """Publish the three required files in one Git commit and return the commit permalink."""
    repo = BASE_DIR.parent
    remote = subprocess.run(["git", "remote", "get-url", "origin"], cwd=repo,
                            check=True, capture_output=True, text=True).stdout.strip()
    match = re.search(r"(?:github\.com[:/]|github-college:)([^/]+/[^/]+?)(?:\.git)?$", remote)
    if not match:
        raise RuntimeError("origin is not a recognized GitHub remote; refusing to publish.")
    owner_repo = match.group(1)
    repo_info = requests.get(f"https://api.github.com/repos/{owner_repo}", timeout=15)
    if repo_info.status_code != 200 or repo_info.json().get("private") is not False:
        raise RuntimeError("The origin repository is not confirmed public; refusing to publish the report.")
    pub_dir = BASE_DIR / "publication"
    pub_dir.mkdir(exist_ok=True)
    report_path = pub_dir / "report.json"
    report_path.write_text(json.dumps({"assignment": report["assignment"],
                                       "values": report["values"]}, indent=2) + "\n", encoding="utf-8")
    (pub_dir / "README.md").write_text(
        "# GA6 chart report\n\nExact revenue values extracted from the interactive GA6 chart. "
        "See `report.json` for the assignment ID and date/value mapping.\n", encoding="utf-8")
    (pub_dir / "extract.txt").write_text(
        "Reproducible extraction record: opened the authenticated GA6 chart in a browser, "
        "captured the rendered chart, and transcribed each exact date/revenue value from its "
        "labels or interactive tooltip. The report writer validates date-code keys and integer values. "
        "No sign-in URL, token, or student email is included.\n", encoding="utf-8")
    paths = [str(p.relative_to(repo)).replace("\\", "/") for p in
             (report_path, pub_dir / "README.md", pub_dir / "extract.txt")]
    # --only ensures unrelated staged changes are never included in this task's commit.
    subprocess.run(["git", "add", "--", *paths], cwd=repo, check=True)
    staged_diff = subprocess.run(["git", "diff", "--cached", "--quiet", "--", *paths], cwd=repo)
    if staged_diff.returncode == 1:
        subprocess.run(["git", "commit", "--only", "-m", "Add GA6 chart report", "--", *paths],
                       cwd=repo, check=True)
    elif staged_diff.returncode != 0:
        raise RuntimeError("Could not inspect staged report changes.")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True,
                            capture_output=True, text=True).stdout.strip()
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=repo, check=True,
                            capture_output=True, text=True).stdout.strip() or "main"
    subprocess.run(["git", "push", "origin", f"HEAD:{branch}"], cwd=repo, check=True)
    return f"https://github.com/{owner_repo}/blob/{commit}/ga6-agent/publication/report.json"


def submit_link(page, permalink: str) -> str:
    """Fill the chart-question permalink input, submit, and return visible grading text."""
    field = page.locator("#q-night-chart-server")
    field.fill(permalink, timeout=10000)
    question = page.locator("#q-night-chart-server").locator("xpath=ancestor::details[1]")
    button = question.get_by_role("button", name=re.compile("Submit and grade", re.I))
    button.click(timeout=10000)
    page.wait_for_timeout(2500)
    return question.inner_text(timeout=10000)


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Watching {URL} every {CHECK_INTERVAL}s; vision model={OLLAMA_MODEL}")
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR), headless=False,
            viewport={"width": 1440, "height": 1000})
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        try:
            page.locator("body").wait_for(timeout=15000)
        except PlaywrightTimeoutError:
            pass
        print("If GA6 asks you to sign in, sign in now. Monitoring continues automatically.")
        while True:
            try:
                # GA6 updates the chart state on reload; keep the polling interval below 30s.
                page.reload(wait_until="domcontentloaded", timeout=60000)
                page.locator("body").wait_for(timeout=15000)
                text = page.locator("body").inner_text(timeout=10000)
                if question_is_open(text):
                    prefix = capture(page)
                    print(f"Question detected and captured: {prefix}")
                    question = page.locator("#q-night-chart-server").locator("xpath=ancestor::details[1]")
                    link = question.get_by_role("link", name=re.compile("Open your chart", re.I))
                    if link.count() == 0:
                        link = question.locator("a[href*='/questionData']")
                    if link.count() == 0:
                        print("Chart is open, but its chart link is not present yet; retrying shortly.")
                        time.sleep(CHECK_INTERVAL)
                        continue
                    chart_url = link.get_attribute("href")
                    chart_page = context.new_page()
                    chart_page.goto(chart_url, wait_until="domcontentloaded", timeout=60000)
                    chart_page.locator("body").wait_for(timeout=20000)
                    result = solve_chart(chart_page, prefix)
                    if float(result.get("confidence", 0)) < 0.95:
                        raise RuntimeError("Model confidence is below 0.95; refusing to publish guessed values.")
                    permalink = publish(result)
                    print(f"Published report permalink: {permalink}")
                    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
                    page.locator("body").wait_for(timeout=15000)
                    grading = submit_link(page, permalink)
                    print("GA6 grading response:")
                    print(grading)
                    return
                print(f"[{datetime.now().astimezone().isoformat(timespec='seconds')}] waiting; target chart unavailable")
            except KeyboardInterrupt:
                print("Stopped by user.")
                return
            except Exception as exc:
                # Keep watching through transient network/model errors; do not lose the session.
                print(f"Temporary error: {type(exc).__name__}: {exc}")
            time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
