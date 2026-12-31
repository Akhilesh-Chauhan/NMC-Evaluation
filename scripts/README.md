# scripts/ — layout

Same shape as the DoE and MoSJE evaluations: the five pipeline steps in one folder, command-line
tools in another, the ground-truth tooling and the shared library beside them. Every script finds
`config.py` by walking up from its own location, so each can be run from anywhere:

    PY=.venv/bin/python

    pipeline/            the steps main.py runs, in order - universal, never input-specific
      prepare_dataset.py    1  validate the capture against the canonical ground truth -> artifacts/prepared_dataset.json
      run_ragas.py          2  faithfulness, answer_relevancy, context_precision/recall, answer_correctness
                               (--only-nan recovers timed-out rows; --only-tc re-scores named rows; both merge;
                               RAGAS_FULL_TIERS=A: every metric on tier A and the RAGAS_FULL_TC edge cases,
                               faithfulness alone on the rest)
      run_judge.py          3  NMC regulatory judge - five criteria on the brief AND the detailed answer + layering
                               (--tc re-judges named rows and merges; --samples N = median of N passes)
      score_and_status.py   4  RAGAS / brief / detailed composites side by side, never blended; tier and behaviour columns
      generate_report.py    5  reports/NMC_Chatbot_Evaluation_Report.{xlsx,html}

    tools/               command-line utilities around a round
      fetch_chatbot_responses.py   live capture over the RAG SSE API (brief + detailed) -> input/<version>/
      import_langfuse_traces.py    a developer's Langfuse export -> input/<version>/ (pairs brief/detailed per question)
      check_input_ready.py         the capture has every field Steps 1-5 read; flags rows whose metrics would be meaningless
      check_bedrock.py             judge model and embeddings reachable
      check_ragas_scope.py         RAGAS_FULL_TIERS end to end on a copy of a past run, offline (no Bedrock call)
      check_new_documents.py       run on every corpus drop: visibility, pagination, stem collisions, completeness
      export_queries_xlsx.py       the question set as a workbook for the client
      fetch_missing_pdfs.py        pull cited PDFs missing from the corpus
      watch_run.py                 live monitor of a run (wrapped by ../watch_run.sh)

    ground_truth/        building, checking and freezing the reference
      build_ground_truth.py        DRAFT references from corpus pages (output must be audited, never promoted blind)
      add_language_variants.py     Hindi / Hinglish variants of existing entries (tier J): draft with a number check, then --promote
      add_conversations.py         the tier-K chat windows (turns as data in the script): --dry-run, then --promote
      update_for_drop_2026-10-27.py  v3.9: the edits the 27 Oct 2026 corpus drop required, as data; --dry-run, then --apply
      add_nmc_testing_nov_2026.py  v3.10: TC-Q190 from the NMC testing team's November 2026 sheet, as data; --dry-run, then --apply
      validate_ground_truth.py     integrity gate: citations, pages, schema, CSV parity, register, ledger, --manifest
      audit_reference_tokens.py    every date, amount, clause and file number traced to a cited page
      freeze_ground_truth.py       validate, then write MANIFEST.json (hashes of the dataset and every cited corpus file)

    common/              shared library
      cited_contexts.py            corpus stem map, page loader for the four page-marker styles, citation resolution
      token_usage.py               tokens the evaluation spends on Bedrock -> artifacts/token_usage.json

    _archived/           the v1 harness, kept for the record

## The usual sequence

    $PY scripts/ground_truth/validate_ground_truth.py --manifest
    $PY scripts/tools/check_input_ready.py --input-version rohit-v1
    $PY scripts/tools/check_bedrock.py
    $PY main.py --input-version rohit-v1                 # writes logs/pipeline_rohit-v1.log as it goes
    ./watch_run.sh 30                                    # in a second terminal
    $PY main.py --compare <old_run> <new_run>

After a ground-truth change: `freeze_ground_truth.py --label vX.Y`, then re-prepare the affected
run and `run_ragas.py --only-tc ...` / `run_judge.py --tc ...` for the changed rows (see
FRAMEWORK_REFERENCE.md, "Running").
