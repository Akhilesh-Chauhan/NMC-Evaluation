# `input/` — captured chatbot runs

One directory per **capture** of the bot's answers. Each holds the same three things, so Steps 1–5
of the pipeline do not care where a capture came from:

```
chatbot_responses.json   the evaluation rows
metadata.json            what was captured, how, and against which ground truth
raw/<TC-Qn>.json         per-question cache
```

Select one with `INPUT_VERSION` in `.env`, or `python main.py --input-version <name>`.

## Naming

**Who produced the capture, then their run number.** A capture handed over by a developer is named
after them, so it is never mistaken for one we took ourselves.

| Directory | Who | When | Source | Answers | Questions |
|---|---|---|---|---|---|
| `v1` | us — live fetch | 2 Sep 2026 | `scripts/tools/fetch_chatbot_responses.py` against `devapi…/rag/stream` | detailed (UI two-call replay) | 32 |
| `rohit-v1` | Rohit (dev team) | 28 Sep 2026 | Langfuse export | brief + detailed | 21 |
| `vikas-v1` | Vikas (dev team) — endpoint; fetched by us | 26 Oct 2026 | `scripts/tools/fetch_chatbot_responses.py` against UAT `chatbot-uat-api.nmc.org.in/…/rag/stream` | brief + detailed (UI two-call replay) | 154 |
| `vikas-v2` | Vikas (dev team) — endpoint; fetched by us | 29 Oct 2026 | the same, on the multilingual build; Hindi rows with the Hindi toggle, conversation windows replayed whole | brief + detailed; one reply per conversation turn | 189 |

`v1` is ours, not a developer's, so the convention still holds. It is the 2 September live fetch
against ground truth v1 and is kept as a frozen baseline; nothing in `runs/` depends on it any
more, so it could be renamed, but there is no reason to.

The Rohit series was renumbered on 29 September. The drops of 23, 24 and 25 September were imported
and analysed but **never scored**, so they were removed rather than carried forward as dead
versions. Their raw exports are still in `dev inputs/Rohit/`, and any of them can be re-imported in
one command:

```bash
python scripts/tools/import_langfuse_traces.py \
    --traces "dev inputs/Rohit/chatbot_test_20260925_1327" \
    --input-version rohit-25sep --label "Rohit 25 Sep"
```

Developer drops live in `dev inputs/<name>/` — see the README there for which drop became which
directory.

## Reading across captures

- **Never blend a developer capture with ours.** They are different routes to the bot (see each
  directory's README) and produce answers of very different length.
- **Check the experiment tag and retrieval settings before comparing anything.** Each capture's
  `metadata.json` records `experiment_tags` and `retrieval_settings`. Across the four Rohit drops so
  far the retrieval strategy changed once (`hybrid`/15 results → `v4`/50) and the long-answer mode
  label changed once (`detailed` → `comprehensive`), while the experiment tag stayed the same across
  two runs that behaved quite differently. A tag is not a guarantee of a fixed build.
- **One run is one sample.** No two captures of the same 21 questions have ever produced an
  identical answer, and individual answers have moved by more than 3,000 characters between
  consecutive days. Any conclusion resting on a small score difference needs repeat runs behind it.

## Before running

```bash
python scripts/tools/check_input_ready.py --input-version <name>
```

Checks the row schema each pipeline step actually reads, the conditions that make a metric
meaningless rather than merely absent (thin retrieval, empty answers, one-sided captures), and the
configuration the run needs. Exits non-zero on a blocker.
