
import requests

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5:1.5b"


def ask_ai(question):

    payload = {
        "model": MODEL,
        "prompt": question,
        "stream": False,
        "keep_alive": "5m",
        "options": {
            "temperature": 0.1,
            "num_ctx": 2048,
            "num_predict": 400,
            "num_thread": 4
        }
    }

    try:
        print("Waiting for local AI...")

        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=600
        )

        response.raise_for_status()

        return response.json()["response"]

    except requests.exceptions.Timeout:
        return "AI timed out. Try a smaller prompt."

    except requests.exceptions.RequestException as error:
        return f"AI connection error: {error}"


if __name__ == "__main__":

    question = """
    Explain how to analyse a CSV using Python pandas.
    Give three short steps and a small code example.
    """

    print(ask_ai(question))
