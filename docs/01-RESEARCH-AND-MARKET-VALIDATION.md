# 01 — Research & Market Validation

**Audit date:** 2026-12-20. **Method:** each material claim in Documents A and B was traced to a source via web search in this session. "Verified" = original or reputable source located and the claim matches. Official Indian statute text was read only through reproductions/secondary sources in this session; **official gazette/India Code text must be re-fetched before implementation (Phase 6 gate).**

## 1. Summary of the two input documents
- **Document A** — *Product Discovery & Technical Strategy*: compares four problem areas, scores three product options (VaultDFIR 83.5/90), proposes FastCDC+BLAKE3 Merkle ledger, Ed25519, RFC 3161, local 4-bit SLM, BSA §63 certificate generation, 12-week Rust-agent MVP.
- **Document B** — *Market Limitations & Novel Architecture*: competitor limitation matrix, four pillars, Blue Ocean framing, 16-week roadmap including endpoint agent, multi-tenant vault, "zero-click eSigned certificates" and automated CERT-In reporting.
- **Authority:** both are research inputs. Where this audit disagrees, this repository's docs win.

## 2. Research Validation Matrix
Status: **V** Verified · **P** Partially verified/misstated · **U** Unverified · **D** Disputed/contradicted · **R** Rejected as engineering basis.

### 2.1 Market claims
| # | Claim (source doc) | Original source | Status | Engineering implication |
|---|---|---|---|---|
| M1 | "97% of modern cases involve digital evidence" (A, B) | Cellebrite 2026 Industry Trends Report (PR Newswire 2026-02-05): **97% of investigators cite smartphones as top evidence source**; separately 97% of agency managers say communities expect digital evidence in most cases. Survey of 1,200 practitioners, 63 countries | **D** (misquoted) | Never cite as "97% of cases". Vendor survey; use only as context |
| M2 | "67% of agencies rely on portable hard drives to share evidence" | Cellebrite report page ("Sixty-seven percent of agencies still rely on portable hard drives…"); press release says "two-thirds" | **V** (vendor survey, self-interested: Cellebrite sells Guardian) | Motivates problem; not India-specific; validate in interviews |
| M3 | Commercial suites cost $10k–$30k per seat/year | No primary pricing source found | **U** | Treat as assumption; do not publish number |
| M4 | "47% of small orgs have zero security budget" (StrongDM/CrowdStrike) | Not traced | **U** | Exclude from charter and marketing |
| M5 | FBI IC3 2025 totals ($20.877B etc.) | Not checked this session | **U** | Irrelevant to MVP; excluded |
| M6 | Shufti Pro +3,892%, iProov +741% (deepfake/KYC) | Not traced; off-scope (Option B) | **U** | Excluded |
| M7 | Scoring matrix "83.5/90" | No methodology | **R** | Ignore; our segment scoring is explicitly judgemental |

### 2.2 Competitor claims
| # | Claim | Source checked | Status | Implication |
|---|---|---|---|---|
| C1 | Cellebrite/Guardian etc. are "desktop-bound, no web-native collaboration" | Cellebrite 2026 release: Guardian is an evidence & case-management platform; Cellebrite technology offered in cloud, on-prem and hybrid | **D** (stale for Guardian) | Don't position against "desktop-only"; position on cost, openness, self-host, verifiability |
| C2 | DFIR-IRIS is AGPL; has only SHA-256 tagging; no AI; relies on manual uploads | iris-web README: **LGPL-3.0**; dfir-iris.org shows v3.0.0 with alerts, timelines, evidence, war rooms, audit trail; community fork IRIS-NG (LGPL-3.0) adds local-LLM assistant, evidence inventory with custody lifecycle, "sourced claims, deterministic checks" | **D** | Plan an IRIS integration adapter; differentiation must be cryptographic verifiability + validated grounding + selective disclosure |
| C3 | Velociraptor lacks chain-of-custody features; AGPL | Not re-checked this session | **U** | Phase-3 task: read current Velociraptor docs before any "lacks X" statement |
| C4 | No OSS tool offers hash-linked custody with Ed25519 manifests | ReconKit 0.2.0 (PyPI) offers append-only hash-linked ledgers, Ed25519-signed manifests, and an IRIS adapter (for web evidence) | **D** | Our novelty is the combination, not the primitive |
| C5 | Cloud LLMs "violate GDPR/DPDP" (Panorama Journals) | Not traced | **P** | Accurate framing: sending personal data to third parties needs lawful basis/processor terms; local-by-default is a risk-reduction design, not a legal necessity |

