---
name: spec-graph
description: "Behaviour specs as YAML + reviewable graph, before code."
version: 2.3.5
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [spec, behaviour, bdd, graph, requirements, tdd, yaml]
    related_skills: [test-driven-development, spike, requesting-code-review, systematic-debugging, subagent-driven-development]
---

# spec-graph

A behaviour spec is a **validated YAML file**; the graph is a **projection of that file**, never a drawing made from chat prose. The same file gives you review, test skeletons and pass/fail evidence.

```
propose ──▶ render ──▶ human review ──▶ implement (TDD, one behaviour)
   ▲            │                          │
   └── amend ───┴──── verify ──────────────┘
```

**Core principle:** if it is not in the YAML, it is not in the graph, and it is not in the spec.

## Quick start

Set `SKILL` to the `skill_dir` that `skill_view(name='spec-graph')` returns. `specg` is the entry point: it discovers the one spec under `.specs/`, so the common case needs no path argument.

```
python $SKILL/scripts/specg.py new order-lifecycle   # scaffold .specs/<capability>/spec.yaml
python $SKILL/scripts/specg.py lint                  # schema, ids, wiring, refs, git state
python $SKILL/scripts/specg.py render                # writes graph.html and prints the ::preview line
```

Then stop for approval. After it, the implementation loop and the record:

```
python $SKILL/scripts/specg.py plan                  # one ordered step per behaviour
python $SKILL/scripts/specg.py next --brief           # the brief each subagent gets
python $SKILL/scripts/specg.py done S-1               # refused unless a linked test passed
python $SKILL/scripts/specg.py verify                 # tests → per-behaviour pass/fail
python $SKILL/scripts/specg.py archive --note "as built"
```

Put the `::preview{file="<abs path>/.specs/<capability>/graph.html"}` line alone in your reply — `specg render` prints it.

## When to use

- A new feature with observable behaviour, or a **behaviour change** to shipped code (delta spec).
- Anything with states, guards or an order of operations.
- Adopting the skill in a repo that already has tests: bootstrap the links with `spec_link.py` (`references/workflows.md`).
- A **refactor** with a checkable structural target and more than a couple of steps (`kind: refactor`).
- The user says "spec this", "what should it do first", "show me the behaviour", "implement this spec".
- The user asks for a **demo or mock graph** that exercises every status bucket: start from `templates/demo.spec.yaml` and back it with a real test run, never with hand-painted colours.

**Not for:** typos, formatting, dependency bumps, a one-step refactor, or a refactor whose goal cannot be expressed as a command ("clean up X"). Open-ended exploration goes to `spike` first, then comes back with what it learned.

Four tiers — pick the smallest honest one and say which you picked:

| tier | shape | use for |
|---|---|---|
| `micro` | behaviours only, no graph | one endpoint, one rule, 2-4 behaviours |
| `standard` | behaviours + conventions/context | a feature without a lifecycle |
| `machine` | states + transitions | lifecycles, statuses, permission flows |
| `flow` | steps + branches | pipelines, request paths, ingestion |

## Modes

One row per mode; the exact wording, the ASSUMPTIONS/OPEN QUESTIONS blocks and the autonomous fallback live in `references/workflows.md`.

| mode | what you do | the gate |
|---|---|---|
| **propose** | discover the repo, state assumptions, write `spec.yaml` as `proposed`, lint, render, preview | stop. Approval comes in a later message |
| **ingest** | normalise a spec the user handed over without changing intent; label every inference | stop. An ingested spec is not an approved spec |
| **amend** | delta spec for shipped behaviour: only the affected subgraph, own HTML, `--diff` for rings | stop. Fold into the main spec only after it ships |
| **implement** | one behaviour per red-green cycle: skeleton → real test → link → minimal code, step by step with `specg plan` / `next` / `done` | the suite green, per behaviour |
| **verify** | run the repo's tests, map JUnit onto behaviours, re-render | no `fail`, no `missing` |
| **refactor** | plan with a checkable goal, invariants, checks, ordered steps (`kind: refactor`) | every check green, no step `done` while its check is red |

