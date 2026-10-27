# RAGAS Evaluation Harness — NMC AI Chatbot V3.3

Automated, quantitative evaluation of the chatbot's V3.3 responses using
[RAGAS](https://docs.ragas.io). The **judge LLM and the embeddings both run on
AWS Bedrock** (your enterprise credentials); the retriever is built **locally**
over the ingested document corpus, so no document text leaves your AWS account.

Queries and the chatbot's answers come **verbatim** from the V3.3 re-validation
workbook authored by NMC officials. The `ground_truth` reference answers are the
**golden dataset** — synthesised once from the corpus pages and stored in
`artifacts/golden_dataset.{csv,json}`.

> Paths are relative to the project layout: source sheets in `../1_Source_Sheets`,
> reports written to `../2_Reports`, corpus in `../4_Corpus_Data` (see `config.py`).

---

## One-time setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # then edit .env
```

In `.env` set:
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (and `AWS_SESSION_TOKEN` if you use SSO/temporary creds), `AWS_REGION`
- `BEDROCK_JUDGE_MODEL_ID` — the **exact** Claude model id / inference-profile id your enterprise enabled (Bedrock console → *Model access*)
- `BEDROCK_EMBED_MODEL_ID` — e.g. `amazon.titan-embed-text-v2:0`

> The model ids in `.env.example` are placeholders. Bedrock rejects ids that
> aren't enabled for your account/region, so confirm them first.

Verify connectivity before a full run:

```bash
python check_bedrock.py        # lists reachable profiles, pings judge + embeddings
```

---

## Workflow

```bash
# 1. Build the input from the V3.3 workbook (questions + the bot's answer, pulled
#    from the "Bot's Detailed Response" column; set RAGAS_RESPONSE_KIND=brief
#    to score the brief answer instead)
python prepare_dataset.py

# 2. Build the retriever index over the local corpus (ONE-TIME, ~10 min)
python build_index.py

# 3. Contexts = the bot's OWN cited source pages, parsed from each answer's
#    [Title](file.pdf)(Page N) citations and pulled from the corpus by page.
#    Rows with no resolvable citation fall back to top-k semantic retrieval.
python cited_contexts.py
#    If it reports "genuinely-missing docs", pull them into the corpus and re-run:
# python fetch_missing_pdfs.py && python cited_contexts.py

# 4. Build the GOLDEN DATASET (reference answers) — only needed once; the
#    committed artifacts/golden_dataset.csv already holds the current 32.
python build_golden_dataset.py

# 5. Merge the golden ground_truth into the contexts CSV
python apply_golden_dataset.py

# 6. Run RAGAS in full mode (all 5 metrics; judge = Claude on Bedrock)
RAGAS_MODE=full python run_ragas.py
```

`prepare_dataset.py` is safe to re-run — it preserves answers already pasted in.

Outputs:
- `artifacts/ragas_results.csv` — per-row scores
- `../2_Reports/National Medical Commission (NMC) – AI Chatbot Testing V 3.3 (RAGAS Scores).xlsx`
  — colour-coded **RAGAS Scores** sheet + a **Summary** sheet (mean per metric)

---

## What gets measured

`RAGAS_MODE=full` (with the golden dataset) scores every row on all five metrics:

| Metric | What it checks | Needs reference? |
|---|---|---|
| **faithfulness** | Is every claim in the answer grounded in the retrieved source chunks? (hallucination detector) | no |
| **answer_relevancy** | Does the answer actually address the question asked? | no |
| **context_precision** | Are the retrieved chunks relevant / ranked well? | yes |
| **context_recall** | Did retrieval surface everything the reference answer needs? | yes |
| **answer_correctness** | Factual + semantic agreement between the answer and the reference | yes |

Scores are 0–1 (higher = better). The output workbook colours each cell
green ≥ 0.8, amber ≥ 0.6, red < 0.6.

`RAGAS_MODE=reference_free` (the default) drops the three reference-based metrics
and scores only faithfulness, answer_relevancy and a reference-free context
precision. Use it if you rerun against rows that have **no** golden reference.

### Why a golden dataset was needed

The NMC "Expected Response" cells are terse citation *pointers*
("As per MSMER-2023…"), not full reference answers — so the reference-based
metrics collapse to ~0 against them and are invalid. `build_golden_dataset.py`
therefore synthesises a complete, corpus-grounded reference answer per query
(from the Expected-column document hints **plus** the bot's own citations), which
is what makes `context_recall` and `answer_correctness` meaningful.

`cited_contexts.py` separately grounds **faithfulness** against the *exact pages
the bot cited*, which is what NMC's defects are about (wrong document /
suspended clause / wrong date).

---

## How answers + contexts are obtained

The chatbot has no API that returns its retrieved chunks, so:
- **answers** are read from the V3.3 workbook (pasted in manually from the re-test), and
- **contexts** are reconstructed locally — from the bot's own citations where they
  resolve, otherwise from a FAISS retriever (`build_index.py`) over the same
  `nmc-chatbot-data/extracted-text` corpus the bot was built on.

If the bot later exposes its *own* retrieved sources, drop them into a `contexts`
column and skip step 3.

## Notes & caveats

- **Cost / throttling**: `run_ragas.py` caps Bedrock concurrency at 4 workers
  with retries. Lower `max_workers` in the script if you hit throttling.
- **Tuning retrieval**: `RAGAS_TOP_K`, `RAGAS_CHUNK_SIZE`, `RAGAS_CHUNK_OVERLAP`
  in `.env`. Re-run `build_index.py` after changing chunk settings.
- **Index rebuilds**: the embedding checkpoint has been removed, so rebuilding
  `artifacts/faiss_index/` means a full re-embed of the corpus against Bedrock
  (~10 min, billable). Keep the existing index unless chunk settings change.
- **Never commit `.env`** — it holds live AWS credentials. It is in `.gitignore`.

## Files

| File | Purpose |
|---|---|
| `config.py` | paths, model ids, Bedrock client factories |
| `check_bedrock.py` | pre-flight: are the judge + embedding models reachable? |
| `prepare_dataset.py` | V3.3 workbook → `artifacts/ragas_input.csv` |
| `build_index.py` | corpus → FAISS index (Bedrock embeddings) |
| `cited_contexts.py` | attach the bot's own cited pages as contexts |
| `fetch_missing_pdfs.py` | download + extract cited PDFs missing from the corpus |
| `build_golden_dataset.py` | synthesise the `ground_truth` reference answers |
| `apply_golden_dataset.py` | merge `ground_truth` into the contexts CSV |
| `run_ragas.py` | run metrics → results CSV + scores workbook |
| `requirements.txt` / `.env.example` | dependencies / config template |

## Artifacts

| File | Purpose |
|---|---|
| `artifacts/golden_dataset.csv` / `.json` | **the ground truth** — 32 reference answers |
| `artifacts/ragas_input.csv` | questions + the bot's answers |
| `artifacts/ragas_with_contexts.csv` | the above + contexts + applied `ground_truth` |
| `artifacts/ragas_results.csv` | per-row metric scores |
| `artifacts/faiss_index/` | the built retriever index |