### 2.3 Technical claims
| # | Claim | Source | Status | Implication |
|---|---|---|---|---|
| T1 | ForensicLLM = 4-bit quantized LLaMA-3.1-8B fine-tuned for DF; BERTScore F1 0.9232, BGE-M3 0.9091 | Sharma et al., DFRWS EU 2025, *FSI: Digital Investigation* 52 (2025) 301872, DOI 10.1016/j.fsidi.2025.301872. Fine-tuned on **Q&A from forensic research papers and curated artifacts**; reported gains over base 4.06% / 5.43% / 15.79% (BERTScore F1 / BGE-M3 / G-Eval) and 86.6% source-attribution accuracy (LSU thesis) | **P** (existence V; specific absolute scores U; task mismatch) | It answers forensic *knowledge* questions with literature citations — it was **not** shown to build timelines from EVTX. Do not depend on it. Evaluate general instruct models + retrieval + validators on our own tasks |
| T2 | ForensicMerkle-Cloud/SAMHT: 1,850 MB/s, 14.8 ms localization, 2.4 KB proofs | Could not locate the cited publication | **U** | Not a product target. Hardware-dependent; own benchmarks only |
| T3 | Merkle proof "<640 B for 1,000,000 files" | Arithmetic: ⌈log₂ 10⁶⌉ = 20 hashes × 32 B = 640 B | **V** (math) | OK for set-level proofs. For chunk proofs the size follows tree depth; a 10 GiB file at 1 MiB chunks ≈ 14 hashes ≈ 448 B — the "≤2.4 KB for 10 GB" claim is unexplained |
| T4 | Pintea & Buculea (RSIS IJRSI vol.13 iss.10, 2026): append-only ledger, SHA-256 chain, signatures, third-party timestamps, Merkle for minimisation; +0.75–0.80 s/GiB; 0.19 ms/record verify; 100% detection with independent third party | Paper located at rsisinternational.org | **P** (exists; Python prototype on **synthetic data**; scope-limited) | Supports the design pattern, not a "100% guarantee" |
| T5 | "External anchoring achieves 100% detection of truncation/rewrites" | As T4 | **R** as general claim | Truncation after the last witnessed checkpoint is undetectable; see doc 04 §11 |
| T6 | FastCDC + parallel BLAKE3 required for tamper localization | — | **R** | CDC solves deduplication, not integrity. Fixed-size chunks give simpler, reproducible localization. FastCDC deferred (ADR-003) |
| T7 | Blockchain anchoring needed | — | **R** | RFC 3161 + independent witnesses first (ADR-009) |
| T8 | RAG + SLM "eliminates hallucinations" (B) | — | **R** | Never claimed. Validators + abstention + measurement (doc 07) |
| T9 | Rust `evtx` parser: safe Rust, Apache-2.0/MIT, Python bindings on PyPI (`evtx`) | github.com/omerbenamram/evtx; pyevtx-rs | **V** | Selected EVTX parser (ADR-012). Its own "650× faster" benchmark is irrelevant to us |
| T10 | AI evidence handling: log all AI actions, keep analyses repeatable/verifiable by hand, never alter source | Europol 2026 gap analysis as relayed by CMS (2026-12-10), secondary | **P** (secondary) | Supports AI governance rules; fetch primary Europol report in Phase 4 |