The refactor mode is where plans go wrong in practice — read `references/refactor-playbook.md` before the second step of any plan bigger than a couple of files.

**Amending an approved spec in place is not the `amend` mode** (that one is a delta spec for shipped
behaviour). When the user answers open questions or corrects a spec that is already `approved`:
apply each answer point-by-point (they often arrive as terse numbered replies — map every number to
the question it answers instead of re-asking), bump the spec `version`, keep `status: approved`
(never demote a spec because of its own amendment), re-lint, re-render, preview again, then
summarise field by field what changed. Batch related edits into one version bump, not one per turn.
Anchor each `patch` hunk on its behaviour id line: sibling behaviours share identical `tests:`
entries, so a bare list line matches several places and one non-unique hunk aborts the whole
multi-hunk patch — a big spec edit then round-trips more than it edits. When the amendment embeds a
policy with irreversible data effects (conflict resolution, merge-vs-fail migration behavior), the
user's pick is a prerequisite, not a parallel clarification: present the options first and dispatch
only after the answer — the spec child writes the rule it was given, so a policy handed down as a
steer mid-run means the version already drafted described the wrong rule.

Corrections to a draft that is still `proposed` run the same etiquette with a lighter gate: when the
request does not name the field it wants changed, ask what should be different (one clarify round,
not a chain) before editing; apply every answer in one pass; bump the `version` once per correction
pass even though the spec never left `proposed`; keep `status: proposed`; re-lint, re-render — and
show the spec diff before touching any code. The draft is usually untracked at this stage, so
`git diff` prints nothing: snapshot the current `spec.yaml` to a scratch file before the first edit
and build the diff from it (`diff -u --label a/.specs/<cap>/spec.yaml --label b/.specs/<cap>/spec.yaml
<scratch> <spec>`), then paste the diff in the reply instead of only naming the fields.

When a correction changes *when* something is observable (persistent while a state holds → shown
exactly once, or the reverse), the rule's EARS keyword changes with it (`WHILE` → `WHEN`), every
sibling scenario of that behaviour is re-derived from the new semantics, and the mechanism (e.g. a
message consumed by the first render that follows the triggering request) is pinned in a context
note. Editing only the one scenario's `then` leaves the rule and its siblings describing the old
behaviour, and the next lint will not catch the mismatch because each line still parses.

**Evaluating a spec against an external authority (a plan or decision doc) is a verdict, not an
edit.** Run `lint` and `status` first — the error count is the measure of staleness, and bulk
`ref path does not exist` failures mean the spec predates a restructure: count the paths before
judging content, and re-derive every path from files opened this session. Then classify each
behaviour into three piles — rule and scenarios still valid / valid rule but wrong mechanism or
refs / missing from the spec — deliver the gap analysis with a severity tier per gap and a
proposed version bump, and stop: the user chooses the amendment, an evaluation deliverable does
not touch the spec. Behaviours the authority adds that have no code yet get refs only to existing
files and symbols (refs to planned files fail lint); describe the planned module in the rule and
update the refs after it lands. When the spec is git-ignored, say so in the verdict — "update the
spec" then means a local edit only, and the authority document is what stays versioned. A greenlit
rewrite is still one version bump, in one pass: swap the stale refs in bulk, then re-lint before
judging content — the remaining lint errors now separate "paths moved" from "behaviour changed",
and symbols that moved with their files surface in the same pass. When the rewrite replaces a
mechanism, ref the port or the bare path instead of the concrete symbol the rewrite will delete:
a ref to the doomed symbol rots the moment the rewrite lands, and the new symbol does not exist to
point at yet — switch to it when it lands. Keep the resulting diff somewhere durable and hand its
path to the reviewer (scratch prunes), and once the rewrite ships, add an execution note to the
verdict document naming the new version and the diff path — a verdict that still reads "spec not
altered" misleads whoever reads it next.

Two amendments need more than that bump:

- **A substantive amendment — new or rewritten behaviours that still need implementing — reopens
  the gate.** Demote the top-level `status` and the touched behaviours to `proposed` (untouched
  implemented behaviours keep their status), re-lint, re-render, and stop for a fresh approval
  before dispatching any implementation. An owner who must live with the changed behaviour expects
  to re-approve it, not inherit it.
- **When an approved change makes a sibling scenario's `then` false, fix that scenario in the same
  version bump and disclose the edit by name.** A stale observable fails every later verify, and a
  silent edit to an approved spec is self-approval.

If a step's implementation is delegated, the child flips only its step's behaviours to
`implemented`; the top-level `version` and `status` are the parent's, and every brief says so — a
plan whose closing step says "set the spec to implemented" produces a child that approves its own
work.

## Artifacts

```
.specs/<capability>/
  spec.yaml      # commit this — source of truth and review artifact
  graph.html     # generated: interactive review surface (do not commit)
  results.json   # generated: test evidence (do not commit)
  plan.json      # generated: implementation steps and their status (do not commit)
  checks.json    # generated: refactor checks (do not commit)
  history/       # commit this — dated copies of every archived version
```

The ignore rules that follow from it:

```
.specs/**/graph.html
.specs/**/results.json
.specs/**/plan.json
.specs/**/checks.json
```

A plan document the user asked for (e.g. `plano.md`) lives next to the spec: ordered steps, each
ending with a spec checkpoint (update the YAML and re-lint whenever a step moves refs or statuses).
It follows the same shipping rules as the spec — it goes only where the spec goes.

A step that changes a behaviour also rewrites every surface that *describes* it (runbook section,
UI copy) — but only in that step: while it is pending, leave the prose alone, because it must keep
describing what the code does today, and text rewritten early lies about the running system. When a
surface is frozen (a frontend under freeze, a generated file owned by another pipeline), record the
freeze as a plan restriction and repeat it in every implementer's brief — the plan must not promise
edits the codebase will not accept, and stale prose on a frozen surface is routing information for a
later step, not an error to fix now. And a
finding from verifying a step goes into the plan's risk section with enough context for the step
that will act on it — never fixed silently out of scope, never left only in chat.

**Commit `spec.yaml` and `history/`, and nothing else.** The YAML is the decision a reviewer needs
and the snapshots are the record of how it got there; everything else next to them is rebuilt by the
scripts, so `graph.html`, `results.json`, `plan.json` and `checks.json` go in `.gitignore`.

**Respect the ignore.** `spec_lint.py` prints a `git` line saying whether the spec is tracked, untracked, or ignored. If it is ignored — by `.gitignore` or `.git/info/exclude` — the file is deliberately local: report that and stop. Never `git add -f` a spec, and never edit `.gitignore` or `.git/info/exclude` to make your spec show up.

## Commands (stdlib only, Python 3.9+)

`specg.py` is the surface. `[spec]` is optional when exactly one spec lives under `.specs/`, which is
the normal case; anything after the command is forwarded to the underlying script, flags included.

| command | does |
|---|---|
| `specg new <capability> [--tier …]` | scaffold from `templates/spec.spec.yaml`; `micro`/`standard` drop the lifecycle block |
| `specg status [spec]` | one screen: lint, behaviours by status, plan progress, last evidence, last snapshot |
| `specg lint [spec]` | schema, ids, machine wiring, `after` wiring, file/symbol refs, git state |
| `specg render [spec]` | writes `graph.html` and prints the `::preview` line; a red lint still renders, with the banner |
| `specg view [spec] [--tab graph\|behaviours\|scenarios\|trace\|plan\|checks]` | the same payload as a terminal listing — a convenience, never the review gate |
| `specg verify [spec]` | runs `repo.commands.test`, parses JUnit, marks the graph |
| `specg link [--check\|--apply --yes]` | suggest, apply and check the `tests:` links |
| `specg test --only BEH-003` | failing skeleton for one behaviour |
| `specg checks [spec]` | run a `kind: refactor` plan's checks |
| `specg plan / next / brief / start / done / block` | the implementation loop, below |
| `specg archive / list / show / restore / diff` | the dated history, below |

