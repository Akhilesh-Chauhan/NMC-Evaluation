"""Does the fetcher build each turn's request exactly as the UI did? For every turn after the first,
rebuild the body the fetcher would send from the UI's own earlier turns and replies, and compare it
field by field with the body the page actually POSTed."""
import sys, json
sys.path.insert(0, "/home/user/NeGD/Ragas Evaluation/NMC Chatbot")
import config
from scripts.tools import fetch_chatbot_responses as F
cap = json.load(open(sys.argv[1], encoding="utf-8"))
all_ok = True
for wid, turns in cap.items():
    print(f"=== window {wid}")
    history = []
    for t in turns:
        lang = F.API_LANGUAGE.get(t["language"], config.CHATBOT_LANGUAGE)
        expected = F.build_payload(t["typed"], history, lang)
        actual = t["request_body"]
        diffs = [k for k in ("query", "max_results", "language", "messages") if expected.get(k) != actual.get(k)]
        ok = not diffs and set(actual) == set(expected)
        all_ok &= ok
        print(f"  turn {t['turn']}: UI sent {len(actual['messages'])} message(s), language={actual['language']!r}, "
              f"HTTP {t['status']}, reply {len(t['reply'])} chars in {t['seconds']}s -> fetcher body {'IDENTICAL' if ok else 'DIFFERS: ' + str(diffs or sorted(set(actual) ^ set(expected)))}")
        if diffs:
            for k in diffs:
                if k == "messages":
                    for i, (e, a) in enumerate(zip(expected["messages"], actual["messages"])):
                        if e != a:
                            print(f"      message {i} ({a.get('role')}): expected {e['content'][:160]!r}\n                                 actual   {a['content'][:160]!r}")
                else:
                    print(f"      {k}: expected {expected[k]!r} actual {actual[k]!r}")
        history += [{"role": "user", "content": t["typed"].strip()}, {"role": "assistant", "content": F.as_ui_thread_text(t["reply"])}]
    print()
print("RESULT:", "every request the UI made is byte-for-byte what the fetcher builds" if all_ok else "differences found")
