# Bridging OpenSpec and spec-graph

OpenSpec (Fission-AI, npm `@fission-ai/openspec`) and spec-graph occupy the same
slot in the flow — propose → human review → implement → archive — and compete
for the same role: source of truth for behaviour. They integrate as a division
of labour, not by one absorbing the other.

## Division of roles

- **OpenSpec owns the prose contract and the change history.**
  `openspec/specs/<capability>/spec.md` is the as-built contract;
  `openspec/changes/<change>/` carries proposal, spec deltas, design and tasks;
  `openspec archive` merges a change into the specs with a per-requirement diff
  and dates it.
- **spec-graph owns the evidence.** The delta YAML gives the graph, the code
  refs and the test links; `results.json` is the only thing that may say
  "passed". **Never treat the OpenSpec markdown as evidence of passing
  behaviour** — `verify-change` is the agent reading the code, not a run, and
  its task checkboxes are self-reported.

## When to pick which integration

| situation | do |
|---|---|
| repo already uses OpenSpec; a change needs a review surface, refs or test links | import the change JSON into a delta YAML (bridge, below) |
| a spec-graph repo wants OpenSpec's archive and history | export the delta YAML to `spec.md`, validate, archive |
| the team wants `openspec propose` to emit validated YAML | schema fork (`openspec schema fork`, experimental) — only with an explicit mandate |
| "just add OpenSpec to the repo" | ask what needs evidence first; coexistence without a bridge duplicates the source of truth and one copy drifts |

## The bridge

`scripts/openspec_bridge.py` (stdlib only; export reuses `spec_model`'s parser):

    # import: change JSON -> delta spec YAML
    openspec show <change> --json > /tmp/change.json
    python $SKILL/scripts/openspec_bridge.py import --json-file /tmp/change.json \
      --map .specs/<capability>/openspec-map.json \
      -o .specs/<capability>/delta-<change>.yaml
    # fill current/new/objective from the change proposal, then lint + render
    python $SKILL/scripts/spec_lint.py .specs/<capability>/delta-<change>.yaml
    python $SKILL/scripts/spec_render.py .specs/<capability>/delta-<change>.yaml \
      --diff .specs/<capability>/spec.yaml \
      --out .specs/<capability>/delta-<change>.html

    # export: delta YAML -> OpenSpec spec.md
    python $SKILL/scripts/openspec_bridge.py export \
      .specs/<capability>/delta-<change>.yaml \
      -o openspec/changes/<change>/specs/<capability>/spec.md
    openspec validate <change>   # before archive

The import refuses to write when a requirement cannot be translated (see the
pitfalls): it exits 1 with a problem list instead of emitting a guess. Fill the
`current`/`new`/`objective` placeholders from the change proposal before review —
a proposed spec with placeholder prose is not reviewable.

## Translation pitfalls

- **OpenSpec has no ids.** Requirements and scenarios are known only by name;
  spec-graph requires stable `BEH-NNN`/`SC-NNN`. The `--map` file mints each id
  once and reuses it on every re-import — without it, renumbering breaks every
  linked test id the first time the markdown is edited.
- **`MUST` is valid OpenSpec and fails spec-graph lint** (the linter greps the
  literal `SHALL`). Rewriting it changes the contract text — an editor decision:
  fix the markdown, or pass `--allow-must` deliberately.
- **A scenario with two `WHEN` clauses, none, or unparsed bullets** is valid
  OpenSpec and untranslatable. The import refuses; split or reword the scenario
  in the markdown.
- **`MODIFIED`/`REMOVED`/`RENAMED` operations have no behaviour counterpart.**
  They are edits to the shipped spec: match the requirement by name against the
  main `spec.yaml`, keep the id it shipped with, and let
  `spec_render.py --diff` ring the change. The import reports the operation as a
  problem rather than guessing.
- **Capability size.** OpenSpec allows any number of requirements per
  capability; spec-graph caps at 15 behaviours — a larger capability must be
  split during import, and each split keeps its own map file.
- **One editable prose copy is one too many.** If both `openspec/` markdown and
  the YAML stay hand-editable, one drifts. Give each fact one owner: the YAML
  owns behaviour evidence, the markdown owns the published contract, and the
  bridge is the only path between them.
- **Dependency budget.** OpenSpec is a Node CLI plus its own skill tree in
  `.agents/skills/`. Keep that dependency in the planning workflow, never inside
  the spec-graph scripts, which stay stdlib-only.
- **Version skew.** Check `openspec --version` against the documentation you are
  following before trusting new features — the npm resolution and the published
  docs have diverged.