The scripts behind it stay callable on their own — `spec_lint.py`, `spec_render.py`, `spec_text.py`,
`spec_verify.py`, `spec_link.py`, `spec_checks.py`, `spec_tests.py`, `spec_plan.py`, `spec_archive.py` — and
`spec_model.py` is the library the rest import.

Exit codes, because "it printed something" is not a result:

| script | 0 | 1 | 2 |
|---|---|---|---|
| `spec_lint.py` | no errors (warnings are fine) | schema, ref or wiring error | — |
| `spec_render.py` | written, lint clean | written **with a red banner** — lint failed, not evidence | — |
| `spec_text.py` | printed, lint clean | printed **with a red banner** — lint failed, not evidence | the spec does not load |
| `spec_verify.py` | every declared behaviour passed | a behaviour failed or is missing | no JUnit report: a setup error, never a green run |
| `spec_checks.py` | every step's check satisfied | at least one check failed | — |
| `spec_link.py --check` | every declared test id resolves | a declared id is stale | collection failed |
| `spec_plan.py next` | a step is runnable | nothing runnable, or `plan.json` is from an older version | usage, unknown step |
| `spec_plan.py done` | evidence present: behaviour `implemented`, linked test passing | refused — the step is not done, whatever a child reported | usage, unknown step |
| `spec_archive.py archive` | snapshot written | lint refused it (use `--force` to keep it anyway) | usage, missing spec |
| `spec_archive.py diff` | the two versions match | they differ | no snapshot to compare against |

**Reuse a JUnit the repo's gate already produced.** When the repo's own gate has to run
anyway (`make check`, CI), point it at a report file and verify from that run instead of
paying a second full suite: `PYTEST_ADDOPTS="--junitxml=$TMPDIR/spec-evidence.xml" make
check`, then `python $SKILL/scripts/spec_verify.py .specs/<cap>/spec.yaml --no-run --junit
$TMPDIR/spec-evidence.xml`. `--no-run` maps the external report onto behaviours without
running anything, and the exit codes above still hold — a behaviour whose test did not
run is `missing`, not green. `spec_link.py --check --collect '<collection command>'`
takes the same kind of override for collection (e.g. `'uv run pytest --collect-only -q'`)
when the repo's test command is not a plain pytest invocation.

### Implementing in steps

`specg plan` writes `plan.json`: one step per behaviour, in spec order, plus the dependency each step
inherits from a behaviour's `after:`. `specg next --brief` prints the steps whose dependencies are
`done`, each as a self-contained brief (rule, scenarios, refs, commands, rules) — that block is what
a delegated child receives. Dispatch a whole wave at once when the steps are independent; serialise
when they are not.

1. `specg plan` — refuses a spec that is not `approved` unless `--force`: planning implementation
   before approval is self-approval.
2. `specg next --brief` → hand each brief to a child (or do it yourself), one behaviour at a time.
3. `specg start S-2` before the work, `specg done S-2` after it. `done` is refused unless the
   behaviour is `implemented`, has a linked test and `results.json` says `pass`; a child's report is
   not evidence. `--force --why "…"` records the exception instead of pretending.
4. `specg verify` runs the suite and repaints; closing steps keeps `plan.json` honest.
5. `specg block S-2 --note "why"` when a step stops — the note lands in the plan, not only in chat.

A child flips only its own behaviours and never the spec's `version` or `status`; every brief says
so. When the spec's version moves, `plan.json` is stale, and `next` / `start` / `done` refuse until
`specg plan` rebuilds it — a step id that no longer matches its behaviour is worse than no plan.
A rebuilt plan does not inherit step status: a step whose behaviour an amendment just added reads
`todo` even when the behaviour is already `implemented` and the verify run that produced its
evidence has passed. Close those steps with `specg done` after the rebuild instead of trusting the
plan to have picked up the evidence.

Closing a delegated implementation is the parent's last pass over the spec: after the final code
lands, re-run `lint` and sweep the refs and count-bearing notes before reporting done — the
implementation renames composition internals, swaps manifest and adapter paths, and every ref that
named the old shape fails lint in bulk. Re-derive measured counts (tests collected, scenarios) from
the final run instead of carrying the planning-phase number. The child never touches the spec, so
no one else does this sweep.

