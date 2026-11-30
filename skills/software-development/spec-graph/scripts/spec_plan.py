#!/usr/bin/env python3
"""Turn an approved behaviour spec into ordered steps and briefs for subagents.

`plan.json` sits next to the spec: one step per behaviour, `status` per step,
and the dependency each step inherits from a behaviour's `after:` list. It is a
generated file — `graph.html` and `results.json` are its siblings and none of
the three belongs in git.

    plan <spec> [--force]      build or refresh plan.json, print the steps
    next <spec> [--brief]      steps whose dependencies are done (--brief prints them)
    brief <spec> <S-N>         one step as a self-contained instruction block
    start <spec> <S-N>         todo → doing, after checking the dependencies
    done <spec> <S-N>          refuse unless the behaviour is implemented and passing
    block <spec> <S-N> --note  record why the step stopped

The gate this file protects is the one the skill already states: a step is done
when its behaviour has a test that passed, not when a child says so. `done`
reads `results.json` and the behaviour's status; `--force --why "..."` records
an exception in the plan instead of pretending the evidence exists.

Exit codes: 0 ok, 1 refused (gate, dependency, nothing runnable), 2 usage.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spec_model import SpecError, _as_list, load_spec  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
STEP_ORDER = ("todo", "doing", "done", "blocked")


def plan_path(spec_path: Path) -> Path:
    return spec_path.parent / "plan.json"


def load_plan(spec_path: Path) -> dict:
    path = plan_path(spec_path)
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def behaviours_of(spec) -> list[dict]:
    return [b for b in _as_list(spec.data.get("behaviours")) if isinstance(b, dict) and b.get("id")]


def build_steps(spec) -> tuple[list[dict], list[str]]:
    behaviours = behaviours_of(spec)
    previous = [s for s in (load_plan(spec.path).get("steps") or []) if isinstance(s, dict)]
    previous_by_beh = {str(s.get("behaviour")): s for s in previous}
    previous_by_id = {str(s.get("id")): s for s in previous}
    warnings: list[str] = []

    # Step ids are allocated once and kept: a behaviour keeps its S-N for the
    # life of the plan, so a note written by a child stays attached to it.
    used = []
    for sid in previous_by_id:
        if sid.startswith("S-") and sid[2:].isdigit():
            used.append(int(sid[2:]))
    next_id = max(used) + 1 if used else 1

    steps: list[dict] = []
    step_of: dict[str, str] = {}
    for beh in behaviours:
        bid = str(beh["id"])
        old = previous_by_beh.get(bid) or {}
        sid = str(old.get("id") or f"S-{next_id}")
        if not old.get("id"):
            next_id += 1
        step_of[bid] = sid
        steps.append({
            "id": sid,
            "behaviour": bid,
            "title": beh.get("title") or "",
            "depends_on": [],
            "status": old.get("status") or "todo",
            "note": old.get("note") or "",
        })

    by_id = {str(b["id"]): b for b in behaviours}
    for sid, old in previous_by_id.items():
        if str(old.get("behaviour")) not in by_id:
            warnings.append(f"{sid} dropped: {old.get('behaviour')} is no longer in the spec")
    for step in steps:
        beh = by_id[step["behaviour"]]
        deps = []
        for dep in _as_list(beh.get("after")):
            dep = str(dep)
            if dep in step_of:
                deps.append(step_of[dep])
            elif dep not in by_id:
                warnings.append(f"{step['behaviour']} waits on unknown behaviour {dep!r} (`after`)")
        if not deps:
            # No `after:` in the spec: keep whatever the plan file already says,
            # so an order agreed by hand survives a refresh.
            deps = [str(d) for d in _as_list((previous_by_id.get(step["id"]) or {}).get("depends_on"))]
        step["depends_on"] = deps
    return steps, warnings


def show_path(path: Path) -> str:
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def save_plan(spec, steps: list[dict]) -> Path:
    path = plan_path(spec.path)
    payload = {
        "spec": spec.data.get("spec"),
        "version": spec.data.get("version"),
        "status": spec.data.get("status"),
        "generated": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "steps": steps,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def step_by_id(plan: dict, sid: str) -> dict:
    for step in plan.get("steps") or []:
        if str(step.get("id")) == sid:
            return step
    raise SpecError(f"no step {sid!r} in plan.json")


def runnable(plan: dict) -> list[dict]:
    done = {str(s["id"]) for s in plan.get("steps") or [] if s.get("status") == "done"}
    out = []
    for step in plan.get("steps") or []:
        if step.get("status") != "todo":
            continue
        if all(str(dep) in done for dep in _as_list(step.get("depends_on"))):
            out.append(step)
    return out


def _scenario_lines(beh: dict) -> list[str]:
    out = []
    for sc in _as_list(beh.get("scenarios")):
        if not isinstance(sc, dict):
            continue
        out.append(f"  {sc.get('id', '?')}")
        given = _as_list(sc.get("given"))
        if given:
            out.append("    given: " + " · ".join(str(g) for g in given))
        out.append("    when:  " + str(sc.get("when") or ""))
        for outcome in _as_list(sc.get("then")):
            out.append("    then:  " + str(outcome))
    return out


def brief(spec, step: dict) -> str:
    beh = next((b for b in behaviours_of(spec) if str(b.get("id")) == step["behaviour"]), {})
    refs = [str((r or {}).get("path")) for r in _as_list(beh.get("refs")) if isinstance(r, dict)]
    test_cmd = ((spec.data.get("repo") or {}).get("commands") or {}).get("test") or "<repo test command>"
    dep_text = ", ".join(_as_list(step.get("depends_on"))) or "none"
    spec_rel = spec.path
    try:
        spec_rel = spec.path.relative_to(Path.cwd())
    except ValueError:
        pass
    lines = [
        f"=== {step['id']} · {step['behaviour']} · {beh.get('title') or ''} ===",
        f"spec      {spec_rel}  (v{spec.data.get('version')} [{spec.data.get('status')}])",
        f"depends   {dep_text}",
        "",
        "RULE",
        f"  {beh.get('rule') or ''}",
        "",
        "SCENARIOS — every one must pass",
        *_scenario_lines(beh),
        "",
        "WHERE",
        *([f"  {p}" for p in refs] or ["  (no refs cited: search the repo for the code that owns this behaviour)"]),
        "",
        "DO",
        "  1. Write the failing test(s) first, named the way this repo names tests.",
        f"     Add them to `tests:` of {step['behaviour']} in the spec — the mapping lives there, not in the test name.",
        "  2. Minimal code until they pass. One behaviour, one red-green cycle: do not touch other behaviours.",
        f"  3. Flip ONLY {step['behaviour']} to `implemented`. Leave the spec's top-level `version` and `status` alone.",
        f"  4. Prove it:  python {SCRIPTS / 'specg.py'} verify {spec_rel}",
        f"     (runs: {test_cmd}; then lint + render)",
        "  5. Report back: tests added, files touched, the verify exit code, and anything that diverged from the spec.",
        "",
        "RULES",
        "  - Never hand-edit graph.html, results.json or plan.json.",
        "  - Never approve the spec, never bump its version — that is the owner's call.",
        "  - If the spec is wrong, stop and report it. A silent edit to a rule is self-approval.",
        f"  - Write code, tests and comments in this repository's language.",
    ]
    return "\n".join(lines)


def _fail(message: str) -> int:
    print(f"✗ {message}", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="build or refresh plan.json")
    p_plan.add_argument("spec")
    p_plan.add_argument("--force", action="store_true", help="plan a spec that is not approved")
    p_plan.add_argument("--json", action="store_true")

    p_next = sub.add_parser("next", help="steps ready to run")
    p_next.add_argument("spec")
    p_next.add_argument("--brief", action="store_true", help="print the full brief of each runnable step")
    p_next.add_argument("--json", action="store_true")

    p_brief = sub.add_parser("brief", help="one step as an instruction block")
    p_brief.add_argument("spec")
    p_brief.add_argument("step")

    p_start = sub.add_parser("start", help="mark a step doing")
    p_start.add_argument("spec")
    p_start.add_argument("step")

    p_done = sub.add_parser("done", help="close a step, with evidence")
    p_done.add_argument("spec")
    p_done.add_argument("step")
    p_done.add_argument("--note", default="")
    p_done.add_argument("--force", action="store_true")
    p_done.add_argument("--why", default="", help="the reason an exception is allowed")

    p_block = sub.add_parser("block", help="stop a step and say why")
    p_block.add_argument("spec")
    p_block.add_argument("step")
    p_block.add_argument("--note", required=True)

    args = parser.parse_args(argv)

    try:
        spec = load_spec(args.spec)
        if (spec.data.get("kind") or "behaviour") == "refactor":
            return _fail("a refactor plan already carries steps and checks; use spec_checks.py")

        if args.command == "plan":
            status = spec.data.get("status")
            if status not in ("approved", "implemented") and not args.force:
                return _fail(
                    f"spec is {status!r}: planning implementation before approval is self-approval. "
                    "Get the spec approved, or pass --force to explore the order."
                )
            steps, warnings = build_steps(spec)
            if not steps:
                return _fail("the spec declares no behaviours to plan")
            path = save_plan(spec, steps)
            for warning in warnings:
                print(f"! {warning}", file=sys.stderr)
            if args.json:
                print(json.dumps(json.loads(path.read_text(encoding="utf-8")), indent=2, ensure_ascii=False))
                return 0
            done = sum(1 for s in steps if s["status"] == "done")
            print(f"plan  {path.name}  {len(steps)} steps · {done} done")
            for step in steps:
                deps = ",".join(_as_list(step["depends_on"])) or "-"
                print(f"  {step['id']:5} {step['behaviour']}  {step['status']:<8} deps {deps:<8} {step['title']}")
            ready = runnable({"steps": steps})
            if ready:
                print(f"next: {', '.join(s['id'] for s in ready)}  →  specg next {show_path(spec.path)}")
            return 0

        plan = load_plan(spec.path)
        if not plan.get("steps"):
            return _fail(f"no plan.json next to {spec.path} — run: plan {args.spec}")
        if plan.get("version") != spec.data.get("version"):
            return _fail(
                f"plan.json was built for v{plan.get('version')} and the spec is v{spec.data.get('version')}: "
                "steps no longer match behaviours. Refresh it: specg plan"
            )
        plan["steps"] = [{**s, "title": s.get("title") or ""} for s in plan["steps"]]

        if args.command == "next":
            ready = runnable(plan)
            if not ready:
                pending = [s for s in plan["steps"] if s.get("status") != "done"]
                if pending:
                    print("no runnable step: " + ", ".join(f"{s['id']} ({s['status']})" for s in pending) + " — unblock or finish the dependency")
                else:
                    print("plan complete — every step is done")
                return 1
            if args.json:
                print(json.dumps(ready, indent=2, ensure_ascii=False))
                return 0
            print("\n".join(f"{s['id']:5} {s['behaviour']}  {s['title']}" for s in ready))
            if args.brief:
                for step in ready:
                    print()
                    print(brief(spec, step))
            return 0

        step = step_by_id(plan, args.step)

        if args.command == "brief":
            print(brief(spec, step))
            return 0

        if args.command == "start":
            blocking = [str(d) for d in _as_list(step.get("depends_on"))
                        if str(d) not in {str(s["id"]) for s in plan["steps"] if s.get("status") == "done"}]
            if blocking:
                return _fail(f"{step['id']} waits on {', '.join(blocking)}")
            step["status"] = "doing"
            save_plan(spec, plan["steps"])
            print(f"✓ {step['id']} doing — {step['behaviour']} {step.get('title') or ''}")
            return 0

        if args.command == "block":
            step["status"] = "blocked"
            step["note"] = args.note
            save_plan(spec, plan["steps"])
            print(f"✓ {step['id']} blocked — {args.note}")
            return 0

        if args.command == "done":
            beh = next((b for b in behaviours_of(spec) if str(b.get("id")) == step["behaviour"]), None)
            if beh is None:
                return _fail(f"{step['behaviour']} is no longer in the spec — refresh the plan")
            problems = []
            if beh.get("status") != "implemented":
                problems.append(f"behaviour is {beh.get('status')!r}, not `implemented`")
            if not _as_list(beh.get("tests")):
                problems.append("no tests linked in the spec")
            results_path = spec.path.parent / "results.json"
            if results_path.is_file():
                row = (json.loads(results_path.read_text(encoding="utf-8")).get("behaviours") or {}).get(step["behaviour"]) or {}
                if row.get("status") != "pass":
                    problems.append(f"results.json says {row.get('status') or 'nothing'} for {step['behaviour']}")
            else:
                problems.append("no results.json — run specg verify")
            if problems and not (args.force and args.why):
                for problem in problems:
                    print(f"✗ {step['id']}: {problem}", file=sys.stderr)
                print("  a step is done when its behaviour has a test that passed; "
                      "use --force --why \"...\" to record an exception", file=sys.stderr)
                return 1
            step["status"] = "done"
            note = args.note or ("forced: " + args.why if problems else "")
            if note:
                step["note"] = note
            save_plan(spec, plan["steps"])
            print(f"✓ {step['id']} done — {step['behaviour']}" + (f"  ({note})" if note else ""))
            remaining = [s for s in plan["steps"] if s.get("status") != "done"]
            print(f"  {len(plan['steps']) - len(remaining)}/{len(plan['steps'])} steps done"
                  + ("" if not remaining else " · next: " + ", ".join(s["id"] for s in runnable(plan))))
            return 0

    except SpecError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2

    return 2


if __name__ == "__main__":
    sys.exit(main())
