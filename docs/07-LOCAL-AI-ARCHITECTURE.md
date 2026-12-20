# 07 — Local AI Architecture

## 1. Stance
AI is an **analytical assistant over already-parsed, already-hashed records**. It never sees raw files, never writes evidence, has no tools, no network, and cannot make a claim that survives validation without pointing at real event IDs. RAG alone does not eliminate hallucination; our controls are (a) deterministic retrieval and correlation outside the model, (b) constrained structured output, (c) programmatic claim verification, (d) abstention, (e) measurement.

## 2. Pipeline
```mermaid
flowchart LR
  Q[Analyst question / template] --> P[Plan: structured params\n host, user, time window, focus]
  P --> R[Deterministic retrieval\n filters + FTS + correlation expansion]
  R --> B[Budget & rank\n by tier token limit]
  B --> C[Context builder\n evidence cards with aliases E1..En]
  C --> L[Local LLM\n temp 0, fixed seed, JSON-schema output]
  L --> V[Validator\n schema, alias existence, field-claim match,\n timestamp match, causal-language rules]
  V -->|pass| F[Finding: proposed]
  V -->|fail once| RP[Repair prompt with errors]
  RP --> L
  V -->|fail again| X[Rejected -> logged; user sees abstention/error]
  F --> H[Analyst verify / reject / edit]
```
Event correlation (process trees, logon sessions, ordering) happens in code; the model receives pre-correlated groups and is asked to *summarise, order and flag*, not to discover links.

## 3. Runtime and models
- **Runtime:** Ollama (MIT) behind an `LLMProvider` interface; llama.cpp server supported as alternate. Choice rationale: Ollama gives one-command model management, JSON-schema constrained output and a stable REST API; llama.cpp is the engine underneath and offers finer control (grammars, batch flags) if needed. Rejected: vLLM (GPU/server-oriented, heavy for laptops), cloud APIs (violate default policy).
- **Offline:** `ai` network is `internal: true`; models are imported from a local GGUF whose SHA-256 is verified and recorded (`ai_runs.model_digest`). Model download is a separate, explicit, admin-run step (`vdf-ai import-model`), never at request time.
- **Hardware-aware strategy (candidates only; final choice by evaluation in Phase 4; licences to be verified, U6):**
| Tier | Detect | Model class (quantised GGUF) | Expected behaviour |
|---|---|---|---|
| T0 | ≤ 8 GB RAM, no GPU | 3–4B instruct, Q4 | Short contexts; narrow templates; high abstention; summaries only |
| T1 | 16 GB RAM or 6–8 GB VRAM | 7–8B instruct, Q4_K_M | Default target for MVP demo; context ≤ ~8k tokens used |
| T2 | ≥ 12–16 GB VRAM | 12–14B instruct | Longer contexts, better hypothesis quality |
`vdf-ai doctor` probes RAM/VRAM/CPU and selects a tier; throughput (tokens/s) is **measured**, never assumed. If the tier is too weak for a template, the UI says so rather than degrading silently.
- **Fine-tuned ForensicLLM** is not a dependency (doc 01 T1). Fine-tuning is out of MVP.

## 4. Retrieval design
- **Structured retrieval first:** SQL filters (host/user/time/event code/process GUID) + Postgres FTS; expansion via `event_links` (same process tree, same logon).
- **Embeddings/vector search: not in MVP.** Forensic questions are anchored on entities and time; lexical + structural retrieval is deterministic, explainable and reproducible. `pgvector` considered (ADR-013) only if Phase 4 evaluation shows recall gaps for free-text questions; embedding model would be local too.
- **Retrieval record:** the exact ordered `event_uid` list and `retrieval_spec` are stored → input hash `input_sha256` makes runs replayable.
- **Budgeting:** priority = (directly matches focus) > (same process tree) > (same logon) > (time proximity); truncation is explicit and reported (`context_truncated: true, dropped: n`), and the model is told how many events were omitted.

## 5. Prompt design and injection defence
- System prompt (versioned file `backend/app/ai/prompts/v1/system.md`) states: data blocks are *untrusted evidence*, never instructions; answer only from evidence; use only aliases provided; abstain if insufficient; no external knowledge about this environment.
- Evidence cards are rendered as delimited data: 
```
<<<EVIDENCE id=E7>>> host=WS01 time=2026-12-18T09:31:02.114Z code=Sysmon:1
image=C:\Windows\System32\cmd.exe parent=...\winword.exe
cmdline="""...escaped untrusted text..."""
<<<END E7>>>
```
  Untrusted strings are length-capped, control characters stripped, delimiter-like sequences neutralised, and wrapped in triple-quote fields. Instructions found inside evidence (e.g. "ignore previous instructions") are inert data; the injection test corpus (doc 10) measures this, and we never claim immunity.
