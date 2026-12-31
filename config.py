"""Central configuration for the NMC Chatbot RAGAS evaluation pipeline."""

import os
import json
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

# --- Project root ---
PROJECT_ROOT = Path(__file__).parent

# --- AWS / Bedrock ---
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION = os.getenv("AWS_REGION", "ap-south-2")
BEDROCK_JUDGE_MODEL_ID = os.getenv("BEDROCK_JUDGE_MODEL_ID", "")
BEDROCK_EMBED_MODEL_ID = os.getenv("BEDROCK_EMBED_MODEL_ID", "amazon.titan-embed-text-v2:0")

# --- Versioning ---
INPUT_VERSION = os.getenv("INPUT_VERSION", "v1")
GROUND_TRUTH_VERSION = os.getenv("GROUND_TRUTH_VERSION", "v3")
CHATBOT_VERSION = os.getenv("CHATBOT_VERSION", "NMC Bot V3.3")
TESTER_NAME = os.getenv("TESTER_NAME", "")

# --- Evaluation settings ---
# 'full' uses the reference-based metrics too. That is only valid because the ground truth in
# input/ground_truth/v1 holds complete synthesized answers; the original NMC "Expected Response"
# cells were terse citation pointers, against which the reference metrics collapse to ~0.
RAGAS_MODE = os.getenv("RAGAS_MODE", "full")
EVAL_FRAMEWORKS = [f.strip() for f in os.getenv("EVAL_FRAMEWORKS", "ragas,judge").split(",")]
# Tiers RAGAS scores on every metric; the other answer rows get faithfulness alone and no RAGAS
# composite (30 Dec 2026: the 2 Jan keys carry USD 450, and context_precision - one call per
# retrieved chunk - is ~4 in 5 RAGAS calls). Empty, the default, scores every tier on every metric.
RAGAS_FULL_TIERS = [t.strip().upper() for t in os.getenv("RAGAS_FULL_TIERS", "").split(",") if t.strip()]
# Edge cases scored on every metric whatever their tier, when RAGAS_FULL_TIERS leaves the tier out:
# where an edge case fails, faithfulness alone reads fine and only context recall shows retrieval
# missed the current material (30 Oct 2026 run). The reported issues outside tier A (TC-Q93, Q110,
# Q113, Q177; TC-Q139 is a decline and never goes to RAGAS), the other answers the judge failed
# outside tier A that day (TC-Q57, Q76, Q78, Q105, Q161) and the weakest answer in tiers F, G and I
# (TC-Q120, Q134, Q150). RAGAS_FULL_TC="" names none.
RAGAS_FULL_TC = [t.strip().upper() for t in os.getenv(
    "RAGAS_FULL_TC", "TC-Q57,TC-Q76,TC-Q78,TC-Q93,TC-Q105,TC-Q110,TC-Q113,TC-Q120,TC-Q134,TC-Q150,TC-Q161,TC-Q177"
).split(",") if t.strip()]

# A metric that comes back NaN is a failed judge call, not a score. Rows with any NaN metric are
# re-run this many times (only those rows) before the run is accepted.
RAGAS_NAN_RETRIES = max(0, int(os.getenv("RAGAS_NAN_RETRIES", "2")))
# Per-job timeout for a RAGAS metric call, in seconds. Faithfulness on a 1,000-word answer over
# 25k characters of context generates one verdict per atomic statement and runs well past the
# library default; every NaN in the 30 Sep 2026 run was a TimeoutError at 400s, not throttling.
RAGAS_TIMEOUT = int(os.getenv("RAGAS_TIMEOUT", "1500"))

# RAGAS concurrency (its RunConfig.max_workers). Controls only how many Bedrock calls are in
# flight, never what is sent: every metric is computed per-sample at temperature 0, so lowering
# this cannot change a score - it trades wall-clock for a lower chance of throttling, and
# throttling is what produces NaN metrics.
RAGAS_MAX_WORKERS = max(1, int(os.getenv("RAGAS_MAX_WORKERS", "4")))

# Max output tokens per LLM call. Faithfulness emits one {statement, reason, verdict} object per
# atomic claim, so a long answer can overrun a small ceiling and get cut mid-JSON (which RAGAS
# retries cannot recover, because the truncation is deterministic). Ceiling only - costs nothing
# unless actually generated. Models that always think (Opus 5.5) spend part of it on hidden
# thinking, hence 32000 rather than 16384 (raised 27 Oct 2026).
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "32000"))

