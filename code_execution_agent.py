from openai import OpenAI

client = OpenAI()

prompt = """
Write Python code that prints numbers from 1 to 5.
"""

# Ask the LLM to generate code
response = client.responses.create(
    model="gpt-5-mini",
    input=prompt
)

# Extract the code from the model output
# Here, we assume the model returns a code block like ```python ... ```
generated_text = response.output_text

# Simple extraction: take text between ```python and ```
import re
match = re.search(r"```python(.*?)```", generated_text, re.DOTALL)
code = match.group(1).strip() if match else generated_text

print("Generated code:\n", code)

# ⚠️ Execute locally
print("\n--- Output ---")
exec(code)  # Runs code in your local Python environment