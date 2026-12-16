---
name: subagent-driven-development
description: "Execute plans or run review rounds via delegated subagents."
version: 1.8.6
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
   failure" is provable. Resolve the suite's working command yourself — interpreter
   version pin, requirements flags, exclusão de markers — e passe esse comando exato
   no brief: um filho que herda o comando default queima o próprio budget
   redescobrindo falha de build que o pai já resolviu.
2. **Turn the plan into rounds.** A round is the set of phases whose file sets are disjoint.
   Everything else is sequential. Typical software shape: contract → (vendor implementation ∥ fake
   implementation) → composition root → test migration → boundary tests.
3. **Point at the plan, don't paste it.** Give the absolute path, the phase heading, and the
   acceptance command. The plan is the spec; retyping it into the brief is how two versions start to
   diverge.
4. **Paste exact code for mechanical artifacts** — a fake, a signature, a dataclass. Composed from a
   prose description, children produce a variant you then have to debug.
5. **Decide the ambiguities in the brief.** Children cannot ask questions. Where the plan is wrong,
   pick the option and state why, so the deviation is a decision instead of a surprise. One
   exception: a policy with irreversible data effects (conflict resolution, merge-vs-fail migration
   behavior) is the user's pick, presented as options BEFORE the dispatch — a recommendation
   stated in the same turn is not a decision, and dispatching it in the brief forces a steer into
   a child that already wrote the other rule. Give the
   report schema a `warnings` field and require out-of-scope edits to land there: a self-declared
   fix ("lint was red at HEAD; I wrapped a help string to close the gate") can be adjudicated in
   seconds, an undeclared one hides in the diff until review. For a small correction the
   parent's own diff review finds mid-round, a `continue` dispatch to the finished child beats a
   new one: the child already holds the module context and the allowlist — hand it the two or
   three precise findings, not a re-brief. Adjudicate every warning before
   the next dispatch: a gap in a file another phase owns becomes a binding task in the owning
   phase's brief — a fail-closed fix silently disables the sibling feature in production while
   every test stays green. When the gap is a two-line cross-cutting fix spanning several
   phases' file sets, apply it yourself between rounds and declare it in the checkpoint
   instead of re-dispatching: no single child owns the file set, and a dispatch costs more
   than the edit.
   Carry the comment rule into every brief: comments describe the code in front of the reader —
   never the plan, phase, round or ticket that commissioned it. A child briefed from a plan echoes
   its headings (`próxima rodada`, `fase 2`, `§3.5`) into code comments unless told otherwise;
   scan the child's diff (`comment_scan.py --staged --style` plus a grep for
   `plano|fase|rodada|etapa|§|P[0-9]|BEH-[0-9]+|SC-[0-9]+`) and rewrite before the
   checkpoint commit — test section titles quoting behaviour/scenario ids are the spec
   leaking into comments even when the grep lacks the spec's id prefixes.
6. **Between rounds: verify, then commit.** Re-run the suite, read the diff, run the boundary
   checks — launch the long gates (full suite, integration) as a background terminal with `notify`
   while you draft the commit message; the gates, not the drafting, are the long pole — then stage
   by explicit path (`git add <paths>` — never `git add -A`) and re-run
   `git diff --check` before the checkpoint commit. Write the commit message to a scratch file
   and commit with `git commit -F <file>`: in environments where the long-process guard blocks
   heredocs and shell scripts (cron sessions, restricted runs), it is the only way the
   checkpoint keeps a real body. Commit the verified round BEFORE
   dispatching the next one: a verified-but-uncommitted round has no recovery point (host crash,
   power loss) and the next round's edits entangle with it, forcing a hunk-by-hunk split to
   restore the checkpoint. In round-based execution the user expects this per-round checkpoint
   without re-asking; when a commit does land while a child is mid-round, steer it with the new
   HEAD and reiterate the no-commit line. When the round changes observable
   behavior, grep the prose for the OLD behavior's wording (README, runbook, .env.example, HTML
   docs) and fix it in the same round: a doc describing the pre-fix system ships silently, and the
   variable the user must now set is the exact claim most likely missing from the guide. When the plan file doubles as
   the user's tracking surface, update its status column with the commit SHAs in the same pass —
   a stale "next" row makes the user re-ask what is already done. When the round creates a new
   top-level directory, add it to the lint paths (the Makefile and the CI copy) in the same commit:
   a directory outside the lint gate accumulates violations nobody sees, and wiring it later turns
   pre-existing errors up in a commit that did not create them.
