# Hybrid human/AI access continue prompt

Goal: when a public page shuts out automated readers (Reddit listings, bot checks, login walls), the work keeps going inside the site's terms. The agent asks Mark to look at the page in his own browser and save it or take a screenshot. A watcher picks up the file from his Downloads or Screenshots folder as it lands (no renaming needed), matches it to the open request and extracts the content. The agent opens and saves pages itself only where the site's terms allow automated access. Fetchwright gets this first, then the plugins that read the web.

Trigger case (2026-11-20): the technique-harvest top-20 run on r/aivideomaking. The month's top-posts feed returned 404 "Not Found" 12 times in 18 minutes. Fetchwright got a bot check on www.reddit.com and a login wall on old.reddit. The thread pages themselves were readable. Details: `D:/m4bwa/Claude/Projects/Ai/technique-harvest/ai-docs/log.md` (2026-11-20 lines).

Work in a worktree off `origin/main` of `D:/m4bwa/Claude/Projects/Ai/fetchwright`, one per session (Mark's global CLAUDE.md, "One worktree per session"). This file may sit uncommitted in the shared clone. Copy it into the first branch and commit it there.

## 1. Load state
- Read `ai-docs/HANDOFF.md` in fetchwright, plus the end of `ai-docs/log.md`, `AGENTS.md`, `skills/fetchwright/SKILL.md` and `skills/fetchwright/scripts/fetchwright.py`. If HANDOFF.md has no "Hybrid access" section yet, this is the first session: add one.
- Skills to read before acting: chainwright (chain rules), releasewright (ship steps), quirkwright (wait loops and file writes on Windows), askwright (requests to Mark), and readwright and everscout where step 4 touches them.
- Read any askwright answer set that HANDOFF.md names (`ask.py read`), act on it, then consume it.

## 2. Rules that hold throughout
- **Stay inside the terms; never evade.** "Not getting banned" means keeping within the site's terms and rate limits. It never means hiding from them. Never rotate IPs, user agents or accounts to dodge a limit. Never solve or bypass a CAPTCHA or bot check. Never log in with automation, and never script Mark's logged-in session on a site whose terms forbid automated access. Stop on a 403 or a repeated 404, and back off on a 429.
- **A person looking at a page is not scraping.** Mark viewing a page and saving it or taking a screenshot for his own research is normal use. The agent then reads a local file. That is the fallback for sites whose terms forbid automated access.
- **The agent fetches only where a site allows it.** Keep a sourced, dated per-site policy table (step 3). Each row says what is allowed: official API or feed, plain fetch, Gemini URL context, the agent driving Chrome, or human capture only. When the terms are unclear, use human capture.
- Fetchwright is public: no personal paths, names or folders in the repo. Inbox folders come from a config file or environment variables. Mark's values (`D:/m4bwa/Downloads`, `D:/m4bwa/OneDrive/Pictures/Screenshots`) go only in his local config.
- Never delete or rename Mark's files where they landed. Copy a processed file into an archive folder with a JSON sidecar and leave the original. Moving it is allowed only if the config says so.

## 3. Order of work
1. **Research (sources dated, in `ai-docs/notes/`):**
   - Terms on automated access for Reddit, X, YouTube, Discord (web), Civitai, Hugging Face, GitHub and Hacker News, each with a primary source and date. Note what each offers officially (API, RSS, data export).
   - The formats a browser saves: Chrome's "Webpage, Single File" (.mhtml), "Webpage, Complete", the SingleFile extension, and print to PDF. Find out which keep a Reddit listing's post data. New Reddit's HTML carries `shreddit-post` elements with permalink, score and comment-count attributes; check this on a saved page.
   - Screenshot reading: the agent's own image Read (vision) versus local OCR (Windows.Media.Ocr from PowerShell; Tesseract optional). Compare cost and accuracy on a full-page listing screenshot.
   - Full-page capture without extensions (Chrome DevTools "Capture full size screenshot").
   - Whether the Chrome extension that blocks reddit.com for the agent also affects Mark's own browsing (it shouldn't).
