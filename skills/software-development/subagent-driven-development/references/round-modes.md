# Round modes (user-gated cadences)

How to run the gated round shapes of subagent-driven development, and how to close the branch
afterward. Each mode's gate: nothing is dispatched in the turn whose decision belongs to the
user.

## Review rounds (look-then-fix)

When the user asks for a review pass and wants to confirm before anything is fixed, the round
is look-then-fix, not loop:

- Dispatch the reviewer read-only: it must not touch the repository, and any probe it needs
  (mutation testing, repro scripts) runs against a disposable copy, never the working tree.
- Present the findings atomically and end the turn. Do not fix anything in the round the user
  asked to gate — including the findings that are obviously safe. On confirmation, execute the
  whole confirmed block in one pass and commit it once.
- When the phase MOVED logic between modules (a refactor, not a feature), brief the reviewer to
  diff OLD vs NEW implementations across an input matrix — enumerate the inputs and compare both
  behaviors — instead of reading only the new code. A translation that changed houses is where
  silent divergences hide; reading the new code in isolation reads as correct by construction.
- Children inherit the parent model by default. A distinct reviewer model requires a pin in
  the delegation config — check that the profile carries it before promising a model switch.

## Branch-wide review by parallel specialists

"Review what this branch implemented" is a tree review, not a staged-diff one, and it
parallelizes by concern, not by file:

- Measure the baseline yourself first (full suite, lint, coverage, wall-time) and put the measured
  numbers in every brief — reviewer findings and mutation scores are meaningless against an
  unverified reference.
- Skim the README and module docstrings before writing briefs: the brief carries the module map,
  the enforced boundaries (contract/layer tests) and the intent of the recent commits, so reviewers
  spend their budget on findings instead of re-deriving the architecture.
- One reviewer per concern with non-overlapping scopes — structure / feature behavior / test
  quality (mutation + prune) — and each brief ends with an explicit non-scope line naming the
  sibling reviewer. Overlapping briefs come back with duplicate findings to dedupe by hand.
- Bound the review to the commit range the user names (the branch's first commit may be the base
  they hand you) and put that range in every brief — an unbounded reviewer drifts onto pre-branch
  code and reports findings nobody asked to defend. Before publishing the consolidated report,
  re-verify the top-severity findings yourself against the tree: reviewer line numbers go stale and
  a phantom alta inflates the whole correction plan.
- Hand downstream fix/prune rounds the findings by test/symbol name plus a grep anchor, not by the
  reviewer's line numbers — the fix commits between rounds shift lines, and a worker told
  `file.py:449` edits the wrong site or hunts a test that moved.
- Hand every reviewer the same severity rubric in the user's language (pt-BR here: alta = bug on a
  real path, broken boundary, security; média = fragility, unhandled edge case, test coupled to
  implementation; baixa = style/doc/comment) — without a shared rubric the consolidated labels
  don't compare.
