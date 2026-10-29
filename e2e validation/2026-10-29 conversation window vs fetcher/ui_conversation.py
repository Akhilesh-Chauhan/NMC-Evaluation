"""Drive the UAT chatbot UI through two conversations and record exactly what it sends and receives.
Writes <out>/capture.json: per window, per turn: the request body the page POSTed to /rag/stream,
the reply text streamed back (content events, 'None' dropped, as the UI accumulates it), and timings."""
import sys, json, time
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
URL = "https://chatbot-uat.nmc.org.in/"
WINDOWS = {
    "C1": [("en", "I'm a final-year MBBS student. Does NExT apply to me?"),
           ("en", "When was it deferred?"),
           ("en", "Once it does start, who will have to take it, and how is it structured?")],
    "C5": [("en", "How much does it cost to file an RTI application with NMC?"),
           ("en", "How long do they have to reply?"),
           ("hi", "और अगर मैं गरीबी रेखा से नीचे हूँ तो क्या कोई शुल्क देना होगा?")],
}

def sse_reply(body: bytes) -> str:
    n = ""
    for line in body.decode("utf-8", "replace").split("\n"):
        if line.startswith("data: "):
            s = line[6:].strip()
            if s and s != "[DONE]":
                try:
                    ev = json.loads(s)
                except json.JSONDecodeError:
                    continue
                if ev.get("type") == "content" and ev.get("content") and ev["content"] != "None":
                    n += ev["content"]
    return n

capture = {}
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for wid, turns in WINDOWS.items():
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-IN")
        page = ctx.new_page()
        bodies = []
        page.on("request", lambda r: bodies.append({"t": time.time(), "url": r.url, "post": r.post_data})
                if r.method == "POST" and "rag/stream" in r.url else None)
        page.goto(URL, wait_until="networkidle", timeout=90000)
        page.locator('[title="Chat with NMC Saarthi Assistant"]').first.click()   # the chat is a widget behind a launcher
        ta = page.locator('input[placeholder="Ask your query here…"]').first
        ta.wait_for(timeout=60000)
        toggle = page.locator('[title="Response language"]').first
        print(f"[{wid}] page ready; placeholder={ta.get_attribute('placeholder')!r}; toggle={toggle.get_attribute('aria-label')!r}", flush=True)
        capture[wid] = []
        for i, (lang, text) in enumerate(turns, 1):
            if lang == "hi":
                toggle.click()
                page.locator('[role="option"]', has_text="Hindi").first.click()
                page.wait_for_timeout(500)
                print(f"[{wid}] toggle now: {toggle.get_attribute('aria-label')!r}", flush=True)
            ta.fill(text)
            t0 = time.time()
            with page.expect_response(lambda r: "rag/stream" in r.url and r.request.method == "POST", timeout=240000) as ri:
                ta.press("Enter")
            resp = ri.value
            body = resp.body()                      # resolves when the stream has finished
            reply = sse_reply(body)
            page.wait_for_function("() => { const i = document.querySelector('input[placeholder]'); return i && !i.disabled; }", timeout=120000)
            req = next(b for b in reversed(bodies) if b["post"])
            capture[wid].append({"turn": i, "language": lang, "typed": text, "request_body": json.loads(req["post"]),
                                 "reply": reply, "status": resp.status, "seconds": round(time.time() - t0, 1)})
            print(f"[{wid}] turn {i}: HTTP {resp.status}, reply {len(reply)} chars in {time.time() - t0:.0f}s; "
                  f"messages sent: {len(json.loads(req['post'])['messages'])}, language={json.loads(req['post'])['language']}", flush=True)
        page.screenshot(path=str(OUT / f"{wid}.png"), full_page=True)
        ctx.close()
    browser.close()
json.dump(capture, open(OUT / "capture.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print("saved", OUT / "capture.json")
