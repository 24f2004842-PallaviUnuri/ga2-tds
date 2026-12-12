
import json
from pathlib import Path

from ai_solver import ask_ai


BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "captured_questions"


def analyze_question(json_file):

    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    prompt = f"""
You are a data science assistant.

Analyse this assessment page.

PAGE TITLE:
{data.get('title')}

PAGE TEXT:
{data.get('body_text', '')[:10000]}

HEADINGS:
{data.get('headings')}

TABLES:
{json.dumps(data.get('tables'), ensure_ascii=False)}

IMAGES:
{json.dumps(data.get('images'), ensure_ascii=False)}

SVG:
{json.dumps(data.get('svgs'), ensure_ascii=False)}

CANVAS:
{json.dumps(data.get('canvases'), ensure_ascii=False)}

Tasks:
1. Identify the actual question.
2. Explain its requirements.
3. Identify available data.
4. Suggest a solution approach.
5. Identify missing information.

Never invent missing values.
If no chart is available, say so.
"""

    print("\nSending question to local AI...\n")

    answer = ask_ai(prompt)

    output_file = DATA_DIR / "ai_analysis.txt"

    output_file.write_text(answer, encoding="utf-8")

    print(answer)
    print("\nAnalysis saved:", output_file)


if __name__ == "__main__":

    files = sorted(
        DATA_DIR.glob("question_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    if files:
        analyze_question(files[0])
    else:
        print("No question JSON found.")
