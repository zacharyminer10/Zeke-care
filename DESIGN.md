# EZAide design rules

The rulebook for how EZAide looks and behaves. Anyone changing the screens, person or AI, reads this first.
Where the app breaks a rule today, see **Known gaps** at the end. Fix those as part of the design pass, not by
bending the rule.

## Who it's for, and what "calm" means here

EZAide is used by tired parents and nurses, often at night, often one-handed, sometimes during a bad moment. They
glance at the board, check something off and look away. So:

- **Quiet by default, loud only when it matters.** On a normal day the board should look almost gray. Color
  means "look at this", and red means "act now".
- **One glance, one answer.** "What's next, and is anything late?" should be answered without scrolling or reading
  small print.
- **Nothing surprising.** The same control looks and works the same on every screen. Buttons stay in the same
  places.
- **It feels like an iPad app**, not a website: system font, Apple-style grouped lists, plain backgrounds, no
  flashy effects.

## 1. Color

Colors live as tokens (named colors) in the `:root` and `[data-theme="light"]` blocks of `index.html`. Never write
a color anywhere else. Every token has a dark and a light value.

| Role | Token | Use it for | Never use it for |
| --- | --- | --- | --- |
| Background, panels, lines | `--bg`, `--panel`, `--panel2`, `--line` | Surfaces | |
| Text | `--tx`, `--mut` (secondary) | All text | |
| **Accent (the one brand color)** | `--acc` | The main button on a screen, links, the selected tab, focus rings | Decoration, counts, status |
| Done / OK | `--ok`, `--okbg` | Checked-off items, "all good" | Neutral counts ("6 tasks") |
| Needs attention soon | `--due`, `--dubg` | Due within this shift, running low soon | Things that are simply "today" with no time pressure |
| Act now | `--bad`, `--badbg`, `--badfg` | Overdue, out of stock, errors, Emergency | Anything that can wait |
| Cares | `--cr` | The cares stripe only | |

Rules:

1. **One accent color.** Decision (pending, see below): the accent becomes the **green of the logo's check mark**.
   Today the app uses blue for buttons and green for "done", and the same "Add task" button is blue on the board
   and green in the pop-up.
2. **Color is never the only signal.** Every colored state also has an icon or a word (overdue has the red stripe
   *and* the word "Overdue").
3. **Neutral things are gray.** Counts, schedules ("Every 3 days"), "One-time" and "Due today" on an anytime task
   are information, not alarms: use `--mut` text or a gray tag.
4. **At most one red thing per row**, and red is never used for decoration.
5. **No gradients, glows, colored shadows or tinted backgrounds** for effect. Shadows only on pop-ups, to lift
   them off the page.
6. Contrast: body text at least 4.5:1 against its background in both themes. Never gray text on a colored
   background.

> **Decision for Zach: green or blue as the one accent?** Recommended: **green**. It matches the logo, and "tap to
> do it" and "done" become the same color story. The risk is that a green button and a green done item look
> alike, so done items keep their check mark and strikethrough and use the softer `--okbg` fill, while buttons are
> solid. The alternative is Apple's default blue for buttons, with green kept for done only. Either is fine. What
> isn't fine is both colors on buttons, which is how it is now.

## 2. Type

System font only (`-apple-system`, i.e. San Francisco on the iPad). No web fonts.

| Use | Size | Weight |
| --- | --- | --- |
| Page title ("Today") | 30px | 700 |
| Pop-up title, big numbers (phone numbers on Emergency) | 22px | 600 |
| Section heading ("Up next") | 16px | 600 |
| **Body: task names, buttons, list rows** | **16px** | 400 / 500 for buttons |
| Secondary line under a name | 14px | 400 |
| Tags, small print, captions, timestamps | 12px | 600 for tags, 400 otherwise |

- That is the whole scale: **12, 14, 16, 22, 30**. Today the app uses 15. Pick the nearest step instead of
  adding new ones.
- **Nothing below 12px**, ever, including text sized in `em`/`smaller` that works out below 12.
- Weights: 400, 500, 600, 700 only.
- ALL CAPS only for the tiny group labels in Settings-style lists (Apple does the same). Never for buttons or
  status ("OVERDUE" becomes "Overdue").
- Sentence case everywhere ("Add task", not "Add Task").

## 3. Spacing and shape

- **Spacing steps: 4, 8, 12, 16, 24, 32px.** Gaps inside a row are 8 or 12. Padding inside a card or row is 12 or
  16. Space between sections is 24.
- **Corners: 8px** (tags, small controls), **12px** (buttons, rows, cards), **16px** (pop-ups), **fully round**
  (pills, avatars, the check circle). Nothing else.
- **No cards inside cards.** A list is one grouped container with plain divided rows (Apple's "inset grouped"
  look), not a box of boxes.

## 4. Touch