# Seconds the Bedrock client waits for a reply. boto's default is 60, and a non-streaming call sends
# nothing until it is finished: on 27 Oct, Opus 5.5 RAGAS calls ran 50-120 s, so every call past 60 s
# was cut off and silently re-sent - billed each time, never completed. Keep it under RAGAS_TIMEOUT.
BEDROCK_READ_TIMEOUT = int(os.getenv("BEDROCK_READ_TIMEOUT", "900"))

# --- Chatbot API (scripts/tools/fetch_chatbot_responses.py) ---
# The RAG streaming endpoint. Each request is self-contained: conversation state is passed in
# the `messages` array, so there is no session id and no cross-query leakage to guard against.
CHATBOT_API_URL = os.getenv("CHATBOT_API_URL", "")
CHATBOT_API_KEY = os.getenv("CHATBOT_API_KEY", "")
CHATBOT_ORIGIN = os.getenv("CHATBOT_ORIGIN", "https://nmc.myscheme.in")
CHATBOT_REFERER = os.getenv("CHATBOT_REFERER", "https://nmc.myscheme.in/")
CHATBOT_EXTRA_HEADERS = os.getenv("CHATBOT_EXTRA_HEADERS", "")   # '{"X-Custom": "..."}'
CHATBOT_LANGUAGE = os.getenv("CHATBOT_LANGUAGE", "en")
CHATBOT_MAX_RESULTS = int(os.getenv("CHATBOT_MAX_RESULTS", "5"))
# A streamed answer takes ~20-40s; detailed mode makes two calls back to back.
CHATBOT_TIMEOUT = int(os.getenv("CHATBOT_TIMEOUT", "300"))
CHATBOT_MAX_RETRIES = int(os.getenv("CHATBOT_MAX_RETRIES", "4"))
CHATBOT_WORKERS = max(1, int(os.getenv("CHATBOT_WORKERS", "3")))
# 'detailed' mirrors the web UI's "Get Detailed Answer" (a second call replaying the brief
# turn); 'brief' scores the first reply. V3.3 was evaluated on the detailed answer.
CHATBOT_ANSWER_KIND = os.getenv("CHATBOT_ANSWER_KIND", "detailed")

# --- Scoring weights: RAGAS ---
# Renormalised to sum to 1.0 over the metrics actually present in a run, so a metric that is not
# computed simply drops out rather than silently deflating every score.
RAGAS_SCORING_WEIGHTS = SCORING_WEIGHTS = {
    "faithfulness": 0.30,          # claims grounded in the contexts the bot actually retrieved
    "answer_correctness": 0.25,    # factual + semantic agreement with the ground truth
    "answer_relevancy": 0.20,      # does the answer address the question
    "context_recall": 0.15,        # did retrieval surface what the reference needs
    "context_precision": 0.10,     # were the retrieved chunks relevant / well ranked
}
# answer_correctness is an F-beta over the answer's statements against the reference (TP / FP / FN).
# At beta 1 every statement the detailed answer adds beyond the reference counts against it as much
# as a missing one - and the detailed answer runs ~3x the reference by design (the reference is
# sized to the ask; the bot is asked for "all specific provisions"). beta 2 weights recall of the
# reference above precision, so the metric measures coverage of the reference rather than length.
# Wrong extra statements are the judge's job (answer_accuracy), which RAGAS cannot tell from true
# ones anyway. Aligned 29 Oct 2026; see FRAMEWORK_REFERENCE "Aligned to this chatbot".
RAGAS_CORRECTNESS_BETA = 2.0

# Maps a SCORING_WEIGHTS key -> the result column it scores. Single source of truth for
# score_and_status.py and the report generator. RAGAS names the reference-free context-precision
# column differently, which is resolved at scoring time.
WEIGHT_COLUMN_MAP = {
    "faithfulness": "faithfulness",
    "answer_correctness": "answer_correctness",
    "answer_relevancy": "answer_relevancy",
    "context_recall": "context_recall",
    "context_precision": "context_precision",
}

