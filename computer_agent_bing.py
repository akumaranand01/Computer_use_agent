import base64
import time
from openai import OpenAI
from playwright.sync_api import sync_playwright

client = OpenAI()


def screenshot_base64(page):
    img = page.screenshot()
    return base64.b64encode(img).decode()


def search_completed(page, start_url):
    return page.url != start_url


def execute_action(page, action):

    action_type = action.get("type")

    if action_type == "click":
        x = action["x"]
        y = action["y"]
        print(f"Clicking at {x},{y}")
        page.mouse.click(x, y)

    elif action_type == "type":
        text = action["text"]
        print(f"Typing: {text}")
        page.keyboard.type(text, delay=50)

    elif action_type == "keypress":

        key_map = {
            "ENTER": "Enter",
            "RETURN": "Enter",
            "ESC": "Escape",
            "ESCAPE": "Escape",
            "TAB": "Tab",
            "SPACE": "Space",
            "BACKSPACE": "Backspace"
        }

        keys = action.get("keys", [])

        for key in keys:
            playwright_key = key_map.get(key.upper(), key)
            print(f"Pressing key: {playwright_key}")
            page.keyboard.press(playwright_key)
            if playwright_key == "Enter":
                with page.expect_navigation(timeout=5000):
                    page.keyboard.press(playwright_key)
        else:
            page.keyboard.press(playwright_key)

        time.sleep(2)

    else:
        print("Unknown action:", action)


instruction = """
You control a browser.

Goal:
Search for 'OpenAI news' on Bing.

Steps:
1. Click the search bar
2. Type OpenAI news
3. Press Enter

Use computer actions: click, type, keypress.
"""


with sync_playwright() as p:

    browser = p.chromium.launch(headless=False)
    page = browser.new_page()

    page.goto("https://www.bing.com")

    # store initial URL
    start_url = page.url

    response = client.responses.create(
        model="gpt-5.4",
        tools=[{"type": "computer"}],
        input=instruction
    )

    for step in range(20):

        print(f"\n--- Step {step} ---")

        # STOP CONDITION (no selectors)
        if search_completed(page, start_url):
            print("Search detected via URL change. Stopping agent.")
            break

        computer_calls = [
            item for item in response.output
            if item.type == "computer_call"
        ]

        if not computer_calls:
            print("No more actions.")
            break

        call = computer_calls[0]
        print("Model output:", call)

        for act in call.actions:

            if act.type == "screenshot":

                print("Model requested screenshot")

                img = screenshot_base64(page)

                response = client.responses.create(
                    model="gpt-5.4",
                    previous_response_id=response.id,
                    tools=[{"type": "computer"}],
                    input=[{
                        "type": "computer_call_output",
                        "call_id": call.call_id,
                        "output": {
                            "type": "computer_screenshot",
                            "image_url": f"data:image/png;base64,{img}"
                        }
                    }]
                )

            elif act.type in ["click", "type", "keypress"]:

                execute_action(page, act.__dict__)
                time.sleep(2)