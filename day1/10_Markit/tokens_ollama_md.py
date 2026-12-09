import requests, pathlib
file="output/01-uruchamianie-kontenerow.md"
text = pathlib.Path(file).read_text()
r = requests.post("http://localhost:11434/api/generate",
                  json={"model": "llama3.2", "prompt": text + "\n\nPodsumuj w 1 zdaniu.", "stream": False}).json()
print("tokeny wejścia:", r["prompt_eval_count"], "| tokeny wyjścia:", r["eval_count"])
print(r["response"])
