# `dev inputs/` — what the development team handed over

Raw drops, kept exactly as received. Nothing here is edited; the pipeline reads the imported copy
under `input/`, never these files.

## Rohit — Langfuse trace exports

The two folder names are nearly identical and easy to confuse. This is which is which:

| Drop | Captured | Traces | Answer modes | Imported to |
|---|---|---|---|---|
| `Rohit/Rohit_Chatbot_langfuse_traces/chatbot_test_20260923_1617/` | 23 Sep 2026, 16:17 | 21 | detailed only | *(analysed, not retained)* |
| `Rohit/Langfuse_traces_rohit/chatbot_test_20260924_1521/` | 24 Sep 2026, 15:21 | 42 | brief and detailed | *(analysed, not retained)* |
| `Rohit/chatbot_test_20260925_1327/` | 25 Sep 2026, 13:27 | 42 | brief and comprehensive | *(analysed, not retained)* |
| `Rohit/chatbot_test_20260928_1604/` | 28 Sep 2026, 16:04 | 42 | brief and comprehensive | **`input/rohit-v1/`** |

The first three were imported and analysed but never scored, so they were removed from `input/`
rather than kept as dead versions. **These raw drops are the record** — re-importing any of them is
one command, so nothing is lost.

All four cover the same 21 questions. The 23 and 24 September drops carry
`exp=baseline-18sept-v1`; the 25 and 28 September drops carry
`exp=brief-detailed-keydetails-fix-25sep` and use retrieval `strategy=v4` with `max_results=50`,
against `hybrid` with 15 for the earlier two. Note that the 25 and 28 September runs share a tag but
behave differently, so the tag alone does not identify a build.

Each drop holds four files. Only one of them is usable as pipeline input:

| File | Use |
|---|---|
| `langfuse_traces.json` | **the import source** — the only file carrying full `sources` (the bot's retrieved chunks) |
| `responses_full.json` | same answers, but `sources_count` only — no chunk text, so no contexts |
| `responses.csv`, `langfuse_traces.csv` | flattened views, for reading by hand |

`langfuse_traces.json` is large (180 MB for the 24 Sep drop, 297 MB for the 25 Sep one) because it embeds each trace's full
`observations`. `scripts/tools/import_langfuse_traces.py` streams it and drops `observations` on the way
past, so it never has to fit in memory.

## Importing a new drop

```bash
python scripts/tools/import_langfuse_traces.py \
    --traces "dev inputs/<Name>/<folder>/<run dir>" \
    --input-version <name>-v<n> \
    --label "<Name> run <n> - <date>, exp=<tag>"
```

The answer mode is read off each trace (`trace_metadata.answer_mode`, then `detailed`, then the
`question_id` suffix); `--kind` only forces it for an export that states none. The label for the
long answer has already changed once - `detailed` on 23 and 24 Sep, `comprehensive` on 25 Sep - so
the importer matches a set of labels and **refuses to run on a label it does not recognise** rather
than guessing. If an import stops with "Unrecognised answer_mode", add the new spelling to
`BRIEF_LABELS` or `DETAILED_LABELS` in the script. `metadata.json` records which traces had their
mode stated and which were inferred. Questions are matched
to `tc_no` by text against the canonical ground truth, and anything that does not match is skipped
and listed — a paraphrased question would otherwise score against the wrong reference.

## Vikas — UAT API endpoint

| Drop | Received | What | Captured to |
|---|---|---|---|
| `Vikas/uat_api_curl_2026-10-26.txt` | 26 Oct 2026 | curl for the new UAT API, `chatbot-uat-api.nmc.org.in/nmc-service/v1/rag/stream`, no API key | **`input/vikas-v1/`** |

Not a trace export: an endpoint. We capture from it ourselves with
`scripts/tools/fetch_chatbot_responses.py`, which replays the UI's two calls (brief, then
"Get detailed answer"); the capture is named after Vikas because the build and the endpoint are his.
From this date the UAT endpoint replaces `devapi.myscheme.gov.in` in `.env`.

## Shiv

Empty. Placeholder from the 18 Sep folder setup.
