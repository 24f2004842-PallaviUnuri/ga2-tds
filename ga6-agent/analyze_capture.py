
import json
from pathlib import Path

from ai_solver import ask_ai


BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "captured_questions"


def analyze_question(json_file):

    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    page_text = data.get("body_text", "")

    # Focus only on Question 2
    question_marker = "The chart without a CSV"

    if question_marker not in page_text:
        print("Chart question not found in captured page.")
        return

    question_text = page_text.split(question_marker, 1)[1]

    # Check whether chart is available
    if "No chart currently available" in question_text:

        print("\nQuestion 2 is visible, but the chart is unavailable.")
        print("The agent should continue monitoring.")
        return

    # Collect chart information
    chart_data = {
        "tables": data.get("tables", []),
        "images": data.get("images", []),
        "svgs": data.get("svgs", []),
        "canvases": data.get("canvases", [])
    }

    prompt = f"""
You are a data science assistant.

Analyse ONLY Question 2: The chart without a CSV.

QUESTION TEXT:
{question_text[:5000]}

CHART INFORMATION:
{json.dumps(chart_data, ensure_ascii=False)[:5000]}

Your tasks:

1. Identify the exact question.
2. Identify what information the chart provides.
3. Identify the data needed to solve it.
4. Explain the mathematical or statistical approach.
5. Suggest Python code for calculations.
6. Identify any missing information.

IMPORTANT:
- Do not analyse Question 1.
- Never invent chart values.
- Never assume missing data.
- If the chart is not captured, explain what needs to be extracted.
- Do not claim that the question is solved without sufficient data.
"""

    print("\nSending Question 2 to local AI...\n")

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
