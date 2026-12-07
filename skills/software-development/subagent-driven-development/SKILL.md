---
name: subagent-driven-development
description: "Execute plans or run review rounds via delegated subagents."
version: 1.7.2
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [delegation, subagents, orchestration, refactor, plan-execution]
    related_skills: [test-driven-development, architecture-decision-review]
---

# Subagent-driven development

## When to use

The user hands you a written plan — phases, acceptance criteria, file paths — or says "execute this
with subagents". Also when the work is wide enough that one context drowns: several independent
files, a mechanical migration, long test runs.

## Procedure

1. **Pre-flight yourself, before dispatching anything.** Branch, clean tree, one baseline run of the
   suite — and every other gate the checkpoint will quote, lint included, not just the tests: a
   gate left red by the parent's own last commit forces the child into an out-of-scope fix to make
   its gates green. Record the counts and the last commit: without a baseline, no later "expected
   failure" is provable.
2. **Turn the plan into rounds.** A round is the set of phases whose file sets are disjoint.
   Everything else is sequential. Typical software shape: contract → (vendor implementation ∥ fake
   implementation) → composition root → test migration → boundary tests.
3. **Point at the plan, don't paste it.** Give the absolute path, the phase heading, and the
   acceptance command. The plan is the spec; retyping it into the brief is how two versions start to
   diverge.
4. **Paste exact code for mechanical artifacts** — a fake, a signature, a dataclass. Composed from a
   prose description, children produce a variant you then have to debug.
5. **Decide the ambiguities in the brief.** Children cannot ask questions. Where the plan is wrong,
   pick the option and state why, so the deviation is a decision instead of a surprise. Give the
   report schema a `warnings` field and require out-of-scope edits to land there: a self-declared
   fix ("lint was red at HEAD; I wrapped a help string to close the gate") can be adjudicated in
   seconds, an undeclared one hides in the diff until review. Adjudicate every warning before
   the next dispatch: a gap in a file another phase owns becomes a binding task in the owning
   phase's brief — a fail-closed fix silently disables the sibling feature in production while
   every test stays green. When the gap is a two-line cross-cutting fix spanning several
   phases' file sets, apply it yourself between rounds and declare it in the checkpoint
   instead of re-dispatching: no single child owns the file set, and a dispatch costs more
   than the edit.
6. **Between rounds: verify, then commit.** Re-run the suite, read the diff, run the boundary
   checks, commit the phase yourself with the message you chose. When the round changes observable
   behavior, grep the prose for the OLD behavior's wording (README, runbook, .env.example, HTML
   docs) and fix it in the same round: a doc describing the pre-fix system ships silently, and the
   variable the user must now set is the exact claim most likely missing from the guide. When the plan file doubles as
   the user's tracking surface, update its status column with the commit SHAs in the same pass —
   a stale "next" row makes the user re-ask what is already done.
7. **Report one status line and end the turn.** Results arrive between turns; do not poll
   transcripts or artifacts to wait.

A brief template lives in `templates/phase-brief.md` — copy it per phase and fill the placeholders.

### Review rounds (user-gated)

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

