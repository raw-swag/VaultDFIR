# 00 — Product Charter

**Product:** VaultDFIR — Local-First Digital Evidence Integrity & AI-Assisted Investigation Workbench
**Tagline:** Every finding traceable. Every investigation reproducible.
**Document status:** Architecture-stage v1.0 (2026-12-20). Supersedes the vision statements in the two research PDFs where they conflict (see `01-RESEARCH-AND-MARKET-VALIDATION.md`).

## 1. Vision
VaultDFIR is a self-hosted platform that lets an investigator ingest digital evidence, preserve and prove its integrity, parse it deterministically into a searchable multi-source timeline, and produce source-grounded findings with a local AI assistant. Every finding resolves to original records; every export can be verified by a third party without trusting the vault's UI.

It is **not** a SIEM, EDR, disk-imaging suite, or replacement for Velociraptor, Autopsy, Plaso, Timesketch or DFIR-IRIS. It integrates with them where useful.

## 2. Problem statement (what we actually solve)
The fragmentation between four things that today live in different tools: (1) evidence preservation, (2) forensic parsing/timelining, (3) the verifiability of analytical conclusions, (4) minimal-disclosure sharing. Concretely:

| # | Problem | Our answer |
|---|---|---|
| P1 | Integrity records disconnected from analysis | Single vault where parsing is bound to hashed originals |
| P2 | Pass/fail hash only; no portable proof | Signed manifests, chunk-level Merkle trees, signed custody chain |
| P3 | Manual cross-source correlation | Deterministic parsers + correlation engine; AI only narrates |
| P4 | AI claims without sources; cloud data exposure | Local model, validator-enforced citations, abstention |
| P5 | Over-sharing when disclosing evidence | Selective, independently verifiable export packages |
| P6 | Non-reproducible investigations | Versioned parsers/prompts/models; deterministic IDs; replayable runs |
| P7 | Documentation burden for Indian electronic-evidence practice | Draft technical annexes only; human certifier always required |

## 3. Users
### 3.1 Segment evaluation (1 = poor, 5 = strong; team judgement, not measured data)
| Segment | Problem severity | Accessibility to us | Validation opportunity | Adoption feasibility | Need for provable integrity | Total |
|---|---|---|---|---|---|---|
| Independent DFIR consultants | 4 | 3 | 4 | 5 | 5 | **21** |
| Small IR teams (≤10 people) | 4 | 3 | 4 | 4 | 5 | 20 |
| University IT/security teams | 3 | 5 | 5 | 4 | 3 | 20 |
| MSSPs | 4 | 2 | 3 | 2 | 4 | 15 |
| Regional investigative orgs / police | 5 | 1 | 1 | 1 | 5 | 13 |

### 3.2 Recommendation
- **Primary initial segment:** independent DFIR consultants and small incident-response teams in India. They deliver reports that may be challenged by clients, insurers or courts, decide quickly (no procurement cycle), and feel the "my findings must be provable" pain directly.
- **Pilot-access channel (not the market):** university IT-security teams, including the founders' own institution, for lab-generated and authorized-incident pilots.
- **Explicitly not initial customers:** police departments (procurement, mandated government systems such as eSakshya/CCTNS integration, low accessibility).
- This recommendation is **Assumption A-001** and must be validated by the discovery plan (doc 01 §6) before Phase 5 UX investment.

## 4. Value proposition
For a small IR team: *"Hand a client, insurer or court a package they can verify themselves, where every conclusion links to a hashed original record — without sending evidence to a cloud."*

## 5. Boundaries
**In MVP:** case management; upload/import ingestion; SHA-256 + Merkle integrity; Ed25519-signed manifests and custody chain; EVTX + Sysmon parsing; normalized timeline; local AI findings with validated citations; verification; export packages; RBAC; Docker Compose deployment; comprehensive tests.
**Deferred:** disk imaging, RAM acquisition, autonomous endpoint agent, live triage, Volatility 3, YARA automation, multi-tenant SaaS, blockchain, automated legal e-signing, cross-agency intelligence.
**Never:** claim guaranteed admissibility, 100% tamper detection, zero hallucination, automatic legal compliance, or apply a legally binding signature on behalf of a person.

## 6. Differentiation (validated against research audit)
| Claim | Status | Evidence |
|---|---|---|
| D1. Portable, independently verifiable integrity + custody (signed Merkle manifests, offline verifier, witnessed checkpoints) tied to the *same* system that does analysis | **Defensible, narrower than the PDFs claim** | Competing OSS has hash-linked ledgers (e.g. ReconKit) and IRIS has audit trails; none observed combining verifiable packages with parsing + grounded AI (not exhaustively surveyed) |
| D2. AI findings machine-checked against source records (citation existence + field-level claim verification + abstention) | **Defensible but contested space** | IRIS-NG fork advertises "sourced claims, deterministic checks"; we must out-evaluate, not out-claim |
| D3. Selective disclosure packages with inclusion proofs and honest leakage semantics | **Defensible** | See doc 04 §9 for exact guarantees and limits |
| D4. Indian electronic-evidence documentation assistance (BSA §63 annex drafting) | **Defensible niche, legally sensitive** | Schedule requires hash + expert Part B; automation limited to drafting |
| ~~"Nobody has local AI / custody / web UI"~~ | **Rejected** | Contradicted by current IRIS/Guardian/IRIS-NG documentation |

## 7. Success metrics
Metrics are targets to be *measured*, never advertised as guarantees.
| Area | Metric | Initial target |
|---|---|---|
| Integrity | Defined tamper matrix (doc 10 §6) detected | 100% of matrix cases (a test result, not a security guarantee) |
| Reproducibility | Same artifact+parser version → byte-identical normalized-event set and manifest | 100% on test corpus |
| AI grounding | Citation validity after validation | 100% (enforced); field-claim faithfulness and abstention measured, gates set after baseline (doc 07 §10) |
| Usability | Fresh developer to running demo | ≤ 45 min with documented steps |
| Performance | Ingest+hash+Merkle throughput; time-to-timeline on reference EVTX set | Baseline in Phase 1/3, then regress-test |
| Market | Discovery interviews / pilot commitments | ≥ 12 interviews, ≥ 3 pilot commitments by end of Phase 4 |

## 6a. Critical unknowns (carried to PROJECT_STATE.md)
U1 target hardware/GPU availability; U2 segment validation; U3 Indian legal review of §63 annex drafts; U4 TSA selection (qualified status in India unverified); U5 licences of public EVTX/Sysmon datasets; U6 licences of candidate models; U7 Windows-laptop dev environment (WSL2/Docker Desktop).
