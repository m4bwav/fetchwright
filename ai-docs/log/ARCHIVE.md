# Log

Append-only. One line per operation: `## [YYYY-MM-DD] op | title` where op is one of add, update, supersede, verify, verify-failed, prune, handoff, index. Newest at the bottom. Never edited, only appended; this is the history the entries themselves do not carry.

## [2026-10-15] init | scaffolded
## [2026-10-15] add | solution: Word-for-word page copies are blocked as recitation; ask for a digest
## [2026-10-15] add | decision: fetchwright as a standalone public plugin with a stdlib CLI
## [2026-10-15] handoff | 0.1.0 built and pushed; CI green; installed fetchwright@mark-local; everscout PR #18 merged; evals and wiki open
## [2026-10-15] add | v0.1.0 released; wiki written and live (9 pages, verified against the tag through an API stand-in); README budget table fixed; --json cut found (0.1.1 candidate)
## [2026-10-15] index | rebuilt (4 entries)

## [2026-10-16] build | a 429 on one model's quota moves to the next model (PR #2, merged, unreleased)
everscout's first live run hit the free tier's 20-a-day limit on gemini-3.8-flash and fetchwright stopped although flash-lite had quota. Mark agreed to fall through on a per-model quota 429. Lessons L-004 and L-005 (PR #1). everscout runs this clone through its `fetchwright.cli` config until a 0.2.0 release, which needs Mark's go-ahead.
## [2026-10-16] release | fetchwright 0.2.0: the quota fall-through (PR #2), every version field bumped, README budget table refreshed (all green); released on the owner's go-ahead
## [2026-10-16] update | wiki updated for 0.2.0 (Versions page, the 429 quota fall-through on Commands, How pages are read, Recipes and FAQ, budget output, footer); installed plugin updated to 0.2.0
## [2026-10-15] index | rebuilt (4 entries)

## [2026-11-11] docs | Works with section
README gained a Works with section (everscout, tokenwright, madnesswright); the wiki gained a Works-with page linked from the sidebar and Home. Each entry describes a handoff found in the skill files on one side or the other.

## [2026-11-15] fix | --json under --max-chars (0.2.2)
`--json` output was cut as a string at `--max-chars`, giving broken JSON. `fit_json` now shortens text, body and comment text inside the object and flags `"truncated": true` with `chars_before_truncation`. Test `test_json_max_chars_keeps_valid_json`; 40 tests pass. Released 0.2.2.
- 2026-11-17: yt.py clip timed out on an 8-minute span (600 s); now exits with advice. Captions 429 on every video today.
- 2026-11-20 · Hybrid human/AI access planned (Reddit listing 404 + antibot): continue prompt ai-docs/plans/2026-11-20-hybrid-access-continue-prompt.md (uncommitted in shared clone; first session commits it on its branch).