- **Everything tappable is at least 44×44px** (Apple's minimum). Main actions are 48px tall.
- The whole task row checks the task off, not only the circle.
- At least 8px between separate tap targets.
- Anything that can't be undone asks first (`askConfirm`). Anything that can be undone just happens, then shows
  Undo.

## 5. Components: one of each

Each kind of control has exactly one look. Reuse the existing class; don't invent a variant.

- **Buttons.** *Primary*: solid accent, **at most one per screen or pop-up**. *Secondary*: gray fill (`--panel2`).
  *Destructive*: red text on gray, never solid red (except the Emergency button). *Text link*: accent text, no box.
- **Segmented control** (Dark/Light, A–Z/Count, Chime/Banner/Off). One style everywhere. The selected segment is
  the same in both themes and in every place it appears.
- **Choice chips** (days of the week, shifts). Selected = accent tint with a check mark; unselected = outline.
  Never a native checkbox inside a chip.
- **Tags.** Small rounded label, 12px. Gray unless the state is due (amber) or bad (red).
- **Pop-ups (sheets).** Title top-left. Actions in a bottom row on every sheet: Cancel/Close on the left, the one
  primary action on the right. Remove/Delete sits on the left in red text. Newest pop-up on top; follow the
  `KEEP` and focus rules in CLAUDE.md.
- **Icons.** The existing line-icon set only, one stroke weight. No emoji as icons.

## 6. States: nothing fails silently

Every screen and control must handle its states. This matters more in a care app than any visual choice.

- **Buttons:** normal, pressed, disabled (dimmed with `--dim`, and say why nearby if it isn't obvious), busy (for
  anything that takes time: backup, share, calendar) and done.
- **Lists:** an empty state with one plain sentence and, where it makes sense, one button ("No supplies yet. Add
  the first one."). Not a blank box.
- **Errors:** if saving, a backup, a restore, the calendar or an update fails, say so in plain words with what to
  do next. Never swallow an error.
- **Loading:** if something takes more than about half a second, show that it's working.
- **Focus:** a visible focus ring (accent) for keyboard and Switch Control users.

## 7. Layout

- **The board comes first.** On an iPad in landscape, everything above the first task (title, buttons, tabs,
  banners, shift picker) should take **no more than about 140px**, a sixth of the screen.
- Landscape: two columns of tasks. Portrait: one or two, whichever keeps names unwrapped. Phone: one.
- Page width stays capped (`max-width:1180px`), centered.
- Helper text belongs in empty states and first-run, not as a permanent paragraph under every list.
- Banners (setup checklist, low supplies) are dismissable and never push the board below the fold.

## 8. Motion

- Only fades and small moves (`opacity`, `transform`). **200–250ms, ease-out, no bounce or overshoot.**
- Motion only confirms something the person did (a check-off, a pop-up opening). Never decorative, never looping.
- Always honor Reduce Motion (`prefers-reduced-motion`); with it on, nothing moves.
- No animation libraries.

## 9. Words

- Plain, short and kind. "Feed 120 mL is overdue", not "Task overdue". "Someone", not "user".
- Times as the iPad shows them ("8:05 AM"); amounts with units ("120 mL").
- Wording that differs between the family and App Store versions goes in **both** edition blocks (see
  CLAUDE.md).
- The App Store disclaimer wording is never shortened or restyled to be less visible.

## 10. Not allowed

Gradients • glows • emoji icons • web fonts • text under 12px • hard-coded colors • a second accent color •
bouncy/elastic animation • cards inside cards • more than one solid primary button per view • color as the only
signal • ALL CAPS buttons or status • React or other UI kits • animation libraries.

## How to check a UI change

1. Screenshot the changed screens in **both themes**, iPad landscape (1080×810) and portrait (810×1080). Look at
   them next to this file.
2. Go through the checklist: one accent? sizes on the scale? 44px targets? empty/error/busy states? nothing under
   12px? Reduce Motion honored?
3. If the change is meant to leave the look alone, run `tests/stylecheck/snap.py` (see its README).
4. Run the regression tests on both builds (CLAUDE.md).

## Known gaps (measured on version 1.27 plus the "where things live" changes, Dec 2026)

Fix these during the design pass. Listed most noticeable first.

1. **Two accent colors.** Blue buttons on the board ("+ Add task", "Open checklist") and green buttons in pop-ups
   ("Add task", "Done").
2. **The header eats the board.** On Today in landscape, the first task starts about 300px down, over a third of
   the screen: title row, a second row of tabs, the setup banner and the shift picker. Target: about 140px (e.g.
   tabs in the title row, shift picker and low-supply chip on one line, setup banner dismissed).
3. **Color used for non-alarms.** This week shows every day's "6 tasks" in green and today's "1 of 8 done" in
   amber. "Due today" on anytime tasks is amber. These should be gray, so the real overdue item stands out.
4. **Inconsistent selected states.** In light mode, segmented controls and day chips select to near-black; tabs
   select to a gray box; the Day/Night shift chips use native checkboxes. Three looks for "chosen".
5. **Pop-up buttons move around.** Settings has Done top-right; task pop-ups have it bottom-right; Emergency has
   Close bottom-left.
6. **Tap targets under 44px.** Top tabs (40px), Who's here (42px), shift picker (36px), low-supplies chip (36px),
   "+ New supply" and A–Z/Count (34px), Settings Done (38px).
7. **Too many type sizes.** 15 font sizes in the styles (12, 13, 13.5, 14, 15, 16, 17, 18, 19, 20, 22, 24, 26,
   30, 34px), and about a dozen corner radii.
8. **Text under 12px.** The "Every 3 days" / "One-time" labels on This week render at 11.7px.
9. **Cards inside cards.** Task cards sit inside a board card; pop-up sections are boxes inside the pop-up box.
10. **Uppercase status** ("OVERDUE 8 AM", "IN 2 HR").
11. **Bounce on check-off.** The check circle springs past full size (`boxpop`, overshoot curve). Swap for a short
    ease-out.
12. **Permanent helper paragraphs** under Supplies and This week.
13. **The finished setup checklist** in Manage keeps six struck-through rows on screen; collapse the done ones.