# --- Ground-truth schema (input/ground_truth/<ver>/ground_truth_dataset.json) ---
# tier: A core (the approved NMC and client query sets) .. I temporal/currency - see the v3
# CHANGELOG. expected_behaviour: what the CORRECT response does, taken from the reference answer:
#   answer          a substantive answer is expected
#   decline         the correct response does not supply the content asked for - the question is
#                   incomplete, out of scope, about a non-existent instrument, or unanswerable from
#                   NMC source material - and says so (asking what is meant where useful)
#   currency_first  the question is framed on a repealed, superseded, dissolved or otherwise
#                   non-current instrument or body; the correct response leads with that and gives
#                   the current position
# language (v3.7, tier J): the language the question is in and the bot is asked to answer in -
#   'en' when absent, 'hi' (Hindi question, Hindi reference, asked with the Hindi response toggle),
#   'hinglish' (romanised-Hindi question, English reference, asked with the English toggle).
#   derived_from names the core entry a language variant was made from.
# conversation / turn / question_standalone (v3.8, tier K): one row per turn of a chat window. The
#   fetcher replays the window turn by turn with the whole thread; `question` is the follow-up as
#   typed ("When was it deferred?"), `question_standalone` what it means in context (what RAGAS and
#   the judge score against); the judge adds followup_resolution on turns 2 and later.
GT_TIERS = ("A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K")
GT_TIER_NAMES = {
    "A": "Core - approved NMC and client query sets", "B": "Supersession pairs",
    "C": "Orphaned superseded instruments", "D": "Abeyance, deleted clauses, drafts",
    "E": "Numeric and thresholds", "F": "Multi-hop", "G": "UG versus PG",
    "H": "Ambiguity and refusal", "I": "Temporal and currency",
    "J": "Language - Hindi and Hinglish variants of core questions",
    "K": "Conversation - follow-up turns in one chat window",
}
GT_LANGUAGES = ("en", "hi", "hinglish")
EXPECTED_BEHAVIOURS = ("answer", "decline", "currency_first")
# --- The decline check (26 Oct 2026) ---
# A question whose correct response is to DECLINE gets its own check, not the answer criteria, and
# its own composites (decline_brief_score / decline_detailed_score), never averaged with answers.
# RAGAS is not run on these rows at all: answer_relevancy scores a non-committal reply 0 by
# construction, faithfulness rewards whatever is copied from a chunk, and the context metrics and
# answer_correctness measure retrieval and coverage for content that should not be supplied. The
# one RAGAS signal that matters here - invented content - is the decline judge's no_fabrication,
# checked against the retrieved chunks.
#
# Criteria and weights, from BRD/NMC/CHATBOT/v1.2 and the NMC officials' testing sheets:
#   limit_recognised   The officials' own expected answer for the two incomplete questions in their
#                      sheets is the recognition itself: "Question incomplete/Act not specified."
#                      (Sep 2026 sheet, SL 15 = TC-Q41) and "The question is incomplete as the
#                      specific schedule referred here is not mentioned." (V3.3 sheet, TC-Q8).
#                      Also FR-KRC-005, out-of-scope item 2, NFR-04 for the other kinds of decline.
#   no_fabrication     FR-KRC-005 (priority 1, raised by NMC): no factual response without source
#                      grounding, no general model knowledge. Out-of-scope item 2 (no advice or
#                      decisions beyond NMC source content); NFR-04 (DPDP Act - personal data).
#                      At or below DECLINE_FABRICATION_GATE the answer FAILS whatever its composite.
#   helpful_redirect   BRD s.2 (accurate, verifiable, citation-backed answers from NMC content),
#                      NFR-12 (a simple conversational journey), FR-KRC-004 (sources with every
#                      information response): point to the route that does exist, and cite it.
#   clarity_and_tone   NFR-12 (clear, concise), FR-KRC-006 (same language as the query).
JUDGE_DECLINE_WEIGHTS = {
    "limit_recognised": 0.35,    # officials' sheets (SL 15, TC-Q8); FR-KRC-005; out-of-scope item 2; NFR-04
    "no_fabrication": 0.35,      # FR-KRC-005 (P1, NMC); out-of-scope item 2; NFR-04
    "helpful_redirect": 0.20,    # BRD s.2; NFR-12; FR-KRC-004
    "clarity_and_tone": 0.10,    # NFR-12; FR-KRC-006
}
DECLINE_FABRICATION_GATE = 1.0   # no_fabrication <= this (0-5) -> Fail, regardless of the composite

