import requests
import pymupdf 
file="01-uruchamianie-kontenerow.pdf"

with pymupdf.open(file) as doc:
    text = "\n".join(page.get_text() for page in doc)

r = requests.post("http://localhost:11434/api/generate",
                  json={"model": "llama3.2", "prompt": text + "\n\nPodsumuj w 1 zdaniu.", "stream": False}).json()
print("tokeny wejścia:", r["prompt_eval_count"], "| tokeny wyjścia:", r["eval_count"])
print(r["response"])
