#!/usr/bin/env python3
"""Dated copies of a spec version under .specs/<capability>/history/.

A snapshot is `spec.yaml` byte for byte plus `meta.json` (version, status,
counts, note, sha256). The directory name is the date and the version, so the
history reads chronologically and a restore is a copy back:

    archive <spec> --note "as built"    snapshot the current file
    list <spec>                         every snapshot, oldest first
    show <spec> <id>                    one snapshot as YAML (--meta for meta.json)
    restore <spec> <id>                 snapshot the current file, then write this one back
    diff <spec> [<from>] [<to>]         change between two versions (default: last snapshot → current)

`history/` is committed: it is the record of what was agreed and what shipped,
unlike `graph.html`, `results.json` and `plan.json`, which the scripts rebuild.
An invalid spec is refused without `--force` — a version worth keeping is a
version that lints.

Exit codes: 0 ok, 1 refused (lint, unknown id, differing snapshot in `diff`),
2 usage or a missing spec.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spec_model import SpecError, _as_list, load_spec, parse_yaml, validate  # noqa: E402

HISTORY = "history"


def history_dir(spec_path: Path) -> Path:
    return spec_path.parent / HISTORY


def snapshots(spec_path: Path) -> list[tuple[Path, dict]]:
    root = history_dir(spec_path)
    if not root.is_dir():
        return []
    out = []
    for entry in sorted(root.iterdir()):
        meta = entry / "meta.json"
        if entry.is_dir() and meta.is_file():
            try:
                out.append((entry, json.loads(meta.read_text(encoding="utf-8"))))
            except (OSError, json.JSONDecodeError):
                continue
    return out


def find_snapshot(spec_path: Path, ident: str) -> Path:
    for entry, _ in snapshots(spec_path):
        if entry.name == ident or entry.name.endswith("-" + ident):
            return entry
    raise SpecError(f"no snapshot {ident!r} in {history_dir(spec_path)}")


def take_snapshot(spec_path: Path, note: str, force: bool = False) -> tuple[Path | None, str]:
    spec = load_spec(spec_path)
    report = validate(spec.data, spec.root, check_refs=False)
    if report.errors and not force:
        detail = "\n".join(f"  ✗ {e['message']}" for e in report.errors)
        return None, "lint failed, snapshot refused (--force keeps it anyway):\n" + detail

    data = spec.data
    version = data.get("version")
    behaviours = [b for b in _as_list(data.get("behaviours")) if isinstance(b, dict) and b.get("id")]
    base = f"{datetime.now().strftime('%Y-%m-%d')}-v{version}"
    target = history_dir(spec_path) / base
    suffix = 2
    while target.exists():
        target = history_dir(spec_path) / f"{base}-{suffix}"
        suffix += 1
    target.mkdir(parents=True)
    shutil.copyfile(spec_path, target / "spec.yaml")
    meta = {
        "id": target.name,
        "taken": datetime.now().astimezone().isoformat(timespec="seconds"),
        "version": version,
        "status": data.get("status"),
        "behaviours": len(behaviours),
        "implemented": sum(1 for b in behaviours if b.get("status") == "implemented"),
        "scenarios": sum(len(_as_list(b.get("scenarios"))) for b in behaviours),
        "note": note,
        "sha256": hashlib.sha256((target / "spec.yaml").read_bytes()).hexdigest(),
        "source": str(spec_path),
    }
    (target / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target, ""


def _behaviours(data: dict) -> dict[str, dict]:
    out = {}
    for beh in _as_list(data.get("behaviours")):
        if isinstance(beh, dict) and beh.get("id"):
            out[str(beh["id"])] = beh
    return out


def semantic_diff(old: dict, new: dict) -> tuple[list[str], int]:
    """Lines describing what changed between two spec versions, and a count."""
    a, b = _behaviours(old), _behaviours(new)
    lines, changed = [], 0
    if old.get("version") != new.get("version"):
        lines.append(f"  version     {old.get('version')} → {new.get('version')}")
        changed += 1
    if old.get("status") != new.get("status"):
        lines.append(f"  status      {old.get('status')} → {new.get('status')}")
        changed += 1
    for bid in sorted(set(a) | set(b)):
        if bid not in a:
            lines.append(f"  + {bid}  {b[bid].get('title') or ''}")
            changed += 1
            continue
        if bid not in b:
            lines.append(f"  - {bid}  {a[bid].get('title') or ''}")
            changed += 1
            continue
        notes = []
        if a[bid].get("status") != b[bid].get("status"):
            notes.append(f"status {a[bid].get('status')} → {b[bid].get('status')}")
        if a[bid].get("rule") != b[bid].get("rule"):
            notes.append("rule rewritten")
        if a[bid].get("title") != b[bid].get("title"):
            notes.append("title")
        sc_a = [str(s.get("id")) for s in _as_list(a[bid].get("scenarios")) if isinstance(s, dict)]
        sc_b = [str(s.get("id")) for s in _as_list(b[bid].get("scenarios")) if isinstance(s, dict)]
        if sc_a != sc_b:
            added = [s for s in sc_b if s not in sc_a]
            gone = [s for s in sc_a if s not in sc_b]
            detail = ", ".join(filter(None, [
                f"+{', '.join(added)}" if added else "",
                f"-{', '.join(gone)}" if gone else "",
                f"{len(sc_a)} → {len(sc_b)}" if not (added or gone) else "",
            ]))
            notes.append(f"scenarios {detail}")
        tests_a, tests_b = _as_list(a[bid].get("tests")), _as_list(b[bid].get("tests"))
        if tests_a != tests_b:
            notes.append(f"tests {len(tests_a)} → {len(tests_b)}")
        if notes:
            lines.append(f"  ~ {bid}  {b[bid].get('title') or ''}: {', '.join(notes)}")
            changed += 1
    return lines, changed


def _read(entry: Path | None, spec_path: Path) -> tuple[str, dict]:
    path = (entry / "spec.yaml") if entry else spec_path
    text = path.read_text(encoding="utf-8")
    return text, parse_yaml(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_arc = sub.add_parser("archive", help="snapshot the current spec")
    p_arc.add_argument("spec")
    p_arc.add_argument("--note", default="", help="why this version is worth keeping")
    p_arc.add_argument("--force", action="store_true", help="snapshot even when lint fails")

    p_list = sub.add_parser("list", help="every snapshot, oldest first")
    p_list.add_argument("spec")
    p_list.add_argument("--json", action="store_true")

    p_show = sub.add_parser("show", help="one snapshot")
    p_show.add_argument("spec")
    p_show.add_argument("id")
    p_show.add_argument("--meta", action="store_true")

    p_res = sub.add_parser("restore", help="write a snapshot back over the spec")
    p_res.add_argument("spec")
    p_res.add_argument("id")

    p_diff = sub.add_parser("diff", help="semantic change between two versions")
    p_diff.add_argument("spec")
    p_diff.add_argument("from_id", nargs="?", help="snapshot id (default: the latest)")
    p_diff.add_argument("to_id", nargs="?", help="snapshot id (default: the current file)")
    p_diff.add_argument("--text", action="store_true", help="raw unified diff instead of the summary")
    p_diff.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    spec_path = Path(args.spec).resolve()

    try:
        if args.command == "archive":
            entry, problem = take_snapshot(spec_path, args.note, args.force)
            if entry is None:
                print(problem, file=sys.stderr)
                return 1
            meta = json.loads((entry / "meta.json").read_text(encoding="utf-8"))
            try:
                label = entry.relative_to(Path.cwd())
            except ValueError:
                label = entry
            print(f"✓ {label}  v{meta['version']}  [{meta['status']}]  "
                  f"{meta['behaviours']} behaviours, {meta['implemented']} implemented")
            if args.note:
                print(f"  note: {args.note}")
            return 0

        if args.command == "list":
            rows = snapshots(spec_path)
            if args.json:
                print(json.dumps([meta for _, meta in rows], indent=2, ensure_ascii=False))
                return 0
            if not rows:
                print(f"no snapshots in {history_dir(spec_path)} — run: specg archive {args.spec} --note '...'")
                return 0
            for entry, meta in rows:
                print(f"{entry.name:22} v{str(meta.get('version')):<3} [{meta.get('status')}]  "
                      f"{meta.get('behaviours')} behaviours, {meta.get('implemented')} implemented"
                      + (f"  · {meta['note']}" if meta.get("note") else ""))
            return 0

        if args.command == "show":
            entry = find_snapshot(spec_path, args.id)
            print((entry / ("meta.json" if args.meta else "spec.yaml")).read_text(encoding="utf-8"), end="")
            return 0

        if args.command == "restore":
            entry = find_snapshot(spec_path, args.id)
            text = (entry / "spec.yaml").read_text(encoding="utf-8")
            if text == spec_path.read_text(encoding="utf-8"):
                print(f"{entry.name} is identical to the current spec; nothing to restore")
                return 0
            backup, problem = take_snapshot(spec_path, f"before restoring {entry.name}", force=True)
            if backup is None:
                print(problem, file=sys.stderr)
                return 1
            spec_path.write_text(text, encoding="utf-8")
            print(f"✓ restored {entry.name} over {spec_path}; the previous content is {backup.name}")
            return 0

        if args.command == "diff":
            rows = snapshots(spec_path)
            from_entry = find_snapshot(spec_path, args.from_id) if args.from_id else (rows[-1][0] if rows else None)
            to_entry = find_snapshot(spec_path, args.to_id) if args.to_id else None
            if from_entry is None:
                print("no snapshot to compare against — run: specg archive first", file=sys.stderr)
                return 2
            old_text, old = _read(from_entry, spec_path)
            new_text, new = _read(to_entry, spec_path)
            if args.text:
                diff = difflib.unified_diff(
                    old_text.splitlines(True), new_text.splitlines(True),
                    fromfile=from_entry.name, tofile=(to_entry.name if to_entry else spec_path.name),
                )
                sys.stdout.writelines(diff)
                return 0 if old_text == new_text else 1
            lines, changed = semantic_diff(old, new)
            if args.json:
                print(json.dumps({"changed": changed, "from": from_entry.name,
                                  "to": to_entry.name if to_entry else "current",
                                  "lines": [line.strip() for line in lines]}, indent=2, ensure_ascii=False))
                return 0 if changed == 0 else 1
            head = f"{from_entry.name} → {to_entry.name if to_entry else 'current'}"
            print(head)
            print("\n".join(lines) if lines else "  (identical)")
            return 0 if changed == 0 else 1

    except SpecError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2

    return 2


if __name__ == "__main__":
    sys.exit(main())
