# Changelog

Plugin versions, newest first. Skill-level changes are in each skill's `CHANGELOG.md`; the session log is `ai-docs/log.md`.

## 0.4.2 · 2026-12-30

- The reference now says what a "main content" filter loses. On 19 pages, crawl4ai's filter (https://github.com/unclecode/crawl4ai) kept 80 of 97 facts with its default settings and 53 with the settings its docs show; most facts lost at the defaults went with two tags, `aside` and `form`. When a fact is missing from filtered text, fetch the page unfiltered before you say the page lacks it.
- Before an empty page is rendered in a browser, its path is looked up in the site's robots.txt; a disallowed page is not fetched by another route.
- The README tells how to install the plugin in Google Antigravity.

## 0.4.1 · 2026-12-23

- `fetchwright.py --version`, its JSON record and its User-Agent say the plugin's version again. They had stayed at 0.2.3 since 2026-12-05. A test now compares all seven places that carry the version.
- `yt.py --help` says what `read` and `clip` do and what each option takes. The four options of `fetchwright.py` that had no text have one.

## 0.4.0 · 2026-12-23

- New `pagedata.py`: reads the JSON a page carries in its HTML (JSON-LD, other JSON scripts, the Next.js stream) with one plain GET and no key. Text fetchers drop this data, so a barcode, a variant's SKU or a price's end date looks missing. `--find "gtin sand variant"` prints the entries that match best. Likely credentials are withheld by name, as a best effort. The skill tries it before Gemini when a fact is missing from the fetched text.

## 0.3.2 · 2026-12-05

- The size budget counts only what an agent reads. The installed-folder KB row is now "readable markdown in skills/, KB" (.md and .txt under skills/, evals and fixtures excluded; green 100, yellow 175, 65 KB today). Raw installed size, tracked repository size and the largest file under skills/, and fetchwright.py lines are info rows: printed, never yellow, red only past an accident ceiling (installed 5 MB, repository 20 MB, any file under skills/ 1 MB). No skill content changed.

## 0.3.1 · 2026-12-05

- Shorter always-loaded descriptions: fetchwright 901 to 608 characters, fetchwright-setup 873 to 616. Same trigger phrases and boundary clauses.

## 0.3.0 · 2026-11-17

- New `yt.py` for YouTube videos: `read` gives captions, chapters and description links as markdown with a `&t=` link on every paragraph (yt-dlp route, opt-in with `--route ytdlp` or `FETCHWRIGHT_YT_ROUTE=ytdlp`, because YouTube's terms ban automated downloads); `clip` asks Gemini about a span of up to two minutes and reads the screen as well as speech. Stops with advice on a 429 or a timeout, never retries.
- SKILL.md no longer says "not for YouTube".

## 0.2.2 · 2026-11-15

- `--json` with `--max-chars` no longer cuts the serialized JSON. The page text fields are shortened inside the object until it fits, and each shortened result carries `"truncated": true` and `"chars_before_truncation"`, so the output always parses. 40 offline tests.
- SKILL.md names everscout's invited-bot reader for Discord.

## 0.2.1 · 2026-10-31

- route.md: cache each page result by URL plus prompt hash with an expiry, so a same-day re-read costs no quota (guidance; the CLI is unchanged).

## 0.2.0 · 2026-10-16

- A 429 that names one model's own quota (the free tier gives `gemini-3.8-flash` 20 requests a day) moves to the next model, which is then used for the rest of the run; the run stops with exit 3 only when every model's quota is spent, or at any other 429. 39 offline tests.

## 0.1.0 · 2026-10-15

First release. Reads public web pages that refuse scripts, Reddit threads among them, through Gemini's URL context tool.

- `fetchwright.py check`: whether a Gemini API key is set and where it was found (never the key itself), and which models answer. `--no-call` sends nothing.
- `fetchwright.py read URL ...`: a Reddit or Hacker News thread comes back as its title, post and comments, word for word, with the poster's replies marked. Any other page comes back as a faithful section-by-section digest, because Gemini blocks long word-for-word copies as recitation. `--verbatim` asks for the exact text and falls back to a digest when blocked. `--json`, `--out`, `--max-comments`, `--max-chars`, `--save-raw`.
- Models: `gemini-3.8-flash`, then `gemini-3.5-flash-lite` on a 5xx, a 404 or a dropped connection. The run stops at a 429, and at 401, 402 or 403.
- Safeguards:
  - requests carry the URL context tool only, and the code refuses Google Search;
  - text without a successful retrieval is discarded;
  - removed-comment placeholders and lone usernames are dropped;
  - `store: false`, so the exchange is not kept;
  - the key comes from the environment and is never printed.
- Skills: `fetchwright` (when and how to read, how to read the result) and `fetchwright-setup` (the key, tiers, quotas, costs and free-tier privacy, with sources dated 2026-10-15).
- 37 offline tests, a live smoke test that skips without a key, a size budget checked in CI (all green), CI on Windows, macOS and Linux with Python 3.10 and 3.14.
