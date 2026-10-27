# NMC AI Chatbot — RAGAS Evaluation

Workspace for the RAGAS evaluation of the National Medical Commission (NMC) AI Chatbot.

## Folder map

| Folder | Contents |
|---|---|
| **1_Source_Sheets/** | The official NMC testing sheets (V3.1, V3.2, V3.3), the BRD, and the sample-question reference. These hold the approved queries + expected responses authored by NMC officials. **Source of truth — do not edit the query/expected columns.** |
| **2_Reports/** | Generated deliverables: the RAGAS Scores workbook, the Developer & Management report, and the evaluation dashboards. |
| **3_Evaluation_Harness/** | The RAGAS evaluation code (judge = Claude on AWS Bedrock, local FAISS retriever) and its artifacts, including the **golden dataset**. See its own `README.md` for the run steps. |
| **4_Corpus_Data/** | `nmc-chatbot-data/extracted-text/` — the 795 markdown files the retriever and the citation resolver read. |
| **.venv/** | Python environment for the harness. |

## The evaluation

- RAGAS harness on AWS Bedrock (Claude judge, Titan embeddings), retriever built locally.
- **faithfulness** is grounded against the chatbot's own cited source pages
  (148/155 cited pages resolve locally).
- A **golden dataset** of 32 corpus-grounded reference answers
  (`3_Evaluation_Harness/artifacts/golden_dataset.csv`) enables full-mode scoring
  on all five metrics — faithfulness, answer_relevancy, context_precision,
  context_recall and answer_correctness.

Run it: see [3_Evaluation_Harness/README.md](3_Evaluation_Harness/README.md).

> **Note:** `3_Evaluation_Harness/.env` holds live AWS credentials. It is
> gitignored — do not commit or share this folder without scrubbing it.