### 2.4 Legal claims (Indian law) — **must be revalidated by counsel**
| # | Claim | Source | Status | Implication |
|---|---|---|---|---|
| L1 | BSA 2023 replaced the Evidence Act w.e.f. 1 July 2024; §63(4) requires a Schedule certificate | Multiple legal commentaries; Schedule text (bare-act reproduction) | **V** | Official text to be pinned in Phase 6 |
| L2 | Schedule: **Part A** by the party/person in charge, includes **hash value** (hash report enclosed); **Part B** by an **expert** | Schedule text; Supreme Court coverage | **V** | Annex drafter pre-fills data fields; humans complete/sign |
| L3 | Supreme Court upheld §63(4) validity (*Pune Bar Association v. Union of India*, 2026) and held Part B may be signed by a person with specialised skill in computer science/cyber forensics, **not only** §79A-notified examiners | LiveLaw (judgment PDF 2026-05-27), JSA Prism (June 2026), SCC Online, Verdictum | **V (secondary)** | Read the judgment itself; counsel to confirm scope. Do not describe any user as "qualified expert" automatically |
| L4 | Schedule hash algorithms: MD5/SHA-1/SHA-256 recognised | LiveLaw article | **P** | SHA-256 primary (good); never use MD5/SHA-1 as primary |
| L5 | BSA certificate requires **geolocation, MAC address, GPS, eSign, 16-digit SID**; "Draft eSakshya Rules 2025" | eSakshya is an **NIC mobile app/portal for police** (NIC, PIB). A 16-digit SID and e-signed §63(4)(c) certificates appear in the **Delhi "eSakshya Management Guidelines, 2025"** for that app | **D** (conflated) | Not requirements for a third-party vault. No GPS/MAC collection by default; only if policy requires and justification is recorded |
| L6 | "Zero-click eSigned legal certificates" | — | **R** | Contradicts the two-person certificate structure. Draft-only (doc 12 ADR-017) |
| L7 | CERT-In Directions 28 Apr 2022 (s.70B(6) IT Act): report listed incidents within **6 hours of noticing**; keep ICT logs **180 days within Indian jurisdiction**; NTP sync | PIB release (28 Apr 2022); law-firm analyses; effective 27/28 Jun 2022; FAQs (18 May 2022) soften log-location | **V** | Obligations fall on the *covered entity*; we draft reports and show timers, a human submits via CERT-In's channel. Re-fetch current form fields |
| L8 | DPDP Act 2023 constraints | Not re-verified; rules' commencement status unknown | **U** | Privacy-by-design only; counsel review before any compliance claim |

## 3. Competitor landscape (current-state, with confidence)
| Tool | Role | Relevant strengths | Our stance |
|---|---|---|---|
| Cellebrite Guardian / Magnet / EnCase | Commercial suites & evidence mgmt | Deep device extraction, court familiarity | Don't compete; export-compatible hash reports |
| Velociraptor | Collection/hunting | VQL, fleet hunts, offline collectors | Future import adapter (offline collector zips) |
| DFIR-IRIS (+IRIS-NG) | Case mgmt (LGPL-3.0) | Alerts, timelines, evidence, war rooms; fork adds local AI | Integrate (register evidence/findings); don't rebuild case mgmt breadth |
| Plaso / Timesketch | Timelining/collab (Apache-2.0, not re-checked) | Mature parsers, scale | Import/export adapters; we parse only EVTX/Sysmon in MVP |
| Autopsy | Disk forensics | Broad artifact modules | Out of scope |
| ReconKit | Evidence preservation toolkit | Hash-linked ledger + Ed25519 manifests (web evidence) | Prior art; interoperate where sensible |

## 4. Verified vs unsupported market gaps
**Supported gap (needs interview validation):** small teams lack an *affordable, self-hosted* workflow where parsed findings are cryptographically tied to preserved originals and shareable with minimal disclosure.
**Unsupported gaps (removed):** "no web UI", "no chain of custody", "no local AI", "pass/fail only integrity" as universal statements.

## 5. Differentiation to test, not assume
H1 consultants will pay/adopt for verifiable packages; H2 clients/insurers/courts actually run independent verification; H3 analysts trust validated AI findings; H4 §63 annex drafting saves measurable time.

