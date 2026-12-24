# Learnings: fetchwright

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md. Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first, by meaning: add / update / retire / none. Trigger and Hypothesis are required. Promote after three confirmations; retire when harmful > helpful.

## Active

### L-008 · 2026-12-20 · `ufdc-direct-pdf-path`: UF Digital Collections pages are script-built; fetch the file store
- Trigger: 2026-12-20: record pages and the search of ufdc.ufl.edu returned no links to a plain fetch (the front end builds them in script), so the PDF of a dissertation seemed unreachable.
- Hypothesis: the files sit in a static store whose path is the record id split into pairs.
- Rule: for record UFE0012345 volume 00001 the folder is https://ufdcimages.uflib.ufl.edu/UF/E0/01/23/45/00001/, and UF theses are named SURNAME_INITIAL.pdf. Guess that, check that the response is application/pdf and starts with %PDF, and read the title page before calling it the right file. A web search on the title finds the record id.
- Evidence: the dissertation opened from that path, 2026-12-20
- Scope: global
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-20

### L-001 · 2026-10-15 · `recitation-block-on-verbatim-pages`: ask pages for a digest, not a copy
- Trigger: live run, 2026-10-15: "copy every paragraph word for word" of a Wikipedia article drew HTTP 400 "Request blocked due to copyright/recitation content"; the softer first wording returned only the opening paragraphs.
- Hypothesis: Gemini's recitation filter stops long verbatim output of indexed text; short comments pass.
- Rule: pages default to a digest; `--verbatim` retries as a digest when blocked; never present a digest as quotes.
- Evidence: R-20261015-3, C-20261015-1, confirmed 2026-10-15
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-15

### L-002 · 2026-10-15 · `handles-leak-as-comment-text`: drop lone tokens before anything reaches a note
- Trigger: Stage 1, 2026-10-15: 20 of 381 comments Gemini returned were a commenter's username, mostly in a video post's thread.
- Hypothesis: the page parse sometimes takes the author line for the comment body.
- Rule: drop any comment that is one token of username shape (`[A-Za-z0-9_-]{3,24}`, optional `u/`); a lone word goes too, which costs nothing a note could use.
- Evidence: R-20261015-1, C-20261015-1
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-10-15

### L-003 · 2026-10-15 · `flash-overloaded-plain-calls-fine`: a model can answer `check` and still 503 on URL context
- Trigger: 2026-10-15 evening: `check` showed gemini-3.8-flash answering in 5.3 s, then three URL context reads got 503 or a dropped connection from it within minutes.
- Hypothesis: Google sheds load per request kind; tool calls are heavier.
- Rule: keep a fallback model in every read; a passing `check` does not prove reads will go through the first model.
- Evidence: T-20261015-1
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-10-15

### L-004 · 2026-10-16 · `free-tier-20-a-day-on-flash`: the first model's daily quota stops the whole route
- Trigger: everscout's first live run through fetchwright, 2026-10-16 01:56 UTC: HTTP 429 "Rate limit exceeded for model gemini-3.8-flash (limit: 20 requests per day on Free Tier). Please retry in 22h3m56s", after about 25 calls that day (Stage 1, tests, smoke runs, four everscout reads).
- Hypothesis: free-tier quotas are per model and per day; gemini-3.5-flash-lite has its own, larger bucket (a forum says 500, unverified). Because every read tries gemini-3.8-flash first and a 429 stops the run, its 20 a day caps the whole route.
- Rule: a quota 429 naming one model moves to the next model (owner agreed 2026-10-16, C-20261016-1); count calls against 20 a day while gemini-3.8-flash is first; honour the "retry in" time when every model is out.
- Evidence: everscout `ai-docs/research/2026-10-15-fetchwright-thread-reader-live.md`
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-10-16

### L-005 · 2026-10-16 · `long-thread-breaks-json`: a 183-comment thread came back unparseable
- Trigger: same run: a Reddit thread with 183 comments (plus 18 collapsed) took 79 s and returned "the model's answer was not the JSON asked for".
- Hypothesis: the answer was cut off at the output limit; unverified, since the caller kept no `unparsed` text.
- Rule: for threads over about 100 comments pass `--max-comments 100` and see if it reads; record the outcome here.
- Evidence: everscout `ai-docs/research/2026-10-15-fetchwright-thread-reader-live.md`
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-10-16

### L-006 · 2026-11-21 · `old-reddit-retrieval-error`: old.reddit.com failed where www.reddit.com read
- Trigger: `read` on an old.reddit.com thread (r/aivideomaking 1y1zcbh) returned "retrieval: error ... NOT READ"; the same path on www.reddit.com read at once with all comments.
- Hypothesis: the service behind `read` handles the www form only and treats old.reddit.com as another site.
- Rule: give Gemini the www.reddit.com form of a Reddit URL (rewrite old./np./m. hosts) before calling a thread unreadable; worth doing inside fetchwright.py.
- Evidence: r/aivideomaking 1y1zcbh, 2026-11-21: an error on old., all comments on www.
- Also: there is no `thread` subcommand; `read` picks thread mode itself.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-21

### L-007 · 2026-12-14 · `browser-site-use-chrome-not-curl`: a Cloudflare challenge or JS search means drive Chrome, not give up
- Trigger: the robots file of citizenportal.ai allows ClaudeBot, but curl got Cloudflare's "Just a moment" page. The agent called the site unreadable and asked how to go on. Claude in Chrome read the same pages at once, and the site's search worked only when typed into its box (the `?q=` address alone shows no results).
- Hypothesis: the challenge asks for a real browser, not for permission, and a page that a script builds is empty without one.
- Rule: when a site's robots file allows Claude and a plain fetch gets a challenge page or an empty shell, read it through Claude in Chrome (navigate, get_page_text, type into the search box) before reporting it blocked. Never solve or bypass a CAPTCHA; a challenge that clears by itself in a real browser is not one. The API or RSS feed of a host that is on hold is the same host; a sister or mirror site run by someone else is not, and gets its own robots check.
- Evidence: the same pages by curl and in Chrome, 2026-12-14
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-14

### L-008 · 2026-12-24 · `robots-before-rendering`: read robots.txt before opening an empty shell in a browser
- Trigger: a text fetch of a shop page returned only its title, so the agent rendered it with a local headless Chrome (`--headless=new --dump-dom`) and got the full text. The site's robots file, read afterwards, disallows that path and one more it had rendered, for Claude's agents by name.
- Hypothesis: a page that is merely empty looks like a technical problem, so the permission question of L-007 `browser-site-use-chrome-not-curl` was never asked.
- Rule: an empty shell is no permission. Get `/robots.txt` first (one plain GET) and look up the exact path for Claude's agents. Allowed: `pagedata.py`, then a browser; with no browser tool connected, `chrome --headless=new --user-data-dir=<new folder> --virtual-time-budget=15000 --dump-dom URL` prints the rendered page. Disallowed: do not render it; use another source or ask the user to paste the page.
- Evidence: three pages rendered, 17,000 to 27,000 characters each against a 64-character fetch, 2026-12-24; two of them disallowed
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-24