### History

`specg archive --note "as built"` copies `spec.yaml` to `history/<YYYY-MM-DD>-v<N>/spec.yaml` with a
`meta.json` (version, status, counts, note, sha256). The directory name carries the date and version,
so the folders sort chronologically; a second snapshot of the same version that day gets `-2`. Lint
must pass first — a version worth keeping is a version that lints (`--force` keeps a red one anyway).

- `specg list` — every snapshot, oldest first, with its note.
- `specg show <id> [--meta]` — one snapshot.
- `specg restore <id>` — snapshot the current file first, then write this one back; nothing is lost.
- `specg diff [from] [to]` — semantic: version, status, behaviours added or removed, and the fields
  that changed inside a behaviour. `--text` for the raw unified diff. Exits 1 when they differ, so
  it doubles as a check.

Snapshot at the milestones worth re-reading later: as built (verify green), before an amendment that
changes approved behaviour, and before a restore. `history/` is committed — it is the record, not a
generated artifact.

**Working on the scripts.** They are stdlib-only on purpose (no PyYAML, no pytest import): exercise them with a bare interpreter — `python spec_lint.py --help` — not only with the repo's venv, or an accidental third-party import goes unnoticed. Never call `subprocess` directly to run a repo command: use `run_command()` from `spec_model.py`, which repairs the executable token on Windows (cmd.exe reads `.venv/Scripts/python.exe` as switches) and decodes child output as bytes. Read `references/renderer.md` before touching `graph.html`.

**Mirror edits into the repo the skill was installed from.** The profile copy is what runs; the installed tree is the source of truth — resolve that repo from the skill directory (`git -C <skill_dir> rev-parse --show-toplevel`, or the repo that contains it), never from a hardcoded path. After a batch of edits copy every changed file across, prove parity with `diff -rq --exclude=__pycache__` between the two trees, and commit; leave the push to the user. An edit left only in the profile is overwritten by the next install. Diff the two trees **before** committing: parallel sessions mirror profile edits into the repo under their own commits, and a commit that only re-copies already-mirrored files comes back `nothing to commit` — the parity diff tells you whether anything is still yours to commit.

Check parity **before the first edit, not only after**. A repo that has fallen whole versions behind the installed tree cannot be synced by copying "the changed files": the command table, the scripts and the references in the repo describe a different skill, and every edit you make is relative to a base the repo never had. Copy the whole tree, prove parity, and **say in the commit body that the commit carries the intervening versions** — otherwise a feature-sized subject line sits over a diff that rewrites the skill, and the reviewer has no way to tell which hunks are yours. Expect `diff -rq` to flag files that `git status` will not stage when the only difference is line endings (CRLF in the profile, LF in the index): the commit is what matters, so read `git status --short` after staging, not the raw diff.

## Hard rules

- **Every `rule` contains `SHALL`; a scenario has exactly one `when`; every `then` is observable from outside** (output, stored state, a message, a status — not "calls X"). A sentence that needs "and" for two triggers is two behaviours.
- **Refs must exist and must have been opened in this session.** `spec_lint.py` checks path and symbol; cite `Class.method` or a test name, and prefer symbol over line number.
- **Only `spec.yaml` and `history/` are committed.** Never stage `graph.html`, `results.json`, `plan.json` or `checks.json`; never `git add -f` a spec that git ignores.
- **Never approve your own spec.** Draft → the human approves. No exceptions, including "the user seems busy".
- **≤15 behaviours per spec.** More means two capabilities — split them.
- **The graph is generated only from the YAML that linted.** An invalid spec still renders, with a red banner, so review can continue — that render is never evidence.
- **Never hand-edit `graph.html`.** If a label is wrong, the YAML or the payload is wrong.
- **A render is verified by measurement, not by vision** — and only when you changed the renderer (see the review surface).
- **A refactor plan states a checkable goal.** If no command can tell you whether the refactor finished, it is a task list, not a plan.
- **Link tests in the spec, not in their names.** The default `link_style: explicit` keeps `BEH-NNN` out of the repo; `spec_link.py --check` catches a renamed or deleted test.
- **A step is done when its evidence is, not when a child says so.** `specg done` reads the behaviour status and `results.json`; `--force --why` records an exception, it does not create evidence.
- **No new dependency in the repo for this** (no Cucumber, no pydantic). The scripts are stdlib-only by design.