7. **Honor a pause boundary the user set mid-plan** ("pause after this subagent finishes"): the
   boundary outranks momentum. When the running child returns, close its scope — review, gates, and
   the checkpoint only if committing that round was already part of the approved cadence — and
   stop; do not dispatch the next round or start drafting the next amendment while waiting, even
   when the next step looks obvious.
8. **Report one status line and end the turn.** Results arrive between turns; do not poll
   transcripts or artifacts to wait.

A brief template lives in `templates/phase-brief.md` — copy it per phase and fill the placeholders.

### Round modes (user-gated)

When the user gates a round — review before fix, branch-wide review, plan acceptance, per-step
approval — the recipes for each cadence live in `references/round-modes.md`. Their shared shape:
nothing is dispatched in the turn whose decision belongs to the user. One snippet each:

- **Review rounds** — look-then-fix: read-only reviewer, findings presented atomically, the whole
  confirmed block fixed in one pass and committed once.
- **Branch-wide review** — parallel specialists by concern; measured baseline in every brief;
  findings handed to fixers by symbol + grep anchor, never by line number.
- **Plan-execute rounds** — plan written to a file and presented; dispatch only after accept;
  a user scope cut parks findings, it does not delete them.
- **Step-gated rounds** — one step per dispatch; checkpoint, commit and user go before the next.
- **Closing the branch** — check the ahead/behind shape before promising a merge, close locally
  with `--ff-only` when it fast-forwards, leave the push to the user, and end with the parked
  leftovers named and reasoned.

Load the reference when a gated round starts; the mainline procedure above stays whole.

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
- **When a new contract invalidates many existing tests, delegate a fixture-only migration, not a
  production relaxation.** Count the failures and confirm they share one cause (all tripping the
  same new validation, not scattered causes), then give one child a test-only allowlist —
  conftest/fixture setup that satisfies the new contract (e.g. a fixture project row the tests can
  reference). A production validation weakened to keep old tests green ships a rule that no longer
  exists; test asserts rewritten back to the old contract are the same failure in the other
  direction.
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
  Absence of a completion report is not absence of work: a child killed mid-run (host crash, power
  loss, batch entry marked `interrupted`) still leaves its edits in the tree — inspect
  `git status`/`git diff` against the known round state and re-run the gates yourself; the tree,
  not the report, is the record. A child killed mid-round can also be resumed with a `continue`
  dispatch instead of restarted: hand it the re-verified tree state and what it had already
  reported, so the resume does not re-derive finished work or re-flag findings it had closed.
  A green suite is not coverage: when a phase *moves* logic, break the moved code on purpose and
  confirm the suite fails before accepting the phase. New contract tests (secret non-leak, import
  boundary, status mapping) get the same proof: apply the exact flaw they claim to catch — zero the
  key, add the forbidden import — and confirm they fail before trusting them. For a secret-nonleak
  test also check the INPUT it serializes: the raw value under test must be a concrete fake secret
  in the fixture, never a pre-redacted form (`***`) — an input already redacted makes the
  `assert absent` vacuous and the test stays green even if the redaction layer is deleted.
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
  byte-identity diff against the source artifact — a length check alone hides a truncated copy. A phase that moves, renames or removes a symbol gets a tree-wide grep for the OLD name, and that includes the spec/plan docs, not just the source tree: comments, test doubles and spec `refs:`/`tests:` links outlive the code that moved. A module split or function move gets an `ast.unparse` identity comparison of every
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
- When a brief removes or tightens a contract field, state the intended outcome for the NEIGHBORING and legacy fields and grep the test tree for tests that pin their old semantics: a broad mechanism (a validator widened to forbid unknown fields) flips every field the brief never named, and the child changes their pinned behavior to keep its own gate green — the widening ships outside the ask. Inverse direction: when a contract change orphans a field (its only reader disappears), name the orphan at review time and remove it in the same round with a reject-unknown-fields boundary — a tolerated legacy field that duplicates another field's decision is a second write path that reintroduces the invariant bypass the change just closed.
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
  a real run through the new wiring, not just the suite. When the wiring needs an environment this
  machine lacks (a CI runner, a cluster, credentials the stack now requires), name it as a pending
  item in the report — a green suite over locally-unrunnable wiring is not "verified", and the user
  decides what remains open.
