# EZAide: instructions for Claude

EZAide is a care checklist web app for families and caregivers looking after someone at home (meds, feeds, cleaning, supplies, who did what and when). It is built **iPad first** (landscape ~1080×810, portrait ~810×1080); phones second.

## Who you're working with

- The owner is **Zach**. He is not a developer. Act as his software engineer **and** product owner: be critical, point out problems and trade-offs, and **explain technical things step by step in plain language**.
- Keep replies short. Lead with what changed and what he needs to do. Show screenshots of UI changes (before/after) when you can.
- If a request is ambiguous and expensive to redo, ask one short question first. Otherwise build it and say which reading you took.

## Rule: no secrets or personal details, anywhere (both repos are public)

Both `zeke-care` and `ezaide` are **public**: every file, every old version and every commit message can be read by anyone, including bots that scrape GitHub for keys. So, in files, commit messages, PRs, issues and comments, **never** put:

- Keys, tokens, passwords or session cookies of any kind: Claude/Anthropic (`sk-ant-…`, `sessionKey`), GitHub, Google, Apple, Cloudflare, AWS, Stripe, Slack, OpenAI, private keys, `.env` / credential files.
- Zach's personal details: his own email address (use `Zach <zacharyminer10@users.noreply.github.com>` for commits), phone numbers, home address, family members' details, or anything about his son's health beyond what is already public.
- Real data from the app: backups, logs, screenshots of the real board, real names or codes of the people using it.

The only email allowed in the code is the public support address `ezaide.app@gmail.com`. Test data uses made-up names and 555-01xx numbers.

