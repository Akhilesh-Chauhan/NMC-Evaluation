# Restore notes — 27 October 2026

This folder was deleted at 13:53 IST on 27 October 2026 by mistake (Claude ran an old test script
against the project folder; the script deleted it). It was rebuilt the same afternoon from Claude
Code's saved file versions, the session log of every edit and command since 25 August, the
`Gov AI/NMC Chatbot` folder it was originally copied from, and files the user supplied.

## Checked and exact

| What | Source | Check |
|---|---|---|
| `.env` | saved by the user from the open VS Code tab | original size, 2,267 bytes |
| `input/ground_truth/v3/ground_truth_dataset.json` | supplied by the user (copy also at the project root) | validator: 154 entries, 63,687 words, 1,105 citations, longest 799 — the v3.6 freeze figures |
| `config.py`, `main.py`, `.env.example`, `watch_run.sh`, `FRAMEWORK_REFERENCE.md`, `HANDOFF.md`, `CORPUS_GAPS.md`, `.gitignore` | log replay + saved versions | each is its original byte size |
| all scripts | log replay + saved versions | all compile; feature checklist passes |
| `input/regulatory_status_ledger.json` | log replay + the logged CBME entry | 68 facts, as recorded on 5 Oct |
| `input/vikas-v1/chatbot_responses.json`, `metadata.json` | run1's prepared dataset; metadata from the log | every statistic matches the original metadata |
| `runs/2026-10-27_vikas-v1_run1/artifacts/prepared_dataset.json` | an offline test run of 26 Oct | Step 1 now reproduces it byte for byte |
| `source_documents/extracted-text/` | the user's trashed copy of 7 Oct | 843 files, the final 23 Sep state |
| `input/source_sheets/`, most of `previous_testing/` | `Gov AI/NMC Chatbot` | byte-identical to the originals |
| `.venv` | copy of the Gov AI `.venv` + the 17 Sep python3.10 link fix | ragas 0.2.10, langchain 0.3.30, core 0.3.86, aws 0.2.35 |

`scripts/tools/check_input_ready.py --input-version vikas-v1` reports READY.

## Rebuilt, not byte-checked

- `input/ground_truth/v3/CHANGELOG.md`: v3.6 entry rebuilt from the logged code and figures; the
  three lines the log printed by number (168, 170, 502) match.
- `input/ground_truth/v3/ground_truth_dataset.csv`: regenerated from the JSON with the 5 Oct writer.
- `runs/2026-10-27_vikas-v1_run1/reports/`: regenerated; see that folder's README.
- `requirements.txt` carries one trailing newline more than the original (545 bytes, not 544).

## Not recovered

- `source_documents/NMC BoT Testing Sheet.xlsx`, the seat-calculator draft, `seat_calculator_testing/`,
  `previous_testing/Previous Manula Testing and Remarks.xlsx`
  (`source_documents/NMC BRD_v1.2_approved.docx` was supplied again by the user on 29 Oct)
- `dev inputs/Rohit/` trace exports, so `input/rohit-v1` and the September runs
- `dashboard.html` (Abhinav's), `NMC_Chatbot_Query_Set_v3.xlsx`
- `input/ground_truth/v3/MANIFEST.json`, `build_plan.json`, `client_claims_recheck_register.json`;
  the v1 and v2 ground-truth datasets
- `source_documents/whats_new/` (can be fetched again by `scripts/tools/fetch_missing_pdfs.py`)
- raw RAGAS and judge results of run1, `input/vikas-v1/raw/`, earlier runs, `logs/`

`artifacts/` at the project root is an empty folder the deleting script created; it is not part of the project.
