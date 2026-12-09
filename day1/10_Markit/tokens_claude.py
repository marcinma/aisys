import anthropic, pathlib, os
file="01-uruchamianie-kontenerow.pdf"
client = anthropic.Anthropic()
model = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
text = pathlib.Path(file).read_text()
count = client.messages.count_tokens(model=model, messages=[{"role": "user", "content": text}])
print("tokeny wejścia (Claude):", count.input_tokens)
