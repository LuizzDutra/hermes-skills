#!/usr/bin/env python3
"""Bridge OpenSpec <-> spec-graph (stdlib only).

`openspec show <change> --json` yields structured requirement deltas; this
script turns them into a spec-graph delta spec YAML (import) and turns a
spec-graph behaviour spec back into an OpenSpec delta spec.md (export).

    import: openspec_bridge.py import --json-file change.json \
                --map .specs/<capability>/openspec-map.json \
                -o .specs/<capability>/delta-<change>.yaml
    export: openspec_bridge.py export .specs/<capability>/delta-<change>.yaml \
                -o openspec/changes/<change>/specs/<capability>/spec.md

Ids are minted once and kept in --map, so re-importing a rewritten change keeps
BEH/SC ids stable and `tests:` links survive an edit to the OpenSpec markdown.
The import refuses to write (exit 1) when a requirement cannot be translated:
no SHALL, more or less than one WHEN, unparsed scenario bullets, a non-ADDED
operation, or MUST without --allow-must.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spec_model  # noqa: E402

BULLET = re.compile(r"^-\s+\*\*(GIVEN|WHEN|THEN|AND)\*\*\s*(.+)$", re.IGNORECASE)
KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MUST = re.compile(r"\bMUST\b")


def q(text):
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def split_scenario(raw):
    """Parse a rawText block of `- **WHEN** ...` bullets into given/when/then."""
    given, when, then, unknown = [], [], [], []
    for line in (raw or "").splitlines():
        line = line.strip()
        if not line:
            continue
        m = BULLET.match(line)
        if not m:
            unknown.append(line)
            continue
        key, text = m.group(1).upper(), m.group(2).strip()
        if key == "GIVEN":
            given.append(text)
        elif key == "WHEN":
            when.append(text)
        elif key == "THEN":
            then.append(text)
        else:  # AND continues the clause before it
            (then if then else given).append(text)
    return given, when, then, unknown


def load_map(path):
    if path is None:
        return {"next": {"beh": 1, "sc": 1}, "requirements": {}}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    data.setdefault("next", {"beh": 1, "sc": 1})
    data.setdefault("requirements", {})
    return data


def cmd_import(args):
    raw = Path(args.json_file).read_text(encoding="utf-8") if args.json_file else sys.stdin.read()
    data = json.loads(raw)
    if not data.get("deltas"):
        print("no deltas in the change JSON", file=sys.stderr)
        return 1
    cap = data["deltas"][0].get("spec", "")
    if not KEBAB.match(cap):
        print("capability id %r is not kebab-case" % cap, file=sys.stderr)
        return 1
    mapping = load_map(args.map)
    problems, out = [], []
    out += [
        "spec: " + cap,
        "delta_of: " + cap,
        "title: " + q(data.get("title") or cap),
        "version: 1",
        "status: proposed",
        "tier: standard",
        "current: " + q("(fill from the change proposal: what happens today)"),
        "new: " + q("(fill from the change proposal: what must happen after)"),
        "objective: " + q("(fill: who benefits, what changes, what must stay true)"),
        "repo:",
        "  commands:",
        '    test: "pytest -q --junitxml=reports/junit.xml"',
        "behaviours:",
    ]
    for delta in data["deltas"]:
        req = delta.get("requirement", {})
        if delta.get("operation") != "ADDED":
            problems.append(
                "%s '%s': an operation is not a behaviour; MODIFIED/REMOVED are edits "
                "to the shipped spec, matched by name in the main spec.yaml"
                % (delta.get("operation"), req.get("name"))
            )
        reqs = delta.get("requirements") or ([req] if req else [])
        for item in reqs:
            name = item["name"].strip()
            entry = mapping["requirements"].setdefault(name, {"scenarios": {}})
            if "behaviour" not in entry:
                entry["behaviour"] = "BEH-%03d" % mapping["next"]["beh"]
                mapping["next"]["beh"] += 1
            beh_id = entry["behaviour"]
            if MUST.search(item["text"]):
                if args.allow_must:
                    rule = MUST.sub("SHALL", item["text"].strip())
                    print("%s: MUST rewritten to SHALL in %s" % (beh_id, name), file=sys.stderr)
                else:
                    rule = item["text"].strip()
                    problems.append(
                        "%s %s: the contract says MUST; edit the markdown to SHALL "
                        "or pass --allow-must" % (beh_id, name)
                    )
            else:
                rule = item["text"].strip()
            if "SHALL" not in rule:
                problems.append("%s %s: rule has no SHALL" % (beh_id, name))
            out += [
                "  - id: " + beh_id,
                "    title: " + q(name),
                "    rule: " + q(rule),
                "    status: proposed",
                "    scenarios:",
            ]
            for sc in item.get("scenarios", []):
                given, when, then, unknown = split_scenario(sc.get("rawText"))
                if unknown:
                    problems.append(
                        "%s %s: unparsed scenario lines %r" % (beh_id, sc["name"], unknown)
                    )
                if len(when) != 1:
                    problems.append(
                        "%s %s / %s: %d WHEN clauses (spec-graph needs exactly one)"
                        % (beh_id, name, sc["name"], len(when))
                    )
                sentry = entry["scenarios"].setdefault(sc["name"], {})
                if "id" not in sentry:
                    sentry["id"] = "SC-%03d" % mapping["next"]["sc"]
                    mapping["next"]["sc"] += 1
                out.append("      - id: " + sentry["id"])
                out.append("        given:")
                for g in given or ["(none stated)"]:
                    out.append("          - " + q(g))
                out.append("        when: " + q(when[0] if when else "(fill)"))
                out.append("        then:")
                for t in then or ["(none stated)"]:
                    out.append("          - " + q(t))
            out.append("    tests: []")
    if problems:
        for p in problems:
            print("PROBLEM: " + p, file=sys.stderr)
        print(
            "import refused: %d problem(s); fix the OpenSpec markdown or match "
            "the shipped ids" % len(problems),
            file=sys.stderr,
        )
        return 1
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    if args.map:
        map_path = Path(args.map)
        map_path.parent.mkdir(parents=True, exist_ok=True)
        map_path.write_text(
            json.dumps(mapping, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    print("wrote %s" % out_path)
    return 0


def cmd_export(args):
    spec = spec_model.load_spec(args.spec).data
    cap = spec["spec"]
    lines = ["# Spec Delta", ""]
    if not spec.get("delta_of"):
        lines += ["## Purpose", "", str(spec.get("objective", "")).strip(), ""]
    lines += ["## ADDED Requirements", ""]
    for beh in spec.get("behaviours", []):
        lines += ["### Requirement: %s" % beh["title"], "", beh["rule"].strip(), ""]
        for sc in beh.get("scenarios", []):
            lines.append("#### Scenario: %s" % sc.get("id", "scenario"))
            for g in spec_model._as_list(sc.get("given")):
                lines.append("- **GIVEN** %s" % g)
            lines.append("- **WHEN** %s" % sc["when"])
            for t in spec_model._as_list(sc["then"]):
                lines.append("- **THEN** %s" % t)
            lines.append("")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print("wrote %s — run `openspec validate <change>` before archiving" % out)
    return 0


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_imp = sub.add_parser("import", help="OpenSpec change JSON -> spec-graph delta YAML")
    p_imp.add_argument("--json-file", help="`openspec show <change> --json` output (default stdin)")
    p_imp.add_argument("--map", help="JSON file holding the BEH/SC id mapping, kept across imports")
    p_imp.add_argument("-o", "--out", required=True, help="delta spec YAML to write")
    p_imp.add_argument(
        "--allow-must", action="store_true", help="rewrite MUST to SHALL (changes the contract text)"
    )
    p_imp.set_defaults(func=cmd_import)

    p_exp = sub.add_parser("export", help="spec-graph behaviour spec -> OpenSpec delta spec.md")
    p_exp.add_argument("spec", help="spec-graph spec.yaml or delta-*.yaml")
    p_exp.add_argument(
        "-o", "--out", required=True, help="openspec/changes/<change>/specs/<capability>/spec.md"
    )
    p_exp.set_defaults(func=cmd_export)

    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
