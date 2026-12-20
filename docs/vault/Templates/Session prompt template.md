---
tags: [template, prompt]
---

# Session prompt template

Copy this, fill in the bracketed parts from the step in [[Planning order]], and paste it into a new session together with the vault files it lists.

---

You are helping plan a personal trading system that turns YouTubers' market opinions into small, risk-capped trade proposals, which I approve by hand. The attached Obsidian vault is the project's documentation and the source of truth. Everything already decided is in it, especially the Decision log.

**This session's task:** step [N] of the planning order, "[step name]". [One or two sentences on what this step must settle, copied from Planning order.]

**Read first:**
- Home, Plan overview, System diagram, Decision log
- Architecture overview and the Contracts folder (if they exist)
- [Step-specific notes listed in Planning order]

**Constraints:**
- Keep to decisions already in the Decision log. If something here needs one of them changed, stop and raise it with me rather than changing it quietly.
- Don't change a contract inside a module note. Propose the contract change separately.
- Prefer the simplest design that works for one person running this a few times a day.
- Where a choice is genuinely open, lay out the options with what speaks for and against each, give your recommendation, and ask me.

**Outputs (write them as Markdown files matching the vault's style):**
- [New or updated notes, with their folder paths]
- New Decision log rows for each decision made (next number after the last one)
- Updates to Open questions and gaps: add what's newly open, remove what's settled
- Tick this step's status box in Planning order

**Done when:** [the "done when" line from Planning order]

**At the end:** give me the changed and new files, and a short summary of what was decided, what's still open, and anything the next step should know.