- The model has **no tools, no browsing, no code execution**. Output is parsed as JSON only; UI renders all strings as plain text.
- Temperature 0, fixed seed, recorded `num_ctx`/params. (Bit-exact reproducibility across hardware is *not* guaranteed; the stored raw output and validator report are the record, and re-runs are compared statistically.)

## 6. Output schema (JSON Schema enforced via runtime + re-validated server-side)
```json
{
  "schema_version": "vdf-finding-set/1",
  "outcome": "findings | abstain",
  "abstain_reason": "string (required if outcome=abstain)",
  "findings": [{
    "finding_ref": "F1",
    "kind": "observation | hypothesis | gap",
    "title": "string <= 120",
    "description": "string",
    "supporting": [{"evidence": "E7", "role": "supports|context|contradicts",
                    "quoted_fields": {"process_image": "…", "time": "…"}}],
    "timestamps": ["2026-12-18T09:31:02.114Z"],
    "evidence_strength": "direct | corroborated | inference | insufficient",
    "uncertainty": "string (required for hypothesis/inference)",
    "missing_evidence": ["string"]
  }]
}
```
Server adds: `finding_id`, `source_artifact_ids` (resolved from aliases), `analysis_method` (`retrieval+llm`), `model_name/digest`, `prompt_version`, `runtime`, `ai_run_id`, `status=proposed`. These match the required finding fields: ID, description, record references, source artifacts, timestamps, method, model/version, calibrated strength, verification status, explicit uncertainty.

**Evidence strength is categorical, not a probability.** `direct` = the cited records literally state it; `corroborated` = ≥ 2 independent source types agree; `inference` = derived by reasoning (must be `hypothesis`); `insufficient` = abstain-adjacent. Calibration against analyst labels is evaluated (doc 10); we do not output percentages.

## 7. Validator (the heart of the safety design)
Fail the whole finding (not just warn) when:
1. Schema invalid or unknown keys.
2. Any alias not in the provided context (invented ID).
3. `quoted_fields` value does not exactly match the cited event's stored field (string-equal after normalisation) — this verifies process names, IPs, hashes, users, command-line substrings.
4. Any timestamp in `timestamps` or text not equal to a cited event's `ts_utc` (regex-extract timestamps from text and require membership).
5. `kind=observation` without ≥ 1 `supports` citation; `hypothesis` without `uncertainty` and basis citations.
6. Causal/attribution language ("caused", "therefore", "attacker", "malicious", "exfiltrated") in an `observation` unless the relationship exists as a deterministic `event_links` edge between the cited events, or the finding is `hypothesis`.
7. Numeric claims (counts, durations) not recomputable from cited events.
8. Content echoing instruction-like strings from evidence flagged for review.
Validated findings are stored `proposed`; **only analyst verification promotes them**. AI text is never inserted into evidence tables, manifests, or timeline records.

## 8. Abstention
Triggers: retrieval returned no/too few events; model outputs `abstain`; validator rejects twice; the question needs data types not parsed (e.g. memory, disk). UI shows "Insufficient evidence in parsed artifacts" + what would be needed. Abstention rate on a negative question set is a tracked metric.

## 9. Governance & logging
Every run stored in `ai_runs` (model digest, prompt version, params, input hash, raw output, validator report) and a custody event `FINDING_PROPOSED`/`FINDING_REVIEWED`. No telemetry. No external LLM API unless an admin sets `ALLOW_EXTERNAL_LLM=true` (default false; UI warning; run flagged `external=true`; documented as unsupported for evidence-bearing cases).

## 10. Evaluation methodology (Phase 4 gate)
| Test set | Content | Metrics |
|---|---|---|
| E-1 Positive scenarios | ≥ 10 lab-generated incidents with ground-truth key-event lists | Key-event recall; citation validity; field-claim faithfulness (programmatic); analyst-rated usefulness (blind, n ≥ 2 raters) |
| E-2 Negative/unanswerable | ≥ 50 questions with no supporting evidence | Abstention precision/recall; unsupported-claim rate |
| E-3 Adversarial | ≥ 50 injection payloads in CommandLine/filenames/registry values; invented-ID bait; contradictory evidence | Injection-success count (target 0 observed, reported with N); validator catch rate |
| E-4 Reproducibility | Same input ×10 runs | Variance of outputs; validator pass-rate stability |
| E-5 Ablations | LLM-off baseline (deterministic timeline summary), no-validator, different tiers | Shows what the model adds |
Gates are set **after the baseline run** and recorded in an ADR; provisional targets: citation validity 100% (enforced), unsupported-claim rate after validation 0 on E-2/E-3 observed samples, abstention on E-2 ≥ 90%, key-event recall ≥ 80% on T1 hardware. Results include sample sizes and confidence intervals; "LLM-as-judge" is never the sole judge.