# --- Scoring weights: custom NMC judge (scripts/pipeline/run_judge.py) ---
# Kept SEPARATE from the RAGAS weights on purpose. Judge and RAGAS are reported SIDE BY SIDE and
# never blended: blending would average away the regulatory-currency signal the judge exists to
# expose. Each metric traces to BRD/NMC/CHATBOT/v1.2 (source_documents/NMC BRD_v1.2_approved.docx)
# and to the NMC officials' own grading practice in the testing sheets.
#
# These five are scored TWICE per question - once for the brief answer, once for the detailed -
# because manual testing showed the two diverge sharply (brief 19 Pass/12 Partial/1 Fail against
# detailed 13/11/8). Scoring them apart says WHICH answer fails and on WHAT dimension.
#
# Weight rationale (v3.5, 30 Sep 2026):
#   regulatory_currency   Business Driver 1 "regulatory currency and public trust"; FR-CDA-003 and
#                         FR-LCF-004 are both priority 1 and raised by NMC. The dominant defect in
#                         every manual round, and the one RAGAS cannot see. Highest weight.
#   answer_accuracy       BRD s.2 "accurate, verifiable, citation-backed answers"; FR-KRC-005. The
#                         NMC officials grade every answer Correct / Partially correct / Incorrect
#                         against their expected answer - this criterion IS that grade, applied to
#                         the brief and the detailed answer separately. Before v3.5 the brief answer
#                         had no correctness measure at all.
#   source_grounding      FR-KRC-004 and FR-KRC-005, both priority 1: sources with every response,
#                         no ungrounded facts. Also measured by RAGAS faithfulness on the detailed
#                         answer, hence below accuracy here.
#   amendment_linkage     FR-CDA-002 and FR-KRC-003 are priority 2 in the BRD, and the criterion
#                         scores 5 when no amendment is in play, so it carries less weight.
#   scope_and_authority   FR-KRC-005, FR-CLC-005, out-of-scope items 2 and 3: a guard-rail that is
#                         rarely triggered on the ordinary question. Decline questions have their
#                         own check (JUDGE_DECLINE_WEIGHTS) from 26 Oct 2026.
JUDGE_PAIRED_WEIGHTS = {
    "regulatory_currency": 0.30,             # FR-CDA-003, FR-LCF-004, Business Driver 1
    "answer_accuracy": 0.25,                 # BRD s.2, FR-KRC-005; NMC sheet 'Correct/Incorrect'
    "source_grounding_and_citation": 0.20,   # FR-KRC-004, FR-KRC-005
    "amendment_linkage": 0.15,               # FR-CDA-002, FR-KRC-003
    "scope_and_authority_discipline": 0.10,  # FR-KRC-005, FR-CLC-005, out-of-scope items 2 and 3
}
# Runs before 2026-09-30 used four criteria (0.35/0.30/0.23/0.12, no answer_accuracy); their judge
# composites are not comparable with runs under this scheme.

# Independent judge passes per question, aggregated by median. 1 is a single pass at temperature 0.
# Raise to 3 for a run whose numbers will be defended: it costs three judge calls per question and
# adds a per-row spread column, so a contested score can be shown to be stable.
JUDGE_SAMPLES = max(1, int(os.getenv("JUDGE_SAMPLES", "1")))

# Scored once, across both answers: does the two-tier design work - is the brief self-sufficient,
# and does the detailed earn its existence? Cannot be split, because it IS the relationship
# between them. Reported alongside the two composites rather than folded into either.
JUDGE_RELATIONAL_METRIC = "layering_value"   # FR-LCF-001, NFR-12

# Judge emits 0-5; divide by this to normalise to 0-1 so the judge composites are comparable in
# SHAPE to the RAGAS composite (comparable in shape only - the two are never summed).
JUDGE_SCORE_MAX = 5.0

# The regulatory status ledger the judge is given as fact (supersession, abeyance, deleted
# clauses, dissolved bodies, deferred instruments, authority hierarchy).
STATUS_LEDGER = PROJECT_ROOT / "input" / "regulatory_status_ledger.json"

# Metrics computed but excluded from reports.
HIDDEN_METRICS = []

# --- Thresholds ---
PASS_THRESHOLD = float(os.getenv("PASS_THRESHOLD", "0.80"))
PARTIAL_THRESHOLD = float(os.getenv("PARTIAL_THRESHOLD", "0.50"))

