#!/usr/bin/env python3
"""One entry point for every spec-graph script.

    specg new order-lifecycle            scaffold .specs/order-lifecycle/spec.yaml
    specg status [spec]                  one screen: lint, behaviours, plan, history, evidence
    specg lint [spec]                    schema, ids, wiring, file refs
    specg render [spec]                  draw graph.html (prints the preview line)
    specg view [spec] [--tab …]          the same payload as a terminal view
    specg verify [spec]                  run the repo tests, map JUnit onto behaviours, redraw
    specg link [spec] [--check|--apply --yes]     keep the test links honest
    specg test [spec] --only <BEH-NNN>   failing skeleton for one behaviour
    specg checks [spec]                  refactor checks
    specg plan [spec]                    plan.json: one ordered step per behaviour
    specg next [spec] [--brief]          steps whose dependencies are done
    specg brief [spec] <S-N>             one step as a subagent instruction block
    specg start|done|block [spec] <S-N>  move a step, `done` only with evidence
    specg archive [spec] --note "..."    dated copy under .specs/<cap>/history/
    specg list|history [spec]            every snapshot, oldest first
    specg show [spec] <id> [--meta]      one snapshot
    specg restore [spec] <id>            back to a snapshot (the current file is kept)
    specg diff [spec] [from] [to]        what changed between versions

`[spec]` is optional when exactly one spec lives under `.specs/`: the file is
found from the working directory, so the common case is `specg verify`.

Anything after the command is forwarded to the underlying script, flags
included (`specg verify --no-run --junit reports/junit.xml`).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import spec_archive  # noqa: E402
import spec_checks  # noqa: E402
import spec_link  # noqa: E402
import spec_lint  # noqa: E402
import spec_model  # noqa: E402
import spec_plan  # noqa: E402
import spec_render  # noqa: E402
import spec_tests  # noqa: E402
import spec_text  # noqa: E402
import spec_verify  # noqa: E402
from spec_model import SpecError, _as_list, git_state, load_spec, validate  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
TEMPLATE = SCRIPTS.parent / "templates" / "spec.spec.yaml"
COMMANDS = (
    "new", "status", "lint", "render", "view", "verify", "link", "test", "checks",
    "plan", "next", "brief", "start", "done", "block",
    "archive", "list", "history", "show", "restore", "diff",
)
SPEC_SUFFIXES = (".yaml", ".yml")


def discover() -> Path:
    root = Path.cwd()
    found: list[Path] = []
    for base in (root / ".specs",):
        if not base.is_dir():
            continue
        for pattern in ("**/spec.yaml", "**/delta-*.yaml"):
            for path in sorted(base.glob(pattern)):
                if "history" not in path.parts:
                    found.append(path)
    if len(found) == 1:
        return found[0]
    if not found:
        raise SpecError("no spec found under .specs/ — scaffold one first: specg new <capability>")
    listing = "\n".join(f"  {p.relative_to(root)}" for p in found)
    raise SpecError("several specs found; name one of them:\n" + listing)


def take_spec(rest: list[str]) -> tuple[Path, list[str]]:
    if rest and (rest[0].endswith(SPEC_SUFFIXES) or rest[0].endswith("/")):
        return Path(rest[0]).resolve(), rest[1:]
    return discover(), rest


def call(module, argv: list[str]) -> int:
    previous = sys.argv
    sys.argv = [str(SCRIPTS / (module.__name__ + ".py"))] + argv
    try:
        return int(module.main() or 0)
    finally:
        sys.argv = previous


def scaffold(rest: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="specg new", description="scaffold .specs/<capability>/spec.yaml")
    parser.add_argument("capability", help="kebab-case id, e.g. order-lifecycle")
    parser.add_argument("--title", help="human name (default: the id, capitalised)")
    parser.add_argument("--tier", default="machine", choices=["micro", "standard", "machine", "flow"],
                        help="machine/flow keep the lifecycle block; micro/standard drop it")
    parser.add_argument("--force", action="store_true", help="overwrite an existing spec")
    args = parser.parse_args(rest)

    cap = args.capability.strip()
    if not re.fullmatch(r"[a-z][a-z0-9-]*", cap):
        print(f"✗ {cap!r} is not a kebab-case capability id", file=sys.stderr)
        return 2
    target = Path.cwd() / ".specs" / cap / "spec.yaml"
    if target.exists() and not args.force:
        print(f"✗ {target.relative_to(Path.cwd())} already exists (--force overwrites)", file=sys.stderr)
        return 1
    text = TEMPLATE.read_text(encoding="utf-8")
    title = args.title or cap.replace("-", " ").capitalize()
    text = text.replace("spec: capability-id", f"spec: {cap}", 1)
    text = text.replace("title: Capability name", f"title: {json.dumps(title, ensure_ascii=False)}", 1)
    text = re.sub(r"^tier: machine$", f"tier: {args.tier}", text, count=1, flags=re.M)
    if args.tier in ("micro", "standard"):
        text = re.sub(r"\nmachine:\n(?:[ -].*\n|\n)*?(?=behaviours:)", "\n", text)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    rel = target.relative_to(Path.cwd())
    print(f"✓ {rel}  (tier {args.tier})")
    print("  replace every value: behaviours, scenarios, refs, repo.commands.test")
    print(f"  next:  specg lint {rel}   ·   specg render {rel}")
    return 0


def status(rest: list[str]) -> int:
    spec_path, rest = take_spec(rest)
    if rest:
        print(f"✗ status takes no extra arguments: {rest}", file=sys.stderr)
        return 2
    spec = load_spec(spec_path)
    report = validate(spec.data, spec.root)
    git = git_state(spec.path, spec.root)
    data = spec.data
    behaviours = [b for b in _as_list(data.get("behaviours")) if isinstance(b, dict) and b.get("id")]
    buckets = {}
    for beh in behaviours:
        buckets[beh.get("status") or "draft"] = buckets.get(beh.get("status") or "draft", 0) + 1

    print(f"{data.get('spec')}  v{data.get('version')}  [{data.get('status')}]  {data.get('title') or ''}")
    state = "tracked" if git.get("tracked") else ("ignored" if git.get("ignored") else "untracked")
    print(f"  spec      {spec.path}  ({state}{'' if git.get('repo') else ', not a git repo'})")
    print(f"  lint      {'PASS' if report.ok else 'FAIL'}  {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    for error in report.errors[:5]:
        print(f"            ✗ {error['message']}")
    if behaviours:
        print("  behaviours " + " · ".join(f"{count} {name}" for name, count in sorted(buckets.items())))
    else:
        steps = [s for s in _as_list(data.get("steps")) if isinstance(s, dict)]
        done = sum(1 for s in steps if s.get("status") == "done")
        print(f"  steps     {done}/{len(steps)} done")

    plan = spec_plan.load_plan(spec.path)
    if plan.get("steps"):
        done = sum(1 for s in plan["steps"] if s.get("status") == "done")
        ready = [s["id"] for s in spec_plan.runnable(plan)]
        print(f"  plan      {done}/{len(plan['steps'])} done"
              + (f" · runnable {', '.join(ready)}" if ready else " · nothing runnable"))

    results_path = spec.path.parent / "results.json"
    if results_path.is_file():
        try:
            results = json.loads(results_path.read_text(encoding="utf-8"))
            table = results.get("behaviours") or {}
            passing = sum(1 for row in table.values() if row.get("status") == "pass")
            failing = sum(1 for row in table.values() if row.get("status") == "fail")
            missing = sum(1 for row in table.values() if row.get("status") == "missing")
            print(f"  evidence  {results.get('generated') or '?'}  {passing} pass · {failing} fail · {missing} missing")
        except (OSError, json.JSONDecodeError):
            print("  evidence  results.json is unreadable")
    else:
        print("  evidence  none — run: specg verify")

    rows = spec_archive.snapshots(spec.path)
    if rows:
        last = rows[-1][1]
        note = f" · {last['note']}" if last.get("note") else ""
        print(f"  history   {len(rows)} snapshot(s), last {rows[-1][0].name}{note}")
    else:
        print("  history   none — run: specg archive --note '...'")
    return 0 if report.ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="specg",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("rest", nargs=argparse.REMAINDER, help="spec path (optional) and flags")
    args = parser.parse_args()
    rest = list(args.rest)

    try:
        if args.command == "new":
            return scaffold(rest)
        if args.command == "status":
            return status(rest)
        if args.command in ("archive", "list", "history", "show", "restore", "diff"):
            spec_path, rest = take_spec(rest)
            return call(spec_archive, [(args.command if args.command != "history" else "list"), str(spec_path)] + rest)
        if args.command in ("plan", "next", "brief", "start", "done", "block"):
            spec_path, rest = take_spec(rest)
            return call(spec_plan, [args.command, str(spec_path)] + rest)

        spec_path, rest = take_spec(rest)
        if args.command == "lint":
            return call(spec_lint, [str(spec_path)] + rest)
        if args.command == "render":
            lint_rc = call(spec_lint, [str(spec_path)] + [f for f in rest if f == "--no-refs"])
            rc = call(spec_render, [str(spec_path)] + rest)
            if lint_rc:
                print("! lint is red: the graph was written with the banner and is not evidence", file=sys.stderr)
            out = spec_path.parent / "graph.html"
            print(f"::preview{{file=\"{out}\"}}")
            return rc or lint_rc
        if args.command == "view":
            return call(spec_text, [str(spec_path)] + rest)
        if args.command == "verify":
            argv = [str(spec_path)] + rest
            if "--render" not in rest and "--no-render" not in rest:
                argv.append("--render")
            return call(spec_verify, argv)
        if args.command == "link":
            return call(spec_link, [str(spec_path)] + rest)
        if args.command == "checks":
            return call(spec_checks, [str(spec_path)] + rest)
        if args.command == "test":
            return call(spec_tests, [str(spec_path)] + rest)
    except SpecError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2

    return 2


if __name__ == "__main__":
    sys.exit(main())
