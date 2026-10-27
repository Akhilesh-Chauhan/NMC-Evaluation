# Run `2026-10-27_vikas-v1_run1` — rebuilt on 27 Oct 2026

The original run folder was deleted at 13:53 IST on 27 Oct 2026, by mistake: Claude ran an old test script
against the project folder, and the script deleted it. The scores below are the original run's; this folder
was rebuilt from what survived, and the report was regenerated from it.

| File | What it is |
|---|---|
| `reports/NMC_Chatbot_Evaluation_Report.html`, `.xlsx` | Regenerated with the 27 Oct report design and disagreement rule |
| `artifacts/combined_scores.csv` | The run's original scores (copy taken at 13:46), with the disagreement columns recomputed by the new rule |
| `artifacts/token_usage.json` | Exact, as the pipeline wrote it |
| `artifacts/reconstructed/prepared_dataset.json` | Answers, reference answers and retrieved passages recovered from the earlier HTML report; checked to render identically. TC-Q137's two answers are one trailing whitespace character short. For the brief call's separate retrieval only the count survived |
| `artifacts/reconstructed/judge_results.csv` | Judge scores from `combined_scores.csv`, the judge's written reasons from the earlier report. Per-call token columns not recovered |
| `run_config.json` | Only the values known for certain |

Not recovered: `ragas_results.csv` (the per-metric scores survive in `combined_scores.csv`), the original
`judge_results.csv` and `prepared_dataset.json` (fields the report does not show), and `run_log.txt`, whose content was:

```
Pipeline started: 2026-10-27T11:33:14
Step 1 (Prepare Dataset): OK (0.2s)
Step 2 (Run RAGAS Evaluation): OK (3957.5s)
Step 3 (Run Custom NMC Judge): OK (1651.7s)
Step 4 (Score & Status (side by side)): OK (0.5s)
Step 5 (Generate Report): OK (2.4s)
Pipeline completed: 2026-10-27T13:06:48
Total: 5614.2s
```

The pipeline code used (`config.py`, `scripts/common/token_usage.py`, `scripts/pipeline/score_and_status.py`,
`scripts/pipeline/generate_report.py`) was rebuilt from Claude Code's saved file versions plus the edits recorded
in the session log, and checked: all compile, `config.py` matches the original's size, `token_usage.py` matches its
logged content, and the disagreement self-check passes.