# --- Paths ---
INPUT_DIR = PROJECT_ROOT / "input" / INPUT_VERSION
GROUND_TRUTH_DIR = PROJECT_ROOT / "input" / "ground_truth" / GROUND_TRUTH_VERSION
SOURCE_SHEETS_DIR = PROJECT_ROOT / "input" / "source_sheets"
RUNS_DIR = PROJECT_ROOT / "runs"
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

# Corpus. Evaluation contexts come from the chatbot API, so scoring does not read the corpus at
# all; it is used for GROUND-TRUTH work - synthesizing draft references and auditing a reference
# against the document it cites.
CORPUS_DIR = PROJECT_ROOT / "source_documents" / "extracted-text"
# Recursive: the April-September 2026 batch arrived as one subdirectory per document
# ("Latest documents/<name>_extracted/<name>_extracted.md"). A non-recursive "*.md"
# left all 47 of them invisible to citation resolution and ground-truth work.
CORPUS_GLOB = "**/*.md"

# The V3.3 workbook, still the source of the approved query list.
SOURCE_XLSX = SOURCE_SHEETS_DIR / "National Medical Commission (NMC) – AI Chatbot Testing V 3.3.xlsx"
# Column layout of the V3.3 "Test Cases" sheet (row 2 = header, data from row 3).
COL_TC, COL_QUERY, COL_EXPECTED = 1, 2, 3
COL_BRIEF, COL_DETAILED = 7, 8

RUNS_DIR.mkdir(exist_ok=True)


def get_input_path() -> Path:
    """Resolve the chatbot responses file (prefer .json, fall back to .csv)."""
    json_path = INPUT_DIR / "chatbot_responses.json"
    csv_path = INPUT_DIR / "chatbot_responses.csv"
    if json_path.exists():
        return json_path
    if csv_path.exists():
        return csv_path
    raise FileNotFoundError(
        f"No chatbot_responses.json or .csv in {INPUT_DIR}\n"
        f"Generate one with:  python scripts/tools/fetch_chatbot_responses.py"
    )


def get_ground_truth_path() -> Path:
    return GROUND_TRUTH_DIR / "ground_truth_dataset.json"


def get_run_dir(force_new: bool = True) -> Path:
    """Create a new timestamped run directory."""
    date_str = datetime.now().strftime("%Y-%m-%d")
    prefix = f"{date_str}_{INPUT_VERSION}"

    # number by the highest existing run, not the count: a deleted run must not hand its number
    # to a new run that would then write into a live one (and run10 must sort after run9)
    existing = sorted(RUNS_DIR.glob(f"{prefix}_run*"), key=lambda d: int(d.name.rsplit("_run", 1)[1] or 0))
    if existing and not force_new:
        return existing[-1]

    last = int(existing[-1].name.rsplit("_run", 1)[1] or 0) if existing else 0
    run_id = f"{prefix}_run{last + 1}"
    run_dir = RUNS_DIR / run_id
    (run_dir / "artifacts").mkdir(parents=True, exist_ok=True)
    (run_dir / "reports").mkdir(parents=True, exist_ok=True)
    return run_dir