**Enforced by `tools/checksecrets.py`** (shows only the first few characters of anything it finds):
- At the start of every session run `git config core.hooksPath .githooks`. The pre-commit and commit-msg hooks then block any commit whose files or message contain one of these.
- `tools/build.py` refuses a build that contains one; `tools/release.py` re-checks this repo, the app-store branch and the tester site before each push.
- Before pushing anything to the ezaide repo by hand: `python3 tools/checksecrets.py --repo ../ezaide`.
- `python3 tools/checksecrets.py --history` checks every version ever committed; `python3 tests/secrets_selftest.py` proves the checker still catches each kind.
- If something does get pushed: tell Zach at once. The key must be **revoked/rotated** (deleting the file isn't enough; it stays in the history and copies).
- Never weaken or bypass the checker (`--no-verify`, editing the allowlist) to get a commit through; remove the secret instead.

## One codebase, two versions

There is **one** `index.html` / `sw.js`. Built from it:

| Version | Storage key / backup id / SW cache | Lives on | Served at |
| --- | --- | --- | --- |
| Family (Zach's own iPad) | `zeke-care-board.v1` / `zeke-care-board` / `zeke-care-` | `main` (the source files themselves) | GitHub Pages: https://zacharyminer10.github.io/Zeke-care/ |
| App Store (EZAide: disclaimer, alerts prompt, 7-day trial label, About & disclaimer, generic examples; prepared for a future Capacitor wrapper, no native project yet) | `ezaide.v1` / `ezaide` (also accepts `zeke-care-board` backups) / `ezaide-` | `app-store` branch, **generated output only** | Tester site https://ezaide.app/app/ (copied into the `zacharyminer10/ezaide` repo) |

- **The edition block** at the top of the `<script>` in `index.html` (`var ED={id:'family',store:false,...}` between `/* ==== EDITION ==== */` and `/* ==== END EDITION ==== */`) holds everything that differs: storage key, backup id and file name, and the wording that differs ("He’s sleeping" vs "Sleeping", the 911 alert, "with his care", tour/guide examples). The App Store values are in `store/edition.js`.
- **App Store-only features** live in `index.html` and are switched on by `ED.store`: pop-ups `dc` (disclaimer) and `na` (alerts prompt), the trial label `#trl`, the About & disclaimer button/sheet (Privacy policy / Help and support / Email us links), the sign-up note under the code box, the "A quick note" tour step, the first-run order (shifts → disclaimer → recovery key → owner tour → first task; the family version is the same without the disclaimer), "A quick note" in the manager and caregiver tours, `dc`/`na` in `KEEP`, the native bridge (`NAT`, `EZStore`, `storeHooks()`), and, only when `NAT` is set (inside the native app, never in Safari): the shadow copy of the data in `Library/<ED.app>/` (`shd*`), scheduled iOS reminders (`nf*`, same rules as `dueItems()`; keep the two in step) and the Settings > Alerts switch for them (`nfSettings`, `S.notif`). Their markup is added by `storeDom()`; their CSS only matches App Store elements or `[data-ed="store"]`. With `store:false` none of it runs or appears.
- When adding something App Store-only: gate it with `if(ED.store)`; wording that differs goes in **both** edition blocks. Never write a storage key, backup id or cache name anywhere else.
- `tools/build.py` swaps the edition block for `store/edition.js` and renames the SW cache, writing `dist/family/` and `dist/store/` (with `privacy.html` from `store/`). It **refuses** if the family build isn't `zeke-care-board.v1` / `zeke-care-board` / `zeke-care-`, if the App Store build isn't the `ezaide` equivalents, or if the App Store build contains "Zeke", "He’s" or "Care Board"; it checks the text and then reads the real values in a browser.
- **Never edit, merge into or cherry-pick on `app-store`.** `tools/release.py` replaces its files with the build each release. Never merge `app-store` into `main`.
- Changing main's storage key, backup id or cache name makes the family iPad look empty.

## Files

- `DESIGN.md`: the design rules (color, type, spacing, touch, states, motion) and the known gaps. **Read it before any change to how a screen looks or behaves.**
- `index.html`: the whole app (HTML + CSS + ES5 JavaScript) in one large file with long lines. It is the family version as-is.
- `sw.js`: service worker. Bumping `VERSION` is what makes installed iPads see an update.
- `manifest.webmanifest`, `icon-180.png`, `icon-192.png`, `icon-512.png` (shared by both versions).
- `store/edition.js` (App Store edition block), `store/privacy.html` (App Store privacy policy; the live copy is `privacy.html` in the ezaide repo).
- `tools/build.py`, `tools/release.py` (below). `dist/` is build output and is not committed.
- `tests/regression.py`: Playwright + Chromium regression suite; runs on either build (`--html`). The `ED` tests check each version's key, App Store pieces and first-run order.
- `native/`: the Capacitor 9 iOS app around the App Store build (app ID `app.ezaide`, never change it). `tools/native.py` copies `dist/store` into it. See `native/README.md`.
- `tests/native_test.py`: the native-only features (shadow copy `shd*`, reminders `nf*`) with a stand-in for Capacitor's bridge; also proves the family and web App Store builds make no native calls.
- `tests/stylecheck/`: proves a change leaves the look unchanged (see its README).
- `tools/checksecrets.py`, `.githooks/`, `tests/secrets_selftest.py`: the no-secrets rule (above).
- `tools/jscheck.py`: JS syntax (Node), ES5-only and "no functions lost since main" check, in a second. `build.py` runs the first two on both builds.
- `.github/workflows/checks.yml`: runs secrets, jscheck, relay tests, build and the regression suite on both builds for every PR and push to main (a red X on the PR means something failed). It never deploys.

## How Zach likes changes to happen

1. Work on a branch, not straight on `main`.
2. Run the tests on both builds (below) and show Zach screenshots of anything visual.
3. **Only release when Zach says "release"** (or clearly says to ship/push it live). Until then nothing goes to `main`, `app-store`, or the tester site.
4. Urgent bug: fix it, then ask whether to release it right away as a point release (e.g. 1.19.1).

## Release

Only when Zach says "release". The session needs **both repos**: `zacharyminer10/zeke-care` and `zacharyminer10/ezaide` (checked out next to each other).

```
python3 tools/release.py x.y --notes "short list of changes"
```

It does the whole checklist and stops at the first problem: bump `VER` (index.html) and `VERSION` (sw.js) → build both versions → regression tests on both, with upgrade checks from what is live on `main` and `app-store` → commit as Zach → push `main` → wait for the Pages deploy → build the App Store version from `origin/main` → test it → replace the `app-store` branch's files with the build (one commit on top) → copy it into `app/` of the ezaide repo with `<meta name="robots" content="noindex">` right after `<head>` → push → wait for that deploy.

- `--family-only` / `--store-only` split it (e.g. ship the family version, wait for Zach to confirm his iPad, then ship the App Store version). `--dry-run` does everything except commit/push.
- Commits are made as Zach (`Zach <zacharyminer10@users.noreply.github.com>`). The ezaide repo serves https://ezaide.app; its Cloudflare DNS records must stay "DNS only".
- Afterwards tell Zach: on the iPad, ⚙ → **Check for updates** → **Update now**. Testers get it the same way.
- Before any App Store submission: the App Privacy label is **Data Not Collected** (Zach's decision, Dec 2026). That is only true while the calendar relay keeps no logs: confirm Cloudflare → Workers → `ezaide-calendar` → Settings → Observability → **Workers Logs off**. The privacy policy has no Purchases section until in-app purchase ships; add it back in the same release.
- Urgent bug: fix it, then ask whether to release it right away as a point release (e.g. 1.19.1).

## Running the tests

- `python3 tools/build.py`, then `python3 tests/regression.py --html dist/family/index.html` and `--html dist/store/index.html`. Add `--prev OLD.html` to check that data from an older version upgrades cleanly (family against `git show origin/main:index.html`, App Store against `git show origin/app-store:index.html`). Without `--html` it tests `./index.html` against the last commit.
- Needs Python Playwright with Chromium (`pip install playwright` then `python3 -m playwright install chromium`; a preinstalled `/opt/pw-browsers/chromium` is used if present). If the browser download is blocked by the environment's network settings, say so plainly and tell Zach what to change, rather than skipping the tests.
- Some tests fake the clock; tests that add a task to one shift only should put it in every shift (or fix the clock), or they fail depending on the time of day.
- Native features: `python3 tests/native_test.py` (after the build).
- Look changes: `tests/stylecheck/snap.py` (see its README) on both builds.
- Relay: `node tests/ical_relay_test.mjs`. Quick checks: `python3 tools/jscheck.py --base origin/main`.

## Code gotchas learned the hard way

- When patching `index.html` with scripts, assert each search string occurs **exactly once** before replacing, and never delete a span "from A to B" without checking what's in between (this once deleted the supply-orders code).
- After big edits, run `python3 tools/jscheck.py --base origin/main` (syntax, ES5 only, and the list of functions before/after).
- The board's "day" starts at the reset time (`S.resetAt`), not midnight: use `bizDay()`, `offMin()`, `slotDiff()`. Exceptions: the Log's dates and Typical day use calendar days.
- Today's shift times can be overridden for the day (`S.shOv`, `curPeriods()`); future days use `S.periods`.
- Use the color tokens and classes (`.tag.up`, `.tag.bad`, `--bad`, `--acc`, …), never hard-coded colors, so light mode works.
- Don't reuse a component's class name as a modifier on something else (the Manage icon once inherited the Emergency button's `.sos` padding).
- The newest pop-up is always on top; pop-ups that must not close on an outside tap are in `KEEP`.
- New tasks being added live in `DRAFT` (not `S.tasks`) until **Add task**; `T(id)` finds both. Use `T(id)` for task lookups, not `S.tasks.filter(...)`.
- Anything in `S` is saved unless its key is in `TRANSIENT` (`snap()`).
- Everything read from a backup or storage goes through `stateSafe()` (in `applySnap`): numbers forced to numbers, times `HH:MM`, dates `YYYY-MM-DD`. Many numbers/times are drawn into the page unescaped, so a new field that is drawn raw must be normalized there too. A restore validates a copy, draws it, and rolls back if that throws.
- `bizDay()` uses wall-clock fields, not `now - resetAt` in milliseconds (that was an hour off on daylight-saving days). Wrong-code lockouts are per person (`S.pinFails`). Start fresh is `wipeAll()` (deletes the storage key and both IndexedDB databases, then reloads).
- Pop-ups get `role=dialog`/`aria-modal`, focus moves in and back, and `header/nav/main` are `inert` while one is open (MutationObserver near `KEEP`). Escape and an outside tap share `tryClose()`; a form with typed text isn't closed by an outside tap.
- CSS `text-transform:uppercase` text comes back uppercase from Playwright `inner_text`; compare case-insensitively.
- **Reminders** (`checkDue()`, SR tests): the due pop-up must open over anything left on the screen, "Still here?" included; `dueWait()` only holds it back while someone is tapping. `S.alerted[key]` is `1` (finished with) or `{n,t,x}` (shown, or seen and coming back at `t`: every `REMMIN` minutes, at most `REMMAX` times); test with `hushed(key)`, never for truthiness. Items not dealt with at the daily reset move to `S.duePrev` with the `day` they belong to, so Mark done goes to that day (`togPrev`). Anything that changes a task's `t.at` must call `timeMoved()`/`timeAdded()`, or a dose already given today is asked for again.
- **Supplies used** are recorded per check-off in `S.took`, so an undo returns exactly what was taken. Always go through `use(id, ±1)`.
- **Cares** (groups of tasks done together at set times): `S.cares=[{id,t}]`, `S.dayMode` = `shifts` / `cares` / `both` (unset means shifts). A task "At cares" has `t.cares` and `t.cw` (the cares ids it belongs to; `[]` = every cares), and `careSync()` keeps its `t.at` equal to those times, so check-off, late, missed, supplies and the Log reuse the set-time code. The board groups those slots into one card per time (`careSplit`/`careCard`); call `careSync()` after changing cares times. Cares-only setups use one all-day shift (start = end = `S.resetAt`). The cares colour is `--cr` (stripe only).

## Product notes

- **Onboarding (1.28)**: a short coach-mark tour per role (`tourCards(name, role)`: owner, manager, caregiver; 5 steps or fewer, plus "A quick note" in the App Store version for helpers). The page dims and a spotlight (`#cmh`) frames the real button; steps name a CSS selector (`el`), the tab to show (`tab`) and `opt` for steps left out when that button isn't on the board. Manager and caregiver tours run on a **practice board** (the owner tour starts on it for the tap-and-Undo steps, then switches to the real board; steps marked `prac`) (`PRAC`, `pracBoard()`/`pracOn()`/`pracOff()`): the real board's state is set aside, made-up tasks are shown, `save()` does nothing, and the real state is put back when the tour ends, so a tap during the tour never checks off a real feed. Steps with `act` (`tap`, then `undo`) let taps through to the spotlighted element only. Anything that pops up on its own (alerts prompt, notes) must not trigger from practice data (check `PRAC`/`TOUR`). It runs on a person's first sign-in (`p.toured`) and from ⚙ Settings → Show me around again. After the tour, each tab shows a one-time tip at the top of the page the first time that person opens it (`p.tips`, `TIPS`, `tipCheck()`; it sits inside `#main` so it never covers a button); people who were on the board before 1.28 have no `p.tips` and see none until Settings → Show tips again. When a button a step points at moves or is renamed, update its selector (ON tests catch it).

- **Time windows and heads-ups (1.30)**: a set time can be "Any time in a window" (`t.wm`, `t.win[start]=end`); cares can last until the next cares (`S.cwin`). Use `slotGrace(t,x)` (not `t.grace`) for when a slot turns overdue and `winEnd(t,x)` for the end. `t.pre` (5/10/15/30/60 min) adds a heads-up: `kind:'pre'` items in `dueItems()` and `p:`/`pc:` entries in `nfPlan()`, listing supplies and things to have ready (`readyTxt`).
- Roles: Owner / Manager (with permissions) / Caregiver. Caregivers can only add one-time tasks.
- Adding a person from Who's here needs an owner's or manager's code (`staffGate`); only owners and managers can download the Log. A Manager or Owner without a code gets a one-time code from an owner (`otcPad`, `p.tmp`) and must choose their own at first sign-in; nobody can claim one by tapping the name.
- "Every X months" uses calendar months (`addMonths`/`monthDue`, stored as `t.due` at check-off). Launch is US-only (911 wording stays). Pinch-zoom is allowed; no text below 12 px.
- **Weight log** (Log tab → Weight, `S.weights`, `S.wunit`): weight only, record and show only. Never add percentiles, "too low", alerts, dose math or other vitals without asking Zach. Each entry keeps `a`/`b`/`u` exactly as typed; convert only for display (`wNum`). Caregivers can fix the last weight entered if it's theirs, owners and managers any (`wCan`); anyone signed in can share the report. Every fix and removal goes in the Log with the old value. `wPDF()` writes the doctor's PDF by hand and must stay plain ASCII. Weights are separate from `S.log`, so the Log's clean-up never touches them.
- The App Store version is not a medical device; keep the disclaimer wording intact.
- Zach's product decisions, roadmap and pricing live in his claude.ai Project ("Zeke App"), not in this repo. If a change touches product direction, ask him.