2. **Design, then decide:** write a decision record covering the request queue, the inbox watcher, matching, extractors, the access ladder and the policy table. Proposed shape, to be checked against the research:
   - `fetchwright ask <url> --why "<task>"` adds a request to a queue (JSON under the user data dir) and prints, for Mark, the clickable URL and what to save ("Save as > Webpage, Single File" or "full-page screenshot"). With several URLs it writes one askwright page listing them. If PushNotification exists, use it to tell Mark.
   - `fetchwright inbox watch [--since T] [--until-done]` polls the configured folders for new .mhtml/.html/.htm/.pdf/.png/.jpg/.webp files. Polling is stdlib only, no watchdog dependency. It waits until a file's size stops changing (Chrome writes .crdownload first). It matches a file to an open request by the URL inside the file (the MHTML Content-Location header, a saved HTML canonical link or `<!-- saved from url=`), then by page title, then by timing and order for screenshots. Anything it cannot match is listed, never guessed.
   - `fetchwright inbox read <file>` runs the extractors. Site extractors: a Reddit listing gives id, title, score, comments, flair, permalink and date; a Reddit thread gives the post and comments; a generic fallback gives the article text. Screenshots return an image the agent reads itself, with OCR text when it's available. Output is the same JSON shape as `read --json`, so callers stay the same.
   - Access ladder for `read`: the official feed or API where allowed → a plain fetch → Gemini URL context → the agent's own Chrome where the policy table allows it → `ask` (human capture). Each step is logged in the output, so callers see which route produced the text.
   - Rate guard: a per-host minimum gap and back-off stored on disk, shared across processes. On a repeated 404 or a 403, stop and switch to human capture.
3. **Build** in the worktree, with tests that need no network: fixture MHTML and HTML files (saved by Mark, or made from synthetic markup; never commit a copy of real user content beyond a minimal structural fixture), matching cases, a partial-download case, and an unmatched-file case. Keep the size budget (`python scripts/budget.py`). Update SKILL.md, the README, the CHANGELOG and the evals (a trigger case: "reddit blocked the listing, can I just save the page for you").
4. **Related plugins (each in its own worktree and PR):**
   - everscout: in kb/platforms.md and the conduct rules, use human capture as the route for gated platforms. A scan can queue `fetchwright ask` requests instead of dropping a source.
   - readwright: check whether rw.py already reads .mhtml. If not, add MHTML (stdlib `email` parser) so saved pages also open as documents.
   - technique-harvest `ai-docs/method.md` (not a plugin, a project): when the shortlist feed fails, the route is `fetchwright ask` for the top-of-month page plus `inbox watch`. Save the extracted listing as `feeds/<sub>-top-month.json`, and teach `scripts/list_feed.py` to read it.
   - quirkwright: add a line only if the watcher shows a Windows quirk (OneDrive placeholders, locked files).
5. **Live test with Mark (a stop point; ask once, on an askwright page):** start `inbox watch`, then ask him to open `https://www.reddit.com/r/aivideomaking/top/?t=month`, scroll until about 25 posts have loaded, and save it as a single file (and, as a second test, take a full-page screenshot). Pass: the 20 best technique posts are extracted with permalinks, and each thread is then read by `fetchwright read` (thread pages worked). Then hand the shortlist to technique-harvest. Its top-20 run on r/aivideomaking continues from its own continue prompt, not here.
6. **Ship** by the rules in Mark's global CLAUDE.md, using releasewright. A new command is an addition, not a change to the public API, but releasewright's risk list decides. Tag and release, update the installed plugin, and update the wiki (wikiwright). No registry publishing.

After each step: update HANDOFF.md and add one dated line to fetchwright's `ai-docs/log.md`.

## 4. Stop points
- Anything that needs Mark's hands (the live capture in step 5) goes on one askwright page with full absolute paths and links. Keep building and testing on fixtures meanwhile.
- A site whose terms forbid automation: human capture only. Don't argue it case by case.
- Stop early if HANDOFF.md says `Hybrid access: finished` or everything left waits on Mark. Say what waits.

## 5. Hand over
When the work is shipped and the live test passes, set `Hybrid access: finished` in HANDOFF.md. If context runs low first, stop there. Either way, run the evergreen-wrapup skill (if installed), then update HANDOFF.md (step reached, open PRs, askwright set, worktrees left). Only then print, with a link to this file on the line above:
`Execute D:/m4bwa/Claude/Projects/Ai/fetchwright/ai-docs/plans/2026-11-20-hybrid-access-continue-prompt.md`
State goes in HANDOFF.md, never in this file.
