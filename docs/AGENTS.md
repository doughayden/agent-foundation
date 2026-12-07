# AGENTS.md: Docs

Rules for guides under `docs/`.

## Structure

- `docs/getting-started.md` is the entry point the repo's `README.md` links to, and the first-timer path: the minimum steps from zero to working, with pointers to deeper guides, ending with next steps
- `docs/README.md` indexes every guide; add an entry when you add one: `- [Link text](path): one-line description`
- Organize guides by task ("Release a version"), not by tool
- Keep a guide under about 300 lines; when it outgrows that, move the detail to `docs/references/`, indexed in `docs/references/README.md`
- Use the same link text for a doc everywhere it's linked
- Each fact lives in one place; link to it instead of repeating it
- Link inline only where the reader needs it; no "See also" sections
- End each page with its footer as the last line, with no `---` above:
  - Each guide: `← [Back to Documentation](README.md)`
  - `docs/README.md`: `← [Back to Project](../README.md)`
  - Each reference: `← [Back to References](README.md) | [Documentation](../README.md)`

## Where content lives

| Content | Home |
|---|---|
| What a workflow or script does, why it is shaped that way, the invariant that breaks silently, a pointer to its guide | Its header comment |
| Why one line is unusual | An inline comment on that line, never restating what the line does |
| Rules an agent must not break | The directory `AGENTS.md`: a terse rule that points to the header instead of repeating its reasoning |
| What a reader does or sees: flows, setup, customization, the inputs and outputs others call | A guide under `docs/` |

- A guide never restates what the YAML or script already says: permissions, timeouts, triggers, step lists

## Writing

- A one-line subtitle under the `#` heading says what the page covers
- Numbered steps for sequences; bold labels for required or recommended groups
- Active voice, imperative mood: "Run X", not "X should be run"
- Answer a likely question at the step where it comes up, not in a FAQ
- End a bullet or step with a full stop when it's a complete sentence; leave fragments without one; stay consistent within a list
- Describe a tunable value by its behavior and name the setting that holds it; never copy the number, which drifts
- Never name the Python version in docs, prose or examples: point to `.python-version` and write `X.Y` in snippets
- Name the symbol or section, never `file:line`: line numbers drift on every edit
- For a tool's install or setup steps, link the upstream guide and state only this project's conventions; link the official doc for any tool behavior a guide relies on
- Write from the project's view, for a reader coming back later

## Markdown

- Headings in sentence case: capitalize the first word, the first word after a colon, and proper nouns only (`## Phase 1: Prepare release`)
- `-` for unordered lists, never `*` or `+`; indent nested lists and continuation lines 2 spaces
- A language identifier on every fenced code block; wrap a Markdown example in four backticks
- No hard line wrapping: one line per paragraph
- Reference links (`[text][id]`) when the same URL appears 3 or more times in a file; inline links otherwise
- `**bold**` or `*italic*`, never both on the same text
- GFM alerts (`> [!NOTE]`) instead of bold labels like `**Note:**`

## Alerts

- Use GFM alerts sparingly, only for content that needs attention when skimming: `[!NOTE]` context, `[!TIP]` optional shortcuts, `[!IMPORTANT]` must-do steps, `[!WARNING]` prohibitions, `[!CAUTION]` irreversible actions
- `[!WARNING]` and `[!CAUTION]` state the consequence; `[!CAUTION]` is only for data loss or hard-to-reverse operations

## This project

- `docs/references/cicd.md` keeps the inputs and outputs of every reusable workflow `docs/public-contract.md` covers
- **The `docs/releasing.md` promotion block is CI input** (`scripts/promotion-summary.sh` copies it): keep one closed block with the `prod-${VERSION}` push and the `VERSION=$(git describe ...) &&` line; `tests/unit/test_scripts_promotion_summary.py` guards it
- MkDocs publishes `docs/`; `exclude_docs` in `mkdocs.yml` keeps this file off the site
