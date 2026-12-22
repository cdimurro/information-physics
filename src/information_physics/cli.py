"""Zero-dependency CLI for Information Physics v1.1."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from . import _version
from ._cli_format import format_json, format_summary
from ._decision_intervals import summarize_two_ledger
from ._strict import check_fields
from .capture_gap import audit_capture_gap
from .decision import evaluate_case
from .evidence import audit_evidence
from .examples import get_example, list_examples
from .mcp_server import TOOLS, handle_request
from .mcp_server import main as mcp_main
from .model import normalize_limit_status
from .model_case import parse_value_vector
from .passport import SUPPORTED_KINDS, compute_kind, seal_passport, verify_passport
from .portfolio import allocate_portfolio
from .report import render_brief
from .schemas import get_schema, list_schemas


def _load_json(path_str: str) -> Any:
    raw = sys.stdin.read() if path_str == "-" else Path(path_str).read_text(encoding="utf-8")
    return json.loads(raw)


def _emit(text: str, out_path: Optional[str] = None) -> None:
    if out_path:
        Path(out_path).write_text(
            text + ("\n" if not text.endswith("\n") else ""), encoding="utf-8"
        )
    else:
        print(text)


def _cmd_update(args: argparse.Namespace) -> int:
    parent = _load_json(args.passport)
    check = verify_passport(parent)
    if not check["valid"]:
        raise ValueError(f"parent passport failed verification: {check}")
    if parent.get("kind") != "evaluate_case":
        raise ValueError(f"update requires an 'evaluate_case' passport, got {parent.get('kind')!r}")

    case_input = json.loads(json.dumps(parent["input"]))
    obs = list(case_input.get("observations") or [])
    for item in args.observe or ():
        if ":" not in item:
            raise ValueError(f"--observe must be 'channel_id:signal', got {item!r}")
        cid, sig = item.split(":", 1)
        obs.append({"channel_id": cid.strip(), "signal": sig.strip()})
    if obs:
        case_input["observations"] = obs

    lvs = list(case_input.get("limit_verifications") or [])
    for item in args.verify_limit or ():
        if "=" not in item:
            raise ValueError(f"--verify-limit must be 'limit=pass|breach', got {item!r}")
        lname, st = item.split("=", 1)
        norm = normalize_limit_status(st.strip(), lname)
        if norm not in ("pass", "breach"):
            raise ValueError(f"--verify-limit status must be 'pass' or 'breach', got {st!r}")
        lvs.append({"limit": lname.strip(), "status": norm, "evidence": "cli_update"})
    if lvs:
        case_input["limit_verifications"] = lvs

    child = seal_passport(
        {
            "kind": "evaluate_case",
            "input": case_input,
            "parent_passport_digest": parent["digest"],
            "provenance": {"updated_from": parent["digest"]},
        }
    )
    if args.seal_out:
        _emit(format_json(child), args.seal_out)
    _emit(format_json(child) if args.json else format_summary("update", child))
    return 0


def _cmd_ledger(args: argparse.Namespace) -> int:
    raw = _load_json(args.file)
    if isinstance(raw, list):
        vec_list = raw
        limits: Mapping[str, str] = {}
    elif isinstance(raw, Mapping):
        check_fields(raw, ("accounts", "case_limits", "vectors"), "ledger input")
        vec_list = raw.get("vectors") or raw.get("accounts") or []
        limits = {
            k: normalize_limit_status(v, k) for k, v in (raw.get("case_limits") or {}).items()
        }
    else:
        raise ValueError("ledger input must be a list of ValueVectors or an object with 'vectors'")
    parsed = [parse_value_vector(v) for v in vec_list]
    res = summarize_two_ledger(parsed, case_limits=limits)
    _emit(format_json(res))
    return 0


def _cmd_doctor() -> int:
    checks: List[Dict[str, Any]] = []
    for ex in list_examples():
        spec = get_example(ex["name"])
        result = compute_kind(spec["kind"], spec["payload"])
        sealed = seal_passport({"kind": spec["kind"], "input": spec["payload"], "result": result})
        verified = verify_passport({"passport": sealed})
        if not verified["valid"] or not verified["reproduced"]:
            raise RuntimeError(f"doctor failed on example {ex['name']!r}")
        checks.append(
            {
                "example": ex["name"],
                "kind": spec["kind"],
                "digest": sealed["digest"][:16],
                "ok": True,
            }
        )
    init = handle_request("initialize", {"protocolVersion": "2025-11-25"}, structured=True)
    listed = handle_request("tools/list", {}, structured=True)
    summary = {
        "version": _version.__version__,
        "mcp_tools": len(TOOLS),
        "mcp_protocol": init["protocolVersion"],
        "structured_tools": len(listed["tools"]),
        "examples_verified": checks,
        "status": "ok",
    }
    _emit(format_json(summary))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="information-physics", description="Information Physics v1.1 CLI"
    )
    p.add_argument(
        "--version", action="version", version=f"information-physics {_version.__version__}"
    )
    sub = p.add_subparsers(dest="command", required=True)

    for cmd in ("audit", "evaluate", "allocate", "gap"):
        sp = sub.add_parser(cmd, help=f"Run {cmd} on a JSON input file (or '-' for stdin)")
        sp.add_argument("file")
        sp.add_argument("--json", action="store_true", help="Output raw JSON")

    up = sub.add_parser(
        "update", help="Update a sealed evaluate_case passport with new observations/limits"
    )
    up.add_argument("--passport", required=True, help="Path to parent v2 passport JSON")
    up.add_argument(
        "--observe", action="append", default=[], help="Observation 'channel_id:signal'"
    )
    up.add_argument(
        "--verify-limit", action="append", default=[], help="Limit verification 'limit=pass|breach'"
    )
    up.add_argument("--seal-out", default=None, help="Write chained child passport JSON to file")
    up.add_argument("--json", action="store_true", help="Output raw JSON")

    sl = sub.add_parser("seal", help="Compute and seal a canonical v2 SHA-256 passport")
    sl.add_argument("file", help="Path to input payload JSON")
    sl.add_argument("--kind", required=True, choices=list(SUPPORTED_KINDS))
    sl.add_argument("--parent", default=None, help="Optional parent passport JSON file")
    sl.add_argument("--out", default=None, help="Output file path")

    vf = sub.add_parser(
        "verify", help="Verify digest, self-reproduction, and parent chain of a passport"
    )
    vf.add_argument("file", help="Path to passport JSON")
    vf.add_argument("--parent", default=None, help="Optional parent passport JSON file")
    vf.add_argument("--json", action="store_true")

    rp = sub.add_parser("report", help="Render a Markdown or HTML Decision Brief")
    rp.add_argument("file", help="Path to tool output or passport JSON")
    rp.add_argument("--format", choices=["markdown", "html"], default="markdown")
    rp.add_argument("--out", default=None)

    lg = sub.add_parser("ledger", help="Summarize standalone Two-Ledger ValueVectors")
    lg.add_argument("file")

    ex = sub.add_parser("examples", help="List, dump, or run the 4 flagship examples")
    ex.add_argument("--run", default=None, help="Run named example")
    ex.add_argument("--dump", default=None, help="Dump named example JSON input")

    sc = sub.add_parser("schema", help="Show JSON schema and template for a tool")
    sc.add_argument("name", nargs="?", default=None)

    sub.add_parser("doctor", help="Run end-to-end deterministic self-checks")
    sub.add_parser("mcp", help="Run the stdio JSON-RPC MCP server")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        cmd = args.command
        if cmd == "audit":
            res = audit_evidence(_load_json(args.file))
            _emit(format_json(res))
        elif cmd == "evaluate":
            res = evaluate_case(_load_json(args.file))
            _emit(format_json(res) if args.json else format_summary("evaluate", res))
        elif cmd == "allocate":
            res = allocate_portfolio(_load_json(args.file))
            _emit(format_json(res) if args.json else format_summary("allocate", res))
        elif cmd == "gap":
            res = audit_capture_gap(_load_json(args.file))
            _emit(format_json(res) if args.json else format_summary("gap", res))
        elif cmd == "update":
            return _cmd_update(args)
        elif cmd == "seal":
            parent_doc = _load_json(args.parent) if args.parent else None
            sealed = seal_passport(
                {
                    "kind": args.kind,
                    "input": _load_json(args.file),
                    "parent_passport": parent_doc,
                }
            )
            _emit(format_json(sealed), args.out)
        elif cmd == "verify":
            parent_doc = _load_json(args.parent) if args.parent else None
            res = verify_passport(_load_json(args.file), parent_passport=parent_doc)
            _emit(format_json(res) if args.json else format_summary("verify", res))
            return 0 if res["valid"] else 1
        elif cmd == "report":
            _emit(render_brief(_load_json(args.file), fmt=args.format), args.out)
        elif cmd == "ledger":
            return _cmd_ledger(args)
        elif cmd == "examples":
            if args.dump:
                _emit(format_json(get_example(args.dump)["payload"]))
            elif args.run:
                spec = get_example(args.run)
                _emit(format_json(compute_kind(spec["kind"], spec["payload"])))
            else:
                _emit(format_json(list_examples()))
        elif cmd == "schema":
            _emit(format_json(get_schema(args.name) if args.name else list_schemas()))
        elif cmd == "doctor":
            return _cmd_doctor()
        elif cmd == "mcp":
            return mcp_main()
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
