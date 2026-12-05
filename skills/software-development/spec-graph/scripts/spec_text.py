#!/usr/bin/env python3
"""Print a spec as a terminal view — the same payload `graph.html` draws.

Usage:
    python spec_text.py .specs/order-lifecycle/spec.yaml
    python spec_text.py spec.yaml --tab trace --width 76 --color always
    python spec_text.py spec.yaml --results results.json

This is a projection of `build_payload()`, never a second reading of the YAML:
buckets, counts and ref statuses come from the same fields the HTML paints, so
the two surfaces cannot disagree. `graph.html` is still the review surface — a
machine is approved by looking at the graph, and this view cannot be clicked,
diffed by eye or shown in the chat frame.

Exit codes: 0 view printed and lint clean, 1 lint has errors (banner at the top),
2 the spec does not load.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spec_model import SpecError, build_payload, load_spec, validate  # noqa: E402

#: Worst first, matching the order the HTML groups the behaviour cards in.
ORDER = ("fail", "divergent", "missing", "proposed", "draft", "unverified", "implemented")
LABEL = {
    "fail": "failing",
    "divergent": "divergent",
    "missing": "untested",
    "proposed": "proposed",
    "draft": "draft",
    "unverified": "implemented",   # teal: claimed, no run behind it
    "implemented": "implemented",
}
MARK = {
    "fail": "✗",
    "divergent": "✗",
    "missing": "○",
    "proposed": "◇",
    "draft": "·",
    "unverified": "◐",
    "implemented": "●",
    "none": "·",
}
ANSI = {
    "fail": "31",
    "divergent": "31",
    "missing": "33",
    "proposed": "35",
    "draft": "90",
    "unverified": "36",
    "implemented": "32",
    "none": "90",
}
STEP_ANSI = {"done": "32", "doing": "34", "todo": "90", "blocked": "31", "fail": "31"}
STEP_MARK = {"done": "●", "doing": "◐", "todo": "○", "blocked": "✗", "fail": "✗"}


def rule(width: int, char: str = "─") -> str:
    return char * width


def wrap(text: str, width: int, indent: int = 0) -> list[str]:
    """Greedy wrap that keeps every word; `indent` is included in the budget."""
    words = str(text or "").split()
    if not words:
        return []
    pad = " " * indent
    lines, current = [], ""
    for word in words:
        if current and len(current) + len(word) + 1 > max(8, width - indent):
            lines.append(pad + current)
            current = word
        else:
            current = f"{current} {word}".strip()
    lines.append(pad + current)
    return lines


def clip(text: str, width: int) -> str:
    text = " ".join(str(text or "").split())
    if width < 4 or len(text) <= width:
        return text
    return text[: width - 1].rstrip() + "…"


class View:
    def __init__(self, payload: dict, width: int, colour: bool):
        self.p = payload
        self.w = max(50, min(width, 110))
        self.colour = colour

    # -- paint ---------------------------------------------------------------
    def paint(self, text: str, bucket: str = "", bold: bool = False) -> str:
        if not self.colour:
            return text
        codes = [ANSI.get(bucket, "")]
        if bold:
            codes.append("1")
        codes = [c for c in codes if c]
        return f"\x1b[{';'.join(codes)}m{text}\x1b[0m" if codes else text

    def paint_step(self, text: str, status: str) -> str:
        if not self.colour:
            return text
        code = STEP_ANSI.get(status, "90")
        return f"\x1b[{code}m{text}\x1b[0m"

    def mark(self, bucket: str) -> str:
        return MARK.get(bucket, "·")

    # -- header --------------------------------------------------------------
    def header(self) -> list[str]:
        p, out = self.p, []
        report = p.get("report") or {}
        errors = len(report.get("errors") or [])
        warnings = len(report.get("warnings") or [])
        kind = p.get("kind") or "behaviour"
        out.append(self.paint(clip(p.get("title") or p.get("spec") or "spec", self.w), bold=True))
        out.append(
            f"{p.get('spec')} · v{p.get('version')} · {p.get('status')} · {p.get('tier') or kind}"
            f"   lint: {errors} error(s), {warnings} warning(s)"
        )
        if errors:
            out.append(self.paint("! lint is red — this is a view of an invalid spec, not evidence", "fail", True))
        for error in (report.get("errors") or [])[:5]:
            out.extend(wrap("✗ " + str(error.get("message") or ""), self.w, 2))
        counts = p.get("counts") or {}
        buckets = counts.get("buckets") or {}
        if buckets:
            chips = []
            for name in ORDER:
                if buckets.get(name):
                    chips.append(self.paint(f"{self.mark(name)} {buckets[name]} {LABEL[name]}", name))
            out.append("   ".join(chips))
        run = p.get("generated")
        out.append("run: " + (str(run) if run else self.paint("none — every claim is unverified", "draft")))
        out.append(rule(self.w))
        return out

    # -- graph ---------------------------------------------------------------
    def graph(self) -> list[str]:
        p = self.p
        if p.get("kind") == "refactor":
            return self.steps(head="PLAN GRAPH")
        if p.get("flow"):
            return self.flow()
        if not p.get("machine"):
            return [f"no machine or flow in this spec — try --tab behaviours"]
        m = p["machine"]
        by_id = {b["id"]: b for b in p.get("behaviours") or []}
        counts = p.get("counts") or {}
        out = [
            f"GRAPH  {len(m.get('states') or [])} states · {len(m.get('transitions') or [])} transitions"
            f" · {counts.get('uncoveredTransitions') or 0} with no behaviour",
            "",
        ]
        label_w = max(20, min(44, self.w - 26))
        for state in m.get("states") or []:
            initial = "▶" if state["id"] == m.get("initial") else "○"
            out.append(f"  {initial} {self.paint(state['id'], bold=True)}  {clip(state.get('name') or '', self.w - 12)}")
            outgoing = [t for t in m.get("transitions") or [] if state["id"] in (t.get("from") or [])]
            for tr in outgoing:
                attached = [by_id[b] for b in tr.get("behaviours") or [] if b in by_id]
                worst = worst_bucket([b.get("bucket") or "" for b in attached])
                label = f"{tr.get('event')} ─▶ {tr.get('to')}"
                ids = " ".join(tr.get("behaviours") or []) or self.paint("no behaviour", "draft")
                out.append(
                    "  │ "
                    + self.paint(f"{MARK.get(worst, '·')} {clip(label, label_w).ljust(label_w)}", worst)
                    + f"  {ids}"
                )
                if tr.get("guard"):
                    out.append(self.paint("  │     guard: " + clip(tr["guard"], self.w - 15), "draft"))
            out.append("  │")
        if out[-1].strip() == "│":
            out[-1] = "  ·"
        return out

    def flow(self) -> list[str]:
        p = self.p
        steps = p["flow"].get("steps") or []
        by_id = {b["id"]: b for b in p.get("behaviours") or []}
        out = [f"FLOW  {len(steps)} steps", ""]
        for step in steps:
            attached = [by_id[b] for b in step.get("behaviours") or [] if b in by_id]
            worst = worst_bucket([b.get("bucket") or "" for b in attached])
            ids = " ".join(step.get("behaviours") or [])
            out.append(f"  {self.paint(MARK.get(worst, '·'), worst)} {self.paint(step['id'], bold=True)}  {clip(step.get('name') or '', self.w - 16)}")
            if step.get("next"):
                out.append(self.paint(f"      → {' '.join(step['next'])}", "draft") + (f"   {ids}" if ids else ""))
            elif ids:
                out.append(f"      end   {ids}")
        return out

    # -- behaviours ----------------------------------------------------------
    def behaviours(self) -> list[str]:
        p = self.p
        behs = sorted(p.get("behaviours") or [], key=lambda b: ORDER.index(b.get("bucket") or "draft"))
        transitions = {t["id"]: t for t in (p.get("machine") or {}).get("transitions") or []}
        steps = {s["id"]: s for s in (p.get("flow") or {}).get("steps") or []}
        out = [f"BEHAVIOURS  {len(behs)}", ""]
        for beh in behs:
            bucket = beh.get("bucket") or "draft"
            head = f"  {self.mark(bucket)} {beh['id']}  {clip(beh.get('title') or '', self.w - 10)}"
            out.append(self.paint(head, bucket, bold=True))
            for line in wrap(beh.get("rule") or "", self.w, 6):
                out.append(line)
            meta = [f"{len(beh.get('scenarios') or [])} scenario(s)", f"{len(beh.get('tests') or [])} test(s)"]
            if beh.get("result"):
                meta.append(f"run {beh['result']}")
            dead = [r for r in beh.get("refs") or [] if r.get("ok") is False]
            if dead:
                meta.append(self.paint(f"{len(dead)} dead ref(s)", "fail"))
            if beh.get("transition"):
                anchor = beh["transition"]
                event = (transitions.get(anchor) or steps.get(anchor) or {}).get("event") \
                    or (transitions.get(anchor) or steps.get(anchor) or {}).get("name")
                meta.append(f"on {anchor}" + (f" {event}" if event else ""))
            out.append("      " + self.paint(" · ".join(meta), "draft"))
            out.append("")
        extra = p.get("conventions") or []
        notes = p.get("context") or []
        if extra or notes:
            out.append(f"INVARIANTS & CONTEXT  {len(extra) + len(notes)}")
            out.append("")
            for item in extra:
                out.extend(wrap(f"  {item['id']}  {item.get('rule') or ''}", self.w, 0))
            for item in notes:
                out.extend(wrap(f"  {item['id']}  {item.get('note') or ''}", self.w, 0))
        return out

    # -- scenarios -----------------------------------------------------------
    def scenarios(self) -> list[str]:
        p = self.p
        behs = p.get("behaviours") or []
        total = sum(len(b.get("scenarios") or []) for b in behs)
        out = [f"SCENARIOS  {total}", ""]
        for beh in behs:
            bucket = beh.get("bucket") or "draft"
            out.append(self.paint(f"  {self.mark(bucket)} {beh['id']}  {clip(beh.get('title') or '', self.w - 10)}", bucket, bold=True))
            for sc in beh.get("scenarios") or []:
                out.append(f"      {sc.get('id') or '-'}")
                for key, values in (("given", sc.get("given") or []), ("when", [sc.get("when")]), ("then", sc.get("then") or [])):
                    for i, value in enumerate(v for v in values if v):
                        label = f"{key:<6}" if i == 0 else " " * 6
                        head = f"      {label} "
                        body = wrap(str(value), self.w - len(head), 0)
                        if body:
                            out.append(head + body[0])
                            out.extend(" " * len(head) + line for line in body[1:])
            out.append("")
        return out

    # -- trace ---------------------------------------------------------------
    def trace(self) -> list[str]:
        p = self.p
        behs = sorted(p.get("behaviours") or [], key=lambda b: ORDER.index(b.get("bucket") or "draft"))
        with_tests = sum(1 for b in behs if b.get("tests"))
        out = [f"TRACE  {len(behs)} behaviours · {with_tests} with tests · {len(behs) - with_tests} without", ""]
        for beh in behs:
            bucket = beh.get("bucket") or "draft"
            tests = beh.get("tests") or []
            label = f"  {self.mark(bucket)} {beh['id']}  {len(tests)} test(s)"
            if beh.get("result"):
                label += f" · {beh['result']}"
            out.append(self.paint(label, bucket, bold=True))
            for test in tests:
                out.append(f"      → {clip(test, self.w - 8)}")
            for ref in beh.get("refs") or []:
                arrow = "✗" if ref.get("ok") is False else "←"
                symbol = f"  {clip(ref.get('symbol') or '', 28)}" if ref.get("symbol") else ""
                line = f"      {arrow} {clip(ref.get('path') or '?', self.w - 34)}{symbol}"
                out.append(self.paint(line, "fail") if ref.get("ok") is False else line)
            out.append("")
        return out

    # -- plan / checks -------------------------------------------------------
    def plan(self) -> list[str]:
        p = self.p
        if p.get("kind") == "refactor":
            return self.steps(head="PLAN") + self.checks()
        plan = p.get("plan")
        if not plan:
            return ["no plan.json next to this spec — run: specg plan"]
        out = [f"STEPS  {len(plan.get('steps') or [])}"]
        if str(plan.get("version")) != str(p.get("version")):
            out.append(self.paint(f"! stale: plan v{plan.get('version')} ≠ spec v{p.get('version')} — run: specg plan", "fail"))
        out.append("")
        for step in plan.get("steps") or []:
            status = step.get("status") or "todo"
            out.append("  " + self.paint_step(f"{STEP_MARK.get(status, '○')} {step['id']}", status)
                       + f"  {clip(step.get('title') or '', self.w - 14)}  "
                       + self.paint_step(status, status))
            after = " ".join(step.get("depends_on") or [])
            bits = [f"after {after}"] if after else []
            if step.get("behaviour"):
                bits.append(f"closes {step['behaviour']}")
            if bits:
                out.append(self.paint("      " + " · ".join(bits), "draft"))
            if step.get("orphan"):
                out.append(self.paint("      ! orphan: its behaviour left the spec", "fail"))
            if step.get("note"):
                out.extend(wrap(step["note"], self.w, 6))
        return out

    def steps(self, head: str = "STEPS") -> list[str]:
        p = self.p
        steps = p.get("steps") or []
        done = sum(1 for s in steps if s.get("status") == "done")
        red = [s for s in steps if s.get("bucket") == "fail"]
        line = f"{head}  {len(steps)} steps · {done} done"
        if red:
            line += " · " + self.paint(f"{len(red)} red check(s)", "fail")
        out = [line, ""]
        for step in steps:
            status = step.get("status") or "todo"
            bucket = step.get("bucket") or status
            out.append("  " + self.paint_step(f"{STEP_MARK.get(bucket, '○')} {step['id']}", bucket)
                       + f"  {clip(step.get('title') or '', self.w - 14)}  " + self.paint_step(status, bucket))
            bits = []
            if step.get("depends_on"):
                bits.append("after " + " ".join(step["depends_on"]))
            if step.get("check"):
                bits.append(step["check"])
            if bits:
                out.append(self.paint("      " + " · ".join(bits), "draft"))
            dead = [t for t in step.get("touches") or [] if t.get("ok") is False]
            if dead:
                out.append(self.paint(f"      ! {len(dead)} dead path(s): {dead[0].get('path')}", "fail"))
            if step.get("note"):
                out.extend(wrap(step["note"], self.w, 6))
        return out

    def checks(self) -> list[str]:
        p = self.p
        checks = p.get("checks") or []
        if not checks:
            return []
        out = ["", f"CHECKS  {len(checks)}", ""]
        for check in checks:
            result = check.get("result") or None
            if result is None:
                status = "todo"
                tail = "not run"
            else:
                status = "done" if result.get("ok") else "fail"
                expect = check.get("expect_exit", 0)
                tail = f"exit {result.get('exit')}"
                if expect != 0:
                    tail += f" (expected {expect})"
                if result.get("duration") is not None:
                    tail += f" · {result.get('duration')}s"
            out.append("  " + self.paint_step(f"{STEP_MARK.get(status, '○')} {check['id']}", status)
                       + f"  {clip(check.get('title') or '', self.w - 20)}  "
                       + self.paint_step(tail, status))
            if check.get("run"):
                out.append(self.paint("      $ " + clip(check["run"], self.w - 10), "draft"))
        return out

    def render(self, tab: str) -> list[str]:
        p = self.p
        refactor = p.get("kind") == "refactor"
        if tab == "checks" and not refactor:
            return [f"checks belong to a refactor plan; this spec is kind: {p.get('kind') or 'behaviour'}"]
        if tab == "graph":
            body = self.graph()
        elif tab == "behaviours":
            # the HTML puts the step cards in this tab for a refactor plan
            body = self.steps(head="STEPS") if refactor else self.behaviours()
        elif tab == "scenarios":
            body = ["a refactor plan has no scenarios — try --tab plan or --tab checks"] if refactor else self.scenarios()
        elif tab == "trace":
            body = (self.checks() or ["no checks in this plan"]) if refactor else self.trace()
        elif tab == "plan":
            body = self.plan()
        else:
            body = self.checks() or ["no checks in this plan"]
        diff = p.get("diff") or {}
        if any(diff.get(name) for name in ("added", "changed", "removed")):
            body = body + ["", f"diff: +{len(diff.get('added') or [])} ~{len(diff.get('changed') or [])} -{len(diff.get('removed') or [])}"]
        return self.header() + body


def worst_bucket(buckets: list[str]) -> str:
    """The worst painted bucket wins: `fail` > `missing` > ... > `implemented`."""
    rank = {"fail": 9, "divergent": 9, "missing": 8, "proposed": 7, "draft": 6, "unverified": 4, "implemented": 3}
    known = [b for b in buckets if b in rank]
    return max(known, key=lambda b: rank[b]) if known else "none"


def choose_colour(mode: str) -> bool:
    if mode == "always":
        return True
    if mode == "never":
        return False
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return False
    return bool(getattr(sys.stdout, "isatty", lambda: False)())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("spec", help="path to spec.yaml")
    parser.add_argument("--repo", help="repository root (default: discovered from the spec path)")
    parser.add_argument("--tab", default="graph", choices=["graph", "behaviours", "scenarios", "trace", "plan", "checks"])
    parser.add_argument("--results", help="results.json (default: next to the spec, if present)")
    parser.add_argument("--width", type=int, default=0, help="columns (default: the terminal's width)")
    parser.add_argument("--color", default="auto", choices=["auto", "always", "never"])
    parser.add_argument("--no-refs", action="store_true", help="skip file/symbol existence checks")
    args = parser.parse_args()

    try:
        spec = load_spec(args.spec, args.repo)
    except SpecError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2

    results = None
    results_path = Path(args.results) if args.results else spec.path.parent / "results.json"
    if results_path and results_path.is_file():
        try:
            results = json.loads(results_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"! ignoring unreadable {results_path.name}: {exc}", file=sys.stderr)

    report = validate(spec.data, spec.root, check_refs=not args.no_refs)
    payload = build_payload(spec, report, results=results, check_refs=not args.no_refs)
    width = args.width or shutil.get_terminal_size((100, 24)).columns
    view = View(payload, width, choose_colour(args.color))
    print("\n".join(view.render(args.tab)))
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