- Fix the deliverable too: findings returned through an output_schema (severity, file, line,
  evidence, impact, recommendation) so the parent validates and assembles instead of trusting
  prose. The consolidated report itself goes to a DURABLE path (the repo's docs/ or the workspace),
  never the scratch dir — scratch is pruned after 24 h, and a report parked there is gone when the
  user asks for it days later; children's evidence and repro files may still live in scratch.
- Require proof per finding: file:line plus an execution or an unambiguous code reading — "looks
  wrong" without evidence does not enter the report. Behavior reviewers experiment on a scratch
  copy; nobody edits the original.
- Script the mutant driver instead of running a whole-suite mutator: one full-suite run per mutant
  multiplies suite time by the mutant count. A table of (file, old, new, targeted test selector),
  replace demanding exactly one occurrence, `pytest <selector> -x -q --no-cov` with a per-mutant
  timeout, restore in try/finally, hash-verify every touched file at the end, cap total time and
  report what actually ran.
- Prune-tests inside a review round is audit-only: candidates with file:line, category and reason,
  nothing deleted — fixes wait for the user's confirmation like every other finding.

## Plan-execute rounds (user-gated)

When the user asks for a plan "to validate" before execution, the accept is a hard gate:

- Write the plan to a file, present a summary, and end the turn. Nothing is dispatched in the
  turn the plan is delivered.
- Brief the planner to measure its own baseline (collect-only counts, suite durations, gate
  result) instead of accepting handed-down numbers — a plan built on secondhand numbers
  inherits their errors and steers the executor wrong. Re-run the load-bearing ones yourself
  before presenting the plan for approval.
- On accept, fold the user's decisions into the plan file first, then dispatch — the brief and
  the plan must agree, and the plan file is what a later session reads.
- A scope cut the user makes (a component frozen out of use) PARKS the affected findings instead of
  deleting them: mark them in the report and the plan with the condition that revives them ("fix
  before any user-facing use"), and drop only the work items. Deleting the finding loses it;
  keeping the work item burns effort on a frozen surface. When the cut names an ambiguous noun
  (the repo's own frontend vs templates that instruct generated frontends), state your reading and
  the alternative before cutting — a misread cut removes work the user wanted kept.
- A defect found while reviewing your own plan (import cycle, dependency inverted in the commit
  order) is fixed in the plan file and disclosed at presentation — never dispatched as-is.

## Step-gated rounds (user-gated)

When the user approves a plan and wants to review each step before it ships, the cadence is one step
per dispatch:

- Dispatch steps strictly sequentially, one per round: the next step's brief depends on what the
  previous one actually landed, not on what the plan predicted it would land.
- After each dispatch re-measure yourself — targeted tests, full suite, lint, the plan's verify
  command — and present the checkpoint (exact counts, spec/behaviour status, files changed). Commit
  and dispatch the next step only after the user's go; the per-step commit is the review unit.
- Fence the brief on both file sets and plan steps: name the neighbouring steps that are out of
  scope and why. A child told to implement step N may otherwise "helpfully" execute its cleanup —
  e.g. removing a duplicated prompt block the plan keeps until a later step on purpose.
- A pause the user requests mid-flow ("we'll pause when this subagent finishes") is a hard stop:
  present the checkpoint and do NOT dispatch the next round. When the user later releases the
  gate ("keep going, I'll be away"), the remaining rounds run without per-round approval —
  re-derive the tree state from `git log`/`git status` before resuming (the pause may span
  checkpoint commits), and keep the per-round verify+commit cadence, which is bookkeeping, not an
  approval ask.

## Mid-round spec revision (user changes an approved spec)

When the user amends an already-approved spec while an implementation round is running, the
amendment is a gated cadence with its own order — code stays paused at every stage:

- Freeze the code round and delegate the spec edit to its own child (spec files only, version
  bump, no code, no tests) and present the unified diff. Approval is a hard gate; only the
  user's explicit accept reopens the round.
- After approval, realign the PLAN document before resuming code — a doc-only child that folds
  the new rule into the plan's objective, invariants, create-flow section, tests, risks and step
  list. A child resumed against a plan that still promises the old behavior re-legitimizes it.
- Resume the interrupted child with `continue`, restating the binding decision verbatim plus the
  allowlist, and name the files/symbols that now assert the OLD behavior (validator comments
  citing the config flag, tests named "keeps_the_old_behavior", compatibility cases). A resume
  that only says "the spec changed" preserves them: order legacy-assertion tests and comments to
  be rewritten, not kept for compatibility, and keep read-only legacy surface (historical rows,
  GET) explicitly distinct from write compatibility — a brief that blurs the two converts a
  read-compat decision into a create-compat one, the exact behavior the change rejected.

## Closing the branch (local integration)

After the last verified commit the branch is the deliverable, and for a local feature branch the
integration is local too:

- Check `git rev-list --left-right --count <base>...<branch>` before promising a merge shape:
  `0  N` means `--ff-only` fast-forwards with no merge commit and no conflict risk; anything
  behind means rebase-vs-merge is a user decision, not yours to default.
- Give the exact closing commands (checkout base, `merge --ff-only`, run the full gate on the
  merged tree, `branch -d` after it passes) and leave the push to the user — the user pushes their
  own remotes; never push from the session.
- End with the parked leftovers named and reasoned (frozen surface, design-level refactor,
  negligible severity) instead of silently opening another round or implying the branch fixed
  everything the review found.
