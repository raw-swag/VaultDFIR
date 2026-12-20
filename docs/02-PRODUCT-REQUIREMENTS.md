# 02 — Product Requirements

Priority: **M** = MVP-mandatory, **S** = stretch within MVP window, **D** = deferred. Phase = delivering phase.

## 1. Functional requirements
| ID | Requirement | Pri | Phase |
|---|---|---|---|
| FR-CASE-01 | Create/list/archive cases with metadata (title, description, classification, legal-hold flag) | M | 2 |
| FR-CASE-02 | Case-level membership and roles | M | 2 |
| FR-EVD-01 | Ingest a file as an artifact via streaming upload or server-side inbox import; original is never modified | M | 1/2 |
| FR-EVD-02 | Compute SHA-256 of the full artifact **before any processing**; optional client-declared hash must match | M | 1 |
| FR-EVD-03 | Build chunk-level Merkle tree (1 MiB fixed chunks) and store leaf list | M | 1 |
| FR-EVD-04 | Produce canonical manifest; sign with Ed25519 | M | 1 |
| FR-EVD-05 | Store acquisition metadata (source description, collector, claimed acquisition time, tool versions); optional host identifiers only when policy-enabled | M | 2 |
| FR-EVD-06 | Re-verify artifact on demand, after ingest, and before export; report mismatching chunk ranges | M | 1 |
| FR-CUS-01 | Append-only, hash-chained, signed custody events per case | M | 1/2 |
| FR-CUS-02 | Periodic/export-time signed checkpoints; optional RFC 3161 timestamp | M/S | 1/6 |
| FR-CUS-03 | Verify the entire chain offline | M | 1 |
| FR-PAR-01 | Parse Windows EVTX deterministically in a sandbox | M | 3 |
| FR-PAR-02 | Parse Sysmon events (IDs 1,3,5,7,8,10,11,12,13,14,22 first) | M | 3 |
| FR-PAR-03 | Normalize to VDF-Event v1 with record provenance back to artifact | M | 3 |
| FR-PAR-04 | Record parser id/version, parse-run metadata; reprocessing creates a new run, never overwrites | M | 3 |
| FR-TL-01 | Search/filter timeline (time, host, user, process, event code, text) | M | 3 |
| FR-TL-02 | Process-tree and logon-session correlation (deterministic) | M | 3 |
| FR-AI-01 | Local model inference only; no external API by default | M | 4 |
| FR-AI-02 | Structured investigation queries → grounded, schema-validated findings | M | 4 |
| FR-AI-03 | Every finding cites existing event IDs; unsupported claims rejected; abstention supported | M | 4 |
| FR-AI-04 | Analyst verify/reject/edit workflow; AI output stored as analytical metadata separate from evidence | M | 4/5 |
| FR-EXP-01 | Export investigation package (manifests, custody slice, checkpoints, key registry, selected artifacts, findings, report) | M | 5 |
| FR-EXP-02 | Package verifiable offline with documented, independent verifier | M | 5 |
| FR-EXP-03 | Selective artifact disclosure with set-level Merkle inclusion proof | M | 5 |
| FR-EXP-04 | Selective *event-record* disclosure via record-tree proofs (with documented limits) | S | 5 |
| FR-EXP-05 | Encrypt package to recipient (age) | S | 6 |
| FR-RBAC-01 | Roles Admin, CaseLead, Analyst, Reviewer, Auditor with least privilege | M | 2 |
| FR-AUTH-01 | Local accounts, Argon2id, server-side sessions, API tokens | M | 2 |
| FR-UI-01 | React workbench: cases, evidence, verification, custody, timeline, findings, source inspector | M | 5 |
| FR-UI-02 | Investigation graph (process/logon relationships) | S | 5 |
| FR-LEG-01 | Draft §63 technical annex (hash report + metadata) as editable document marked DRAFT | S | 6 |
| FR-LEG-02 | CERT-In incident report draft assembly with human-submission workflow | S | 6 |
| FR-OPS-01 | Docker Compose deployment, migrations, secure defaults | M | 2 |
| FR-OPS-02 | Backup/restore with post-restore verification | M | 6 |
| FR-ADP-01 | Adapters (IRIS registration, Plaso/Timesketch import, Velociraptor collector import) | D | post-MVP |

## 2. Non-functional requirements
| ID | Requirement |
|---|---|
| NFR-SEC-01 | Defensive-only; secure defaults; no telemetry; no outbound network from api/worker except configured TSA |
| NFR-INT-01 | Original artifacts are immutable at rest (0444, write-once store, separate uid) |
| NFR-REP-01 | Deterministic IDs and ordering so re-parsing gives identical normalized sets |
| NFR-PRV-01 | Evidence content never appears in logs; PII minimization; AI local by default |
| NFR-PERF-01 | Streaming everywhere; memory bounded independent of file size; targets baselined per phase |
| NFR-MNT-01 | Modular monolith; one Rust core; ≤ 2 developers can run everything locally |
| NFR-TST-01 | Every security-relevant requirement has an automated test; CI gates on tests, lint, audit |
| NFR-DOC-01 | Specs (formats, vectors) versioned and independent of implementation |
| NFR-ACC-01 | WCAG 2.2 AA target for core UI flows (Phase 5) |
| NFR-PORT-01 | Runs on Linux, macOS, Windows (WSL2/Docker Desktop) dev machines |

## 3. User stories & acceptance criteria
| ID | Story | Acceptance criteria |
|---|---|---|
| US-1 | As an analyst I ingest `Security.evtx` and get a signed manifest | Given a file, when ingested, then SHA-256, Merkle root, manifest, signature and a custody event exist; manifest verifies with only the public key |
| US-2 | As a lead I detect modification | Given a flipped byte in stored artifact, verification fails and names the chunk index and byte range |
| US-3 | As an auditor I verify custody | Deleting, reordering, editing or truncating events (with local head reference) is detected per doc 04 §11 |
| US-4 | As an analyst I see a unified timeline | Given EVTX+Sysmon from one host, events are ordered by UTC time with provenance links; each opens the raw record |
| US-5 | As an analyst I ask "what happened with powershell.exe on HOST1 between t1 and t2" | Finding cites only retrieved events; fabricated ID causes rejection; no-evidence query returns abstention |
| US-6 | As a lead I share one artifact | Package contains artifact + manifest + proof to signed set root; recipient verifies offline; unrelated artifacts absent |
| US-7 | As an analyst I reproduce a result | Re-running parse with same version yields identical event IDs/hash; AI run record shows model digest, prompt version, inputs hash |
| US-8 | As a consultant I draft a §63 annex | Output is clearly DRAFT, unsigned, lists hash values and metadata, has blank signatory fields |

## 4. MVP boundary
MVP = all **M** items. **S** items are attempted only after M items pass gates. **D** items must not leak into the schema in ways that block later work, but no code is written for them.

## 5. Deferred functionality
Disk imaging, RAM acquisition, autonomous agent, live triage, Volatility 3, YARA automation, multi-tenancy, blockchain, e-signing, cross-agency intelligence, Prefetch/MFT parsers (post-MVP parser plugins), Hayabusa/Sigma enrichment adapter.