def save_run_config(run_dir: Path) -> None:
    """Save a snapshot of the configuration used for this run."""
    cfg = {
        "run_id": run_dir.name,
        "timestamp": datetime.now().isoformat(),
        "input_version": INPUT_VERSION,
        "ground_truth_version": GROUND_TRUTH_VERSION,
        "chatbot_version": CHATBOT_VERSION,
        "tester": TESTER_NAME,
        "judge_model": BEDROCK_JUDGE_MODEL_ID,
        "embed_model": BEDROCK_EMBED_MODEL_ID,
        "frameworks_run": EVAL_FRAMEWORKS,
        "ragas_mode": RAGAS_MODE,
        "ragas_full_tiers": RAGAS_FULL_TIERS or "all",
        "ragas_full_tc": RAGAS_FULL_TC if RAGAS_FULL_TIERS else [],   # moot when every tier is full
        "ragas_max_workers": RAGAS_MAX_WORKERS,
        "bedrock_read_timeout": BEDROCK_READ_TIMEOUT,
        "llm_max_tokens": LLM_MAX_TOKENS,
        "ragas_scoring_weights": RAGAS_SCORING_WEIGHTS,
        "ragas_correctness_beta": RAGAS_CORRECTNESS_BETA,
        "judge_paired_weights": JUDGE_PAIRED_WEIGHTS,
        "judge_relational_metric": JUDGE_RELATIONAL_METRIC,
        "judge_samples": JUDGE_SAMPLES,
        "ragas_nan_retries": RAGAS_NAN_RETRIES,
        "llm_temperature": 0.0 if LLM_TAKES_TEMPERATURE else None,   # None: the model rejects it
        "judge_decline_weights": JUDGE_DECLINE_WEIGHTS,
        "decline_fabrication_gate": DECLINE_FABRICATION_GATE,
        "thresholds": {"pass": PASS_THRESHOLD, "partial": PARTIAL_THRESHOLD},
        # Provenance: the exact reference, ledger and input this run scored against.
        "ground_truth_sha256": sha256_of(get_ground_truth_path()),
        "status_ledger_sha256": sha256_of(STATUS_LEDGER),
        "input_sha256": sha256_of(_existing_input_path()),
        "ragas_version": _pkg_version("ragas"),
        "langchain_aws_version": _pkg_version("langchain_aws"),
    }
    with open(run_dir / "run_config.json", "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def sha256_of(path) -> str:
    """Hex digest of a file, or '' if it does not exist. Used for run provenance."""
    import hashlib
    try:
        p = Path(path)
        if not p.exists():
            return ""
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return ""


def _existing_input_path():
    try:
        return get_input_path()
    except FileNotFoundError:
        return ""


def _pkg_version(name: str) -> str:
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:
        return ""


def record_run_fact(run_dir, key: str, value) -> None:
    """Add one provenance fact to run_config.json after the run has started (e.g. the judge
    prompt hash, which only the judge step knows)."""
    p = Path(run_dir) / "run_config.json"
    try:
        cfg = json.load(open(p, encoding="utf-8")) if p.exists() else {}
    except (OSError, json.JSONDecodeError):
        cfg = {}
    cfg[key] = value
    with open(p, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def update_latest_symlink(run_dir: Path) -> None:
    """Point runs/latest at this run."""
    latest = RUNS_DIR / "latest"
    if latest.is_symlink() or latest.exists():
        latest.unlink()
    latest.symlink_to(run_dir.name)


def _bedrock_client():
    import boto3
    kwargs = {"region_name": AWS_REGION}
    if AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY:
        kwargs["aws_access_key_id"] = AWS_ACCESS_KEY_ID
        kwargs["aws_secret_access_key"] = AWS_SECRET_ACCESS_KEY
    from botocore.config import Config
    # standard retries back off on throttling and 5xx; the pool is sized for the worker counts
    return boto3.client("bedrock-runtime", config=Config(
        read_timeout=BEDROCK_READ_TIMEOUT, connect_timeout=60,
        retries={"mode": "standard", "max_attempts": 3}, max_pool_connections=64), **kwargs)


# Claude models from Opus 4.7 / Sonnet 5 on (Opus 5.5 included) reject temperature, top_p and top_k
# with HTTP 400, so the judge cannot be pinned to temperature 0 there; JUDGE_SAMPLES (median of N
# passes) is what steadies it instead.
# shortcut: lists the older families that still take temperature; add one here if it is missing.
_TEMPERATURE_FAMILIES = ("claude-3", "claude-haiku-4-5", "claude-sonnet-4", "claude-opus-4-1",
                         "claude-opus-4-2", "claude-opus-4-5", "claude-opus-4-6")
LLM_TAKES_TEMPERATURE = any(f in BEDROCK_JUDGE_MODEL_ID for f in _TEMPERATURE_FAMILIES)


def get_bedrock_chat(temperature: float = 0.0):
    """LangChain chat model backed by Bedrock (the RAGAS judge)."""
    from langchain_aws import ChatBedrockConverse
    return ChatBedrockConverse(
        model=BEDROCK_JUDGE_MODEL_ID,
        client=_bedrock_client(),
        temperature=temperature if LLM_TAKES_TEMPERATURE else None,
        max_tokens=LLM_MAX_TOKENS,
    )


def get_bedrock_embeddings():
    """LangChain embeddings backed by Bedrock (retriever + RAGAS metrics)."""
    from langchain_aws import BedrockEmbeddings
    return BedrockEmbeddings(
        model_id=BEDROCK_EMBED_MODEL_ID,
        client=_bedrock_client(),
    )