- Reverting a mutation with `git checkout` also discards the uncommitted work the round left in
  that file. `cp` the original to a scratch path before mutating and restore from the copy.
- When the mutant run must not touch the live tree at all — executor verification or a post-prune
  re-run — work in a disposable copy of the working tree: `cp -a` the editable dirs plus the config
  files pytest needs. `git archive HEAD` will not do: it omits the uncommitted phase work the
  mutants have to see, and a battery run against the committed state proves nothing about the
  phase. The copy is throwaway, so no restore loop is needed there.
- When the user changes local configuration mid-task (a `.env` filled in, a stack restarted),
  re-run the baseline gate before trusting earlier numbers — and if suite behavior reads those
  env vars, pin the defaults in `tests/conftest.py` (force the file backend, empty the URL) so
  the user's local config cannot flip the suite outside the diff.
- A test fixture that drops or recreates a database schema must enforce a disposable-target
  contract (reject any database name without a test suffix) before the first connection: an env
  var pointed at a real database destroys data while the whole suite stays green, and the guard
  costs three lines.
- A mutation that removes a loop's termination guard hangs instead of failing, and the timeout
  kills the shell BEFORE the restore line runs — the tree stays mutated. Mutate the
  assertion-relevant branch (a status check returning `True`, a call deleted), never the
  pagination/termination condition; put the restore in a separate call from the probe.
- Grep the CURRENT file for the exact text before scripting a mutation: the formatter (ruff
  format, prettier) reflows code after the finding was written, so a mutation script matching the
  pre-format spelling fails its own assert and the "mutant" run executes against unchanged code —
  which passes and proves nothing. After restoring, hash-compare the file against the saved copy
  and require the mutant run to have FAILED before trusting the guard test.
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
- Route execution-class work (applying a review's fix list, mechanical migrations) to `worker`;
  reserve `deep` for read-only review and plan depth — this is the user's standing route for fix
  batches. When the user orders a stop-and-switch mid-flight, `stop` the running children and
  re-dispatch the remaining scope as workers starting from the verified tree state
  (`git status`/diff + what each stopped child had reported), not by re-deriving finished work.
- Stopping a child returns its partial output at once, but the batch-complete notification still
  arrives later marked `interrupted` — treat that late message as bookkeeping of work already
  stopped and counted, never as a new result to re-verify or re-dispatch.
- A steer is queued, not guaranteed: it is delivered after the child's current tool calls, and a
  child that finishes before the delivery boundary reports it as `missed_steer`. After any steer
  that changes a binding rule, check the completion entry for that flag — work finished under the
  old rule must be re-briefed and re-verified, not assumed covered.
- Parallel fixers with disjoint file sets can still collide through semantics: when one finding
  removes or changes behavior that another finding's tests assert, sequence the coupled findings
  into one brief and state the new behavior there — fixers briefed per finding in isolation
  reproduce the old behavior's asserts, and the breakage lands on the parent's gate after the
  children already returned green.
- Two failed dispatches on the same fix (the child burning its whole budget just re-reading a
  large module) mean delegation overhead exceeds the fix: apply the delicate edit yourself with
  full context, then dispatch a read-only reviewer over the diff. A third identical dispatch
  repeats the failure.
- Accept a fixer's work only after grepping the diff for each finding's anchor (the renamed
  symbol, the new guard, the changed assert). Summaries arrive truncated, and a child that spent
  its budget on context reading reports success while the target file is untouched.
- When a phase writes tests, pin the test architecture in the brief (in-process TestClient over
  an app factory vs subprocess probes, which paths, which fixtures) — a child picks whatever
  gets it green fastest, and the user reads test files line by line, so a mismatched shape
  costs a re-run of a finished child. If the user rejects the shape mid-run, a `continue`
  dispatch to that same child beats a new one: it already holds the module context and only
  needs the preferred pattern named. See test-driven-development, "Testing Environment-Gated
  App Wiring", for the preferred in-process shape.
- When a child's liveness is disputed (registry says running, the user says it stopped), tail its
  live transcript and act on the last activity — the registry can hold a stalled or dead child as
  `running` for minutes.
- The user counts idle waiting as stopping. While background children run, do the parent-side
  work that doesn't depend on them — re-verify findings in the code yourself, prepare briefs and
  commit messages, draft the report — instead of ending the turn with only a status line.