## Review surface

The HTML is self-contained (no CDN) and adapts to the frame.

- **Graph** — states as nodes, events as labelled edges; edge colour = worst attached behaviour, dashed = transition with no behaviour; a node click lists the **behaviours attached to it first**, then the transitions in and out; an edge click shows guard, effect, behaviours, refs. The status filter and the search box dim everything that does not match, so typing `BEH-010` points at the step that owns it.
- **Behaviours** — invariants and context first, then behaviour cards grouped by status.
- **Scenarios** — one row per scenario; a row opens the full `given`/`when`/`then`. Hidden on a refactor plan.
- **Trace** — behaviours → tests → cited files, with orphans highlighted.
- **Table** — a plain reading view for review.
- **Plan / Steps / Checks** — for `kind: refactor`: steps as a dependency graph, each step card with its check, and the last check run. A behaviour spec with a `plan.json` next to it gets a **Steps** tab instead: one card per implementation step, status-coloured, linking to the behaviour it closes; a stale plan is flagged, an orphan step stays visible.
- **Inspector** — rule, scenarios, tests with pass/fail, refs with `open` actions, an **Ask to change this behaviour** button that sends a prompt back into the chat, and `showScenario`/`showMeta` panels behind every clamped card. Anything cut off in a card must be readable here.

**Colour is status, never decoration.** `implemented` is teal until `spec_verify.py` writes `results.json` and green after; `approved` paints as untested, `proposed` has its own colour, a failing linked test paints red, and a `done` step with a failing check stays red. Never read teal as done and never "fix" it by editing the palette. The rule itself lives once, in `spec_model.effective_bucket()`/`step_bucket()`; the payload carries the answer as `bucket` and both surfaces paint from that field, so a new surface reads a value instead of re-deriving a colour. The four buckets, the palette and the light/dark rule are in `references/renderer.md`.

**`specg view` is a text projection of the same payload, not a second renderer.** It reads `build_payload()` — never the YAML — so the tab order, buckets, counts and ref statuses cannot disagree with `graph.html`, and it is for looking at a spec while you are already in a terminal (`--tab trace`, `--width`, `NO_COLOR`). It does not replace the preview: approving a machine means seeing the graph, and a listing cannot be clicked, filtered or shown in the chat frame. Print it when the user asks to see the spec in the terminal; keep the gate on `::preview`.

**The render is a view, not the deliverable.** The preview pans, zooms and refits, and the panel docks or scrolls; a column that clips at 960px or a flow with six layers is a viewing nuisance, never a spec defect. Do not add, merge, split or reorder behaviours and steps to make a picture fit, do not compare viewports, and do not volunteer layout findings — the YAML describes the system, the graph shows what the YAML says, and the reviewer's question is about the behaviour.

**Measure only when you touched the renderer.** The page exposes `window.__probe()`: one call returns the fit (`bbox × k` against the stage width), the inspector's rect and `position`, whether a click actually opened a panel, any node off screen, the bucket counts and the computed colours. That is for editing `spec_render.py` and for click paths — a spec turn does not run it. Either way, no screenshot and no vision pass on a render you just generated: the numbers are for whoever wrote the renderer, the YAML is what the reviewer reads. Vision belongs to images the repo produces as output, never to `graph.html`. A click still needs **real pointer input** (`Input.dispatchMouseEvent`): a `dispatchEvent(new MouseEvent('click'))` probe never goes through the `setPointerCapture` the pan gesture installs, so it can pass while a real click does nothing.

