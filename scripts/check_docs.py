#!/usr/bin/env python3
"""Documentation consistency check for the architecture stage (not application code)."""
import re, sys, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
required = ["CLAUDE.md","PROJECT_STATE.md","DEVELOPMENT_GUIDE.md","API_CONTRACTS.md"] + [f"docs/{n}" for n in [
 "00-PRODUCT-CHARTER.md","01-RESEARCH-AND-MARKET-VALIDATION.md","02-PRODUCT-REQUIREMENTS.md","03-SYSTEM-ARCHITECTURE.md",
 "04-CRYPTOGRAPHIC-ARCHITECTURE.md","05-DATA-AND-DATABASE-DESIGN.md","06-FORENSIC-PIPELINE.md","07-LOCAL-AI-ARCHITECTURE.md",
 "08-API-AND-INTEGRATION-CONTRACTS.md","09-SECURITY-AND-PRIVACY-THREAT-MODEL.md","10-TESTING-AND-EVALUATION.md",
 "11-IMPLEMENTATION-ROADMAP.md","12-ARCHITECTURE-DECISIONS.md"]]
errs = []
text = {}
for f in required:
    p = root/f
    if not p.exists(): errs.append(f"missing: {f}"); continue
    text[f] = p.read_text()
    if len(text[f]) < 800: errs.append(f"suspiciously short: {f}")
alltext = "\n".join(text.values())
# ADR references resolve
adr_defined = set(re.findall(r"^## ADR-(\d{3}):", text.get("docs/12-ARCHITECTURE-DECISIONS.md",""), re.M))
adr_refs = set(re.findall(r"ADR-(\d{3})", alltext))
for r in sorted(adr_refs - adr_defined): errs.append(f"ADR-{r} referenced but not defined")
# spec identifiers used consistently
spec_ids = ["vdf-manifest/1","vdf-merkle-sha256-v1","vdf-custody/1","vdf-checkpoint/1","vdf-keyreg/1","vdf-set/1","vdf-package/1"]
for s in spec_ids:
    if s not in text.get("docs/04-CRYPTOGRAPHIC-ARCHITECTURE.md","") and s != "vdf-package/1":
        errs.append(f"spec id not defined in doc 04: {s}")
    if s not in alltext: errs.append(f"spec id unused: {s}")
# forbidden claims must only appear in negated/forbidden context
for bad in ["guaranteed admissib","100% tamper detection","zero hallucination"]:
    for f,t in text.items():
        for m in re.finditer(bad, t, re.I):
            ctx = t[max(0,m.start()-120): m.end()+60].lower()
            if not any(w in ctx for w in ["never","not ","reject","no ","claim","without","forbid","disput","contradict","unsupported"]):
                errs.append(f"possible unsafe claim in {f}: ...{ctx.strip()}...")
# internal doc links "doc NN" point to existing docs
for m in set(re.findall(r"doc (\d{2})", alltext)):
    if not any((root/"docs").glob(f"{m}-*.md")): errs.append(f"'doc {m}' referenced but no such file")
# mermaid blocks balanced
for f,t in text.items():
    if t.count("```") % 2: errs.append(f"unbalanced code fences: {f}")
# phases present in roadmap and CLAUDE
for n in range(1,7):
    if f"Phase {n}" not in text["docs/11-IMPLEMENTATION-ROADMAP.md"]: errs.append(f"roadmap lacks Phase {n}")
print(f"files checked: {len(text)}; ADRs defined: {len(adr_defined)}; ADR refs: {len(adr_refs)}")
if errs:
    print("FAILURES:"); [print(" -",e) for e in errs]; sys.exit(1)
print("OK: documentation consistency checks passed")
