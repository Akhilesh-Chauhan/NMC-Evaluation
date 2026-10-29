# Does the fetcher's conversation replay match a real chat window? (29 Oct 2026)

Playwright (`ui_conversation.py`) opened chatbot-uat.nmc.org.in headlessly, clicked the "Chat with
NMC Saarthi Assistant" launcher and typed two of the tier-K conversations into the widget as a user
would - C1 (NExT, three turns) and C5 (RTI, three turns, the "Response language" control switched to
Hindi before the last turn) - recording every request body the page POSTed to `/rag/stream` and
every reply it streamed back (`capture.json`, screenshots `C1.png`, `C5.png`).

`compare.py` then rebuilt, for every turn after the first, the body the fetcher
(`scripts/tools/fetch_chatbot_responses.py`, `one_window`) would send given the UI's own earlier
turns and replies, and compared it field by field with what the page actually sent.

Result: all six requests identical - `query`, `max_results`, `language` and the whole `messages`
thread (user text trimmed; assistant text with blank lines before list lines collapsed and `%20` in
link URLs, as the UI stores it). The thread starts empty, grows by two messages a turn, and the
toggle sets `language` per turn (`hi` on C5's third turn). So a window captured by the fetcher is
what the server would have received from the same conversation in the UI.

Rerun: `python3.10 ui_conversation.py <out dir>` (needs the Playwright package and its Chromium),
then `.venv/bin/python compare.py <out dir>/capture.json`.
