# Changelog: fetchwright-setup

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

### C-20261205-1 · 2026-12-05 · 0.2.3: description cut from 873 to 616 characters
- because: user request (token budget clean-up; the description is loaded in every session)
- files: SKILL.md (frontmatter description, metadata.version), evergreen.json (version)
- Same trigger phrases and boundary clause (tokenwright-catalog `tidy.py check`: no lost triggers).

### C-20261015-1 · 2026-10-15 · Created: the key and tier advisor
- because: user request (a setup advisor skill for the key, tiers, quotas and privacy, 2026-10-15), R-20261015-1, R-20261015-2, L-001
- files: SKILL.md, references/gemini-api.md
- Steps for finding, making, storing and checking a key without it entering the chat, and the tier, cost, quota and privacy facts with their sources.