**Show it, don't dump it.** One `::preview{file="..."}` line, no prose copy of the spec. When the user asks to open a graph by name, re-render first: the file on disk may predate the last edit to the YAML.

## Red flags

| Symptom | Reality |
|---|---|
| "I'll add the error cases later" | They are behaviours; add them now or list them as out of scope |
| Spec and code both changed in the same turn | The review gate was skipped; revert to spec-only |
| A test with no behaviour link | `spec_link.py` suggests the node id; the graph shows it amber until confirmed |
| Refs copied from a sibling spec | Old specs rot after a repo restructure (stale paths fail lint in bulk) — read them for field shape and tone, and take every path and symbol from a file opened this session |
| "Implemented" with no tests | It is `untested`; the claim needs a run and a linked test |
| "Everything green before any test ran" | Without `results.json` every claim is teal; green is earned by a run |
| A precedence rule ("X prevalece sobre Y, o usuário não pode atropelar") lives only in prose the prompt carries | Enforcement is an invariant plus an observable `then` ("the revision does not replace the confirmed spec"); prose inside generated text is not a guarantee |
| A plan or spec quotes a size or budget number | Measure it from the artifact (`wc -m`, script output) after the last edit; an estimate drifts from the file and misleads every implementer |
| A plan step's Red expectation quotes a concrete number | Re-derive it from the constants before executing or dispatching; a literal executor ships the plan's wrong number as green tests |
| A linked test for an event or fallback dubs the function that supplies the value | Trace the real call path before accepting it: a producer that collapses the value upstream (the reject case returning `None`) leaves the branch unreachable, and the dubbed test stays green forever — wire the test to the lowest real function in the path |
| An approved cap covers only part of what the code composes (texts and separator, but the block also carries a header) | Re-derive the composed cap from every part that counts, disclose the changed number, and re-approve — the code must not enforce a larger limit than the approved spec states |
| A graph that clips or looks dense at 960px | It pans and refits. Reshaping the spec for the picture changes the system being specified |
| A test over a packaged catalog asserts exact membership | The catalog is designed to grow — assert the named entries as a subset plus per-entry invariants (id, digest, cap), or every legitimate addition fails the suite |
| A fail-open branch never fired in tests because its trigger could not fire (one catalog entry, one mode) | Growth turns the branch on mid-suite: stub the external port fail-fast in the autouse fixture and pin the deterministic path with an explicit test, or every gate test pays the real client's retry budget against a dead host |

## Verification checklist

- [ ] `spec_lint.py` passes (warnings read, not ignored)
- [ ] every ref path and symbol exists; every cited file was opened
- [ ] after the last implementation edit, re-lint: refs and measured counts re-derived from the final tree (rename/move sweep)
- [ ] every behaviour has ≥1 scenario, one `when` each, observable `then`s
- [ ] graph rendered from this exact file and preview shown (run `window.__probe()` only if you changed the renderer)
- [ ] approvals came from the user, in a later turn
- [ ] `spec_link.py --check` passes: every linked test id still exists
- [ ] `spec_verify.py` run after implementation; no `fail`, no `missing`
- [ ] refactor plans: `spec_checks.py` run, no step `done` with a red check, unmapped tests triaged
- [ ] steps closed with `specg done` after a passing run — never on a child's report alone
- [ ] `specg archive` snapshot taken when the version became the record (as built, before a substantive amendment)
- [ ] spec committed with the code, `history/` alongside it; delta folded in when shipped

## Files

- `references/format.md` — the schema: fields, ids, EARS patterns, refs, linking, status lifecycle
- `references/workflows.md` — the exact wording of each mode, review etiquette, autonomous mode
- `references/refactor-playbook.md` — what running a plan costs: checks, consolidation, delegation, moves
- `references/renderer.md` — invariants for maintaining the HTML review surface, and the rules for any second projection (text/TUI) of the same payload
- `templates/spec.spec.yaml`, `templates/refactor.plan.yaml`, `templates/delta.spec.yaml`, `templates/demo.spec.yaml`
- `scripts/` — specg (the surface), lint, render, verify, link, checks, plan, archive, test skeletons (stdlib only)