### Branch-wide review by parallel specialists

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
  - Fix the deliverable too: findings returned through an output_schema (severity, file, line,
    evidence, impact, recommendation) so the parent validates and assembles instead of trusting prose.
    The consolidated report itself goes to a DURABLE path (the repo's docs/ or the workspace), never
    the scratch dir — scratch is pruned after 24 h, and a report parked there is gone when the user
    asks for it days later; children's evidence and repro files may still live in scratch.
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

### Plan-execute rounds (user-gated)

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

### Step-gated rounds (user-gated)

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

### Closing the branch (local integration)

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

## Rules

- **Children never run git in parallel.** Parallel children race the index, and serialized commits keep the history and the messages yours. A single serialized execution child may commit its own sub-steps (one green commit at a time, staged by explicit path — the spec-graph Mode 6 shape); the parent still verifies every commit before quoting it. Checkout, stash and rebase are never a child's job.
- **The file set is the unit of parallelism.** Two agents editing one file lose work silently; widen
  the round only when the paths are disjoint.
- **A child never runs the full suite while a sibling is mid-write** — it reads a tree that does not
  exist yet. Give it its own test path plus `-p no:cacheprovider` and `PYTHONDONTWRITEBYTECODE=1`;
  concurrent runs otherwise race on `.pytest_cache` and `__pycache__`.
- **Name what must not change.** "Only `service.py`; do not edit tests" when the phase is
  production-only. Without it, a child makes its phase green by rewriting the assertions. State the
  editable set as an allowlist — "files you may edit: ..." — plus the no-git line (no
  add/commit/checkout/stash; the orchestrator commits), so a child's "helpful" cleanup of a
  neighboring file or an index race is visibly out of contract instead of merely discouraged.
- **When the tree must be red during a phase, ask for a classification table**: test, exception
  type, expected/unexpected. "34 failed, 32 passed" proves nothing on its own.
- **Verify self-reports.** A child's "185 passed" may be its own file only. Re-run the suite; check
  `git diff <tests> | grep -c '^-.*assert'` to catch weakened tests and compare the per-file `def test_`
  count against the pre-round base — the assert-line grep misses a test deleted whole. Run the boundary
  greps yourself; scope a diff against the pre-round base over the forbidden paths — the "don't touch X"
  instruction is verified, not assumed.
  After a sync→async refactor a green suite proves nothing about call sites: AST-walk the diff, collect
  the new `AsyncFunctionDef` names, and flag `Call` statements to them that are neither awaited nor handed
  to `ensure_future`/`create_task`/`run_coroutine_threadsafe` — a missed `await` compiles, runs and only
  corrupts behavior (orphan coroutines, lost return values, out-of-order side effects) where no test looks.
  When your re-measurement contradicts a self-reported metric, write the measured value into the
  tracker (plan note, status column) — the child's version is a claim and the tracker is the record
  of fact; never keep the prettier of the two.
  A green suite is not coverage: when a phase *moves* logic, break the moved code on purpose and
  confirm the suite fails before accepting the phase. New contract tests (secret non-leak, import
  boundary, status mapping) get the same proof: apply the exact flaw they claim to catch — zero the
  key, add the forbidden import — and confirm they fail before trusting them.
  A contract enforced at import time (validate the catalog on import) is guarded by a
  reload-raises test — re-import the module and expect the exception — not by a call-site test:
  without it, deleting the module-level validate call leaves the whole suite green, because no test
  exercises the import side effect itself.
  A mutant battery is cumulative across phases, not per-phase: after any later round touches the
  modules earlier mutants live in, re-run that battery against the merged tree — a fix that landed
  without its guard test lets the mutant walk again, and only the re-run sees it. A surviving
  mutant is a binding task for the phase's own brief (guard test and fix in the same commit, since
  phases that are only green together squash anyway), not a separate dispatch.
  Match the probe to the phase type. A phase that packages a document or constant into code gets a
  byte-identity diff against the source artifact — a length check alone hides a truncated copy. A
  phase that moves or renames a symbol gets a tree-wide grep for the OLD name, and that includes the
  spec/plan docs, not just the source tree: comments, test doubles and spec `refs:` outlive the code
  that moved. A module split or function move gets an `ast.unparse` identity comparison of every
  moved function (rename-normalized), demanded in the brief and re-checked by the parent — reading
  the diff of a 400-line split is how an altered default ships as "pure movement".
- **Resolve conflicting state claims against the source of truth, not plausibility.** When a child
  reports a repo state that contradicts the parent's own snapshot (ahead-count, origin position),
  don't pick a winner by plausibility — `git reflog show origin/<branch>` names the ref's source
  (update by push vs fetch) and settles it. A ref you dispatched with can be stale within the hour:
  the user pushes between messages. Briefs therefore say "confirm branch/HEAD/tree at start" and
  carry no ahead-counts as facts; only "no push" is a standing instruction.
- **An injection phase can pass while being decorative.** If the phase's goal is "dependencies
  arrive injected", check the consumer no longer constructs the concrete collaborator: a default
  argument or property that builds the real class keeps every test green while the factory is
  never called. Grep file *bodies*, not just import blocks — local imports inside defaults and
  functions smuggle outer-layer dependencies past a top-of-file layering grep.
