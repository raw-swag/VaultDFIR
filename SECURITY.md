# Security Policy

## Reporting a Vulnerability

Do **not** open a public GitHub issue for suspected security vulnerabilities.

Please report security issues privately to the project maintainers (replace with
verified contact address before public release):

- Email: `security@vaultdfir.example` *(placeholder — replace before release)*
- Include: affected component, reproduction steps, impact assessment, and any
  suggested fix.

We will acknowledge receipt within 72 hours and coordinate a fix and disclosure
timeline.

## Evidence-Handling Warning

- **Never commit real digital evidence**, customer data, personally identifiable
  information (PII), signing keys, or `.env` secrets to this repository.
- Use only synthetic or explicitly authorised lab datasets for development and
  testing (documented with provenance in `datasets/PROVENANCE.md`).
- Originals are write-once; never modify evidence files in place.
- Never run untrusted or suspected malware files on a developer host outside an
  isolated, network-disabled sandbox.
