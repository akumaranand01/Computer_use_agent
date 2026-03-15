import asyncio
import json
import traceback
from typing import Any
from urllib.parse import quote

from openai import OpenAI
from playwright.async_api import async_playwright

client = OpenAI()


async def main(
    prompt: str = "Go to Bing.com, search for 'OpenAI news', and show the first 3 results.",
    max_steps: int = 3,
    model: str = "gpt-5.4",
):
    async with async_playwright() as p:

        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(viewport={"width": 1440, "height": 900})
        page = await context.new_page()

        conversation: list[dict[str, Any]] = [{"role": "user", "content": prompt}]
        py_output = []

        def log(*xs: Any):
            text = " ".join(str(x) for x in xs)
            py_output.append({"type": "input_text", "text": text[:2000]})

        def display(base64_image: str):
            py_output.append({"type": "input_image", "image_url": f"data:image/png;base64,{base64_image}"})

        runtime_globals = {
            "__builtins__": __builtins__,
            "asyncio": asyncio,
            "browser": browser,
            "context": context,
            "page": page,
            "log": log,
            "display": display,
            "quote": quote,
        }

        total_tokens_used = 0

        for step in range(max_steps):
            resp = client.responses.create(
                model=model,
                tools=[
                    {
                        "type": "function",
                        "name": "exec_py",
                        "description": "Execute provided interactive async Python in a persistent runtime context.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "code": {
                                    "type": "string",
                                    "description": (
                                        "Python code to execute. Write small snippets. "
                                        "State persists across tool calls via globals(). "
                                        "Use only these prebound objects/helpers: "
                                        "log(x), display(base64_png_string), browser, context, page, asyncio, quote. "
                                        "Do not call asyncio.run() or manage the event loop."
                                    ),
                                }
                            },
                            "required": ["code"],
                            "additionalProperties": False,
                        },
                    }
                ],
                input=conversation,
            )

            # accumulate tokens
            if hasattr(resp, "usage") and resp.usage:
                total_tokens_used += getattr(resp.usage, "total_tokens", 0)

            conversation.extend(resp.output)

            for item in resp.output:
                if getattr(item, "type", None) == "function_call" and item.name == "exec_py":
                    args = json.loads(item.arguments)
                    code = args.get("code", "")

                    # Replace asyncio.run() with await to avoid event loop errors
                    code = code.replace("asyncio.run(", "await ")

                    wrapped = "async def __exec():\n" + "".join(f"    {line}\n" for line in code.splitlines())

                    print("\n--- AI GENERATED CODE ---")
                    print(code)
                    print("-------------------------\n")

                    try:
                        exec(wrapped, runtime_globals)
                        await runtime_globals["__exec"]()
                    except Exception:
                        log(traceback.format_exc())

                    conversation.append(
                        {
                            "type": "function_call_output",
                            "call_id": item.call_id,
                            "output": py_output,
                        }
                    )

                    for out in py_output:
                        if out["type"] == "input_text":
                            print("PY LOG:", out["text"])
                        elif out["type"] == "input_image":
                            print("PY IMAGE: [base64 string omitted]")
                    py_output.clear()

                elif getattr(item, "type", None) == "message":
                    # Print normal text messages from model
                    print("\nMODEL:", item.content[0].text)

        # Wait 5 seconds before closing the browser
        await asyncio.sleep(5)
        await browser.close()

        print("\n=== TOTAL TOKENS USED ===")
        print(total_tokens_used)


if __name__ == "__main__":
    asyncio.run(main())