## 6. Customer discovery plan
- **Targets:** 12+ interviews (6 independent/small-IR, 3 university IT-security, 2 MSSP IR leads, 1 legal-tech/lawyer familiar with §63).
- **Recruiting:** founders' institution, DFIR community channels (local chapters, conferences), LinkedIn outreach, CERT-In empanelled auditor networks.
- **Guide:** reuse the 15-question guide from Document A, with edits: remove leading questions (Q10, Q11 presuppose value), add "show me your last report's evidence section", "what did a client/court question?", "what would you refuse to upload to an AI?".
- **Evidence standard:** record verbatim quotes; tag each assumption H1–H4 as supported/refuted; do not count enthusiasm as demand — count commitments (pilot slot, sample data, intro).
- **Exit criteria:** ≥3 pilot commitments, ≥2 refutation attempts documented, segment decision (A-001) confirmed or changed via ADR before Phase 5.

## 7. Sources (consulted 2026-12-20)
| Topic | URL | Date / notes |
|---|---|---|
| Cellebrite 2026 report release | https://tools.prnewswire.com/en-us/live/20823/release/20260205EN76827 | 2026-02-05 |
| Cellebrite report page | https://cellebrite.com/en/insights/industry-report/ | 2026 |
| BSA Schedule (bare act reproduction, secondary) | https://www.advocatekhoj.com/library/bareacts/bharatiyaaakshya2023/b.php | verify vs official text |
| *Pune Bar Association v. UoI* (judgment copy) | https://www.livelaw.in/pdf_upload/2026/05/27/pune-bar-association-v-union-of-india-676590.pdf | 2026-05-27 |
| JSA Prism analysis | https://www.jsalaw.com/wp-content/uploads/2026/06/JSA-Prism-Dispute-Resolution-June-2026-Electronic-Evidence.Final_.pdf | 2026-06 |
| SC upholds §63(4) | https://www.livelaw.in/top-stories/supreme-court-rejects-challenge-to-s634-bsa-mandating-hash-value-disclosure-for-electronic-evidence-535950 | 2026 |
| eSakshya (NIC) | https://informatics.nic.in/files/websites/april-2025/esakshya.php | 2025-04 |
| eSakshya Delhi guidelines summary | https://www.legal500.com/intelligence/india/privacy/guidelines-on-esakshya | 2025 (secondary) |
| MHA/PIB eSakshya | https://pib.gov.in/PressReleasePage.aspx?PRID=2152496 | 2025 |
| CERT-In Directions | https://pib.gov.in/PressReleasePage.aspx?PRID=1820904 | 2022-04-28 |
| CERT-In Directions PDF | https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf | listed in secondary source; not fetched |
| ForensicLLM paper | https://dfrws.org/wp-content/uploads/2025/03/ForensicLLM-A-local-large-language-mod_2025_Forensic-Science-International-.pdf | 2025-03-24 |
| ForensicLLM thesis | https://repository.lsu.edu/gradschool_theses/6059 | 2024 |
| Pintea & Buculea | https://rsisinternational.org/journals/ijrsi/uploads/vol13-iss10-pg1083-1105-202611_pdf.pdf | 2026 |
| EVTX parser | https://github.com/omerbenamram/evtx ; https://github.com/omerbenamram/pyevtx-rs | licence Apache-2.0/MIT |
| DFIR-IRIS | https://github.com/dfir-iris/iris-web/blob/master/README.md ; https://dfir-iris.org/ | LGPL-3.0; v3.0.0 |
| IRIS-NG | https://github.com/zach115th/iris-ng/wiki/Home | community fork, 2026 |
| ReconKit | https://pypi.org/project/reconkit/0.2.0/ | 2026 |
| AI-in-evidence note (Europol via CMS) | https://cms.law/en/hrv/publication/cms-international-disputes-digest-2026-winter-edition/when-cyber-evidence-gets-complicated-ai-dark-web-intelligence-and-third-party-cyber-experts-in-disputes | 2026-12-10 (secondary) |
| Standards to pin in Phase 1 (not re-fetched) | RFC 6962/9162, 8032, 8785, 3161, 9457; DSSE v1 spec; ISO/IEC 27037:2012 (paywalled); NIST SP 800-86 | |