- **Review every deviation.** Accept one that raises fidelity to production (a fake that needs a real
  event type to exercise the same mapping); reject one that relaxes an assertion or widens an
  allowlist to make the test pass. Treat the plan's "this symbol is dead" claims as hypotheses: grep
  the tree for consumers before letting a child delete a constant or helper — a module that still
  builds, tags or copies with it keeps it alive, and a deletion the plan predicted wrongly changes
  behaviour.
- **Squash phases that are only green together** — a production change and the test migration it
  forces — into a single commit. A commit that leaves the suite red is not a checkpoint.
- Two or three concurrent children is the sweet spot for one repository; more increases collision
  surface faster than it saves time.

## Pitfalls

- Dispatching phase N+1 in the same call as phase N: the child starts before the contract exists and
  invents it. Dependencies are rounds, not fan-out.
- Re-derive every concrete expectation in a plan step from the constants before dispatching: a child
  implements the plan's Red values literally, so a wrong boundary number ships as green tests of the
  wrong value — the child reconciles by bending the code to the plan instead of questioning it. When
  a child reports the plan itself as inconsistent, arbitrate plan-vs-code yourself: fix the plan file
  AND the implementation together and record it in the checkpoint. Accepting the child's silent
  workaround leaves the plan wrong for the next reader.
- In a move-refactor, sequence the commits home-before-consumer and walk each intermediate state:
  a plan that moves a consumer before its new home exists bakes an import cycle into the sequence,
  and it only surfaces when the child executes it, not when you read the prose.
- Commit the formatter's noise BEFORE the move, alone: run the formatter on the file(s) to move in
  their own commit first, so the move commit's byte/AST comparison shows only intentional edits —
  mixed in, reformatting masquerades as edits and the "moved byte for byte" proof becomes
  unprovable after the fact.
- Children inherit no conversation. Repeat repo path, branch, test command and constraints in every
  brief, even if you sent them minutes ago.
- A child can "complete" by deleting the failing test. The assert-count check is the cheap detector.
- A "no commit" brief is not a branch policy. Name the branch the work must land on and forbid creating
  or switching branches; a child left to interpret "don't commit" still creates a feature branch, and the
  user reviewing the current branch finds the working tree elsewhere. Check `git branch --show-current`
  when the child returns and name the branch in the checkpoint.
- Long phases time out mid-edit. Ask for small verified steps inside the brief (test → implement →
  run) so a timeout still leaves a compilable tree.
- Green tests are not the deliverable. After the last round, exercise the end-to-end path yourself —
  a real run through the new wiring, not just the suite.
- Reverting a mutation with `git checkout` also discards the uncommitted work the round left in
  that file. `cp` the original to a scratch path before mutating and restore from the copy.
- When the mutant run must not touch the live tree at all — executor verification or a post-prune
  re-run — work in a disposable copy of the working tree: `cp -a` the editable dirs plus the config
  files pytest needs. `git archive HEAD` will not do: it omits the uncommitted phase work the
  mutants have to see, and a battery run against the committed state proves nothing about the
  phase. The copy is throwaway, so no restore loop is needed there.
- A mutation that removes a loop's termination guard hangs instead of failing, and the timeout
  kills the shell BEFORE the restore line runs — the tree stays mutated. Mutate the
  assertion-relevant branch (a status check returning `True`, a call deleted), never the
  pagination/termination condition; put the restore in a separate call from the probe.
- Make the test tree a package (`tests/__init__.py`) when helpers live in conftest and other
  files import them as `from tests.conftest import X`. Without the package init, pytest imports
  the same conftest under two module names and identity/`isinstance` checks across files
  fracture; the init makes pytest load conftest once as `tests.conftest`.
- Pin the execution level per task when it matters, and put `option` INSIDE each task object
  (`tasks[i].option`), never at the top of the spawn call — a top-level `option` is rejected and
  the dispatch silently runs at the default. When the child must match another harness's
  reasoning default for a comparability measurement, name the level in the brief and confirm
  what the level maps to before dispatching — "same model" alone is not the same reasoning
  effort.
- Stopping a child returns its partial output at once, but the batch-complete notification still
  arrives later marked `interrupted` — treat that late message as bookkeeping of work already
  stopped and counted, never as a new result to re-verify or re-dispatch.
