"""Command line interface: ``information-physics``.

Every subcommand accepts ``--json`` for machine-readable output and can read its
payload from a file or from stdin (``--input -``).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from . import _version
from ._cli_format import (
    doctor_summary,
    emit,
    format_bridge_ledger,
    format_exergy_voi,
    format_identification,
    format_measurement_economics,
    format_measurement_portfolio,
    format_projection,
    format_worked_example,
    load_json_object,
    parse_channels,
    parse_worlds,
)
from ._complexity_io import (
    evaluate_resource_bounded_identifiability_from_dict,
    format_resource_bounded_identifiability,
)
from ._decision_format import format_decision_policy, format_decision_portfolio
from ._decision_io import (
    allocate_decision_portfolio_from_dict,
    evaluate_decision_policy_response,
)
from ._portfolio import price_measurement_from_dict, rank_measurement_portfolio
from .accounts import build_real_value_account
from .channels import channel_projection
from .examples import WORKED_EXAMPLES, list_worked_examples, run_worked_example
from .exergy_bridge import from_exergy_ledger_record, from_exergy_match
from .exergy_voi import value_of_exergy_information
from .identification import evaluate_channel_identification
from .mcp_server import TOOLS
from .mcp_server import main as mcp_main
from .passport import verify_value_case
from .report import REPORT_FORMATS, render_value_case_report
from .schemas import SCHEMA_NAMES, get_schema, starter_template


def cmd_examples(args: argparse.Namespace) -> int:
    if args.name:
        case = run_worked_example(args.name)
        return emit(case, args.json, format_worked_example(case))
    catalogue = list_worked_examples()
    return emit(
        catalogue,
        args.json,
        [f"{item['id']} [{item['domain']}]: {item['title']}" for item in catalogue],
    )


def cmd_policy(args: argparse.Namespace) -> int:
    result = evaluate_decision_policy_response(load_json_object(args.input))
    return emit(result, args.json, format_decision_policy(result))


def cmd_allocate(args: argparse.Namespace) -> int:
    payload = load_json_object(args.input)
    if args.budget is not None:
        payload = {**payload, "budget_currency": float(args.budget)}
    if args.max_projects is not None:
        payload = {**payload, "max_projects": int(args.max_projects)}
    if args.capital_basis is not None:
        payload = {**payload, "capital_basis": str(args.capital_basis)}
    result = allocate_decision_portfolio_from_dict(payload, include_decision_record=True)
    return emit(result, args.json, format_decision_portfolio(result))


def cmd_measure(args: argparse.Namespace) -> int:
    result = price_measurement_from_dict(load_json_object(args.input)).to_dict()
    return emit(result, args.json, format_measurement_economics(result))


def cmd_budget(args: argparse.Namespace) -> int:
    payload = load_json_object(args.input)
    cases = [price_measurement_from_dict(item) for item in payload["cases"]]
    budget = args.budget if args.budget is not None else payload.get("budget_currency")
    max_dep = (
        args.max_deployments if args.max_deployments is not None else payload.get("max_deployments")
    )
    result = rank_measurement_portfolio(
        cases,
        budget_currency=None if budget is None else float(budget),
        max_deployments=None if max_dep is None else int(max_dep),
        work_budget_units=int(payload.get("work_budget_units", 50_000)),
        optimizer=str(args.optimizer or payload.get("optimizer", "exact_mckp")),
    )
    return emit(result, args.json, format_measurement_portfolio(result))


def cmd_rbi(args: argparse.Namespace) -> int:
    result = evaluate_resource_bounded_identifiability_from_dict(
        load_json_object(args.input)
    ).to_dict()
    return emit(result, args.json, format_resource_bounded_identifiability(result))


def cmd_identify(args: argparse.Namespace) -> int:
    payload = load_json_object(args.input)
    result = evaluate_channel_identification(
        claim=str(payload["claim"]),
        threshold=float(payload["threshold"]),
        worlds=parse_worlds(payload["worlds"]),
        channels=parse_channels(payload["channels"]),
        current_channel_id=str(payload["current_channel_id"]),
        relation=str(payload.get("relation", "at_least")),
    ).to_dict()
    return emit(result, args.json, format_identification(result))


def cmd_project(args: argparse.Namespace) -> int:
    payload = load_json_object(args.input)
    channel = parse_channels([payload["channel"]])[0]
    result = channel_projection(payload["p"], payload["q"], channel).to_dict()
    return emit(result, args.json, format_projection(result))


def cmd_account(args: argparse.Namespace) -> int:
    payload = load_json_object(args.input)
    account = build_real_value_account(
        id=str(payload["id"]),
        label=str(payload["label"]),
        account_type=str(payload["account_type"]),
        affected_party=str(payload["affected_party"]),
        unit=str(payload.get("unit", "MWh_ex")),
        fidelity_tier=str(payload["fidelity_tier"]),
        dimensions=payload.get("dimensions") or {},
        protected_threshold_met=payload.get("protected_threshold_met"),
        notes=payload.get("notes") or (),
        currency=payload.get("currency"),
        guardrails=payload.get("guardrails"),
    ).to_dict()
    lines = [
        f"{account['label']} ({account['affected_party']}) admissible = {account['admissible']}",
        *[f"  - {reason}" for reason in account["inadmissibility_reasons"]],
    ]
    return emit(account, args.json, lines)


def cmd_exergy_voi(args: argparse.Namespace) -> int:
    payload = load_json_object(args.input)
    price = payload.get("exergy_price_per_mwh_ex")
    result = value_of_exergy_information(
        parse_worlds(payload["worlds_with_x_dest"]),
        parse_channels([payload["current_channel"]])[0],
        parse_channels(payload.get("candidate_channels") or []),
        sink_c=float(payload.get("sink_c", 20.0)),
        exergy_price_per_mwh_ex=None if price is None else float(price),
    ).to_dict()
    return emit(result, args.json, format_exergy_voi(result))


def cmd_bridge(args: argparse.Namespace) -> int:
    payload = load_json_object(args.input)
    if args.kind == "match":
        account = from_exergy_match(payload).to_dict()
        msg = f"{account['label']}: admissible = {account['admissible']}"
        return emit(account, args.json, [msg])
    interop = from_exergy_ledger_record(
        payload,
        sink_c=float(payload.get("sink_c", 20.0)),
        demand_fx=float(payload.get("demand_fx", 0.5)),
    ).to_dict()
    return emit(interop, args.json, format_bridge_ledger(interop))


def cmd_verify_case(args: argparse.Namespace) -> int:
    result = verify_value_case(load_json_object(args.input))
    lines = [
        f"valid = {result['valid']}",
        f"case_id = {result['case_id']}",
        f"recomputed digest = {result['recomputed_digest']}",
        "certifies source truth = False; authorizes spending = False",
    ]
    return emit(result, args.json, lines, exit_code=0 if result["valid"] else 1)


def cmd_report(args: argparse.Namespace) -> int:
    rendered = render_value_case_report(load_json_object(args.input), fmt=args.format)
    if args.output:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered, encoding="utf-8")
        print(f"wrote {target}", file=sys.stderr)
    else:
        print(rendered, end="")
    return 0


def cmd_schema(args: argparse.Namespace) -> int:
    if not args.name:
        return emit({"schemas": list(SCHEMA_NAMES)}, args.json, list(SCHEMA_NAMES))
    data = starter_template(args.name) if args.template else get_schema(args.name)
    print(json.dumps(data, indent=2, sort_keys=True))
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    payload, lines = doctor_summary(_version.__version__, len(WORKED_EXAMPLES), len(TOOLS))
    return emit(payload, args.json, lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="information-physics",
        description=(
            "Information Physics: The Physics of Measurement Economics and "
            "Non-Compensatory Physical-Economic Accounting."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"information-physics {_version.__version__}"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    examples = sub.add_parser("examples", help="list or run the seven worked examples")
    examples.add_argument("name", nargs="?", choices=sorted(WORKED_EXAMPLES))
    examples.add_argument("--json", action="store_true")
    examples.set_defaults(func=cmd_examples)

    for cmd_name, help_text, handler in (
        ("policy", "evaluate actions and checks -> ACT_NOW / CHECK_FIRST playbook", cmd_policy),
        ("measure", "price F0 blindness and sensor ROI in MWh_ex, MJ/K, and $", cmd_measure),
        ("identify", "evaluate identification and value of information", cmd_identify),
        ("project", "project distributions through a channel (DPI audit)", cmd_project),
        ("account", "build a non-compensatory vector Real-Value Account", cmd_account),
        ("exergy-voi", "thermodynamic value of information in MWh_ex and MJ/K", cmd_exergy_voi),
        ("verify-case", "verify a Value Case passport digest", cmd_verify_case),
        ("rbi", "evaluate Resource-Bounded Identifiability over compute budgets", cmd_rbi),
    ):
        p = sub.add_parser(cmd_name, help=help_text)
        p.add_argument("--input", required=True, help="JSON payload path, or - for stdin")
        p.add_argument("--json", action="store_true")
        p.set_defaults(func=handler)

    alloc = sub.add_parser("allocate", help="allocate capital across competing decisions (MCKP)")
    alloc.add_argument("--input", required=True, help="JSON portfolio path, or - for stdin")
    alloc.add_argument("--budget", type=float, default=None, help="override budget_currency")
    alloc.add_argument("--max-projects", type=int, default=None, help="max projects funded")
    alloc.add_argument("--capital-basis", choices=["expected", "worst_case_peak"], default=None)
    alloc.add_argument("--json", action="store_true")
    alloc.set_defaults(func=cmd_allocate)

    bud = sub.add_parser(
        "budget", help="allocate a measurement budget across blind physical assets"
    )
    bud.add_argument("--input", required=True, help="JSON portfolio path, or - for stdin")
    bud.add_argument("--budget", type=float, default=None, help="override budget_currency ceiling")
    bud.add_argument("--max-deployments", type=int, default=None, help="max assets deployed")
    bud.add_argument("--optimizer", choices=["exact_mckp", "greedy_top1"], default=None)
    bud.add_argument("--json", action="store_true")
    bud.set_defaults(func=cmd_budget)

    bridge = sub.add_parser("bridge", help="ingest an Exergy Match or exergy-ledger record")
    bridge.add_argument("kind", choices=["match", "ledger"])
    bridge.add_argument("--input", required=True)
    bridge.add_argument("--json", action="store_true")
    bridge.set_defaults(func=cmd_bridge)

    rep = sub.add_parser("report", help="render a Value Case passport to Markdown or HTML")
    rep.add_argument("--input", required=True)
    rep.add_argument("--format", choices=REPORT_FORMATS, default="markdown")
    rep.add_argument("--output", default=None)
    rep.set_defaults(func=cmd_report)

    sch = sub.add_parser("schema", help="print JSON Schema or starter --template for a command")
    sch.add_argument("name", nargs="?", choices=SCHEMA_NAMES)
    sch.add_argument("--template", action="store_true", help="emit a ready-to-edit JSON template")
    sch.add_argument("--json", action="store_true")
    sch.set_defaults(func=cmd_schema)

    doc = sub.add_parser("doctor", help="check environment, CLI, and MCP tool readiness")
    doc.add_argument("--json", action="store_true")
    doc.set_defaults(func=cmd_doctor)
    sub.add_parser("mcp", help="run the stdio JSON-RPC MCP server").set_defaults(
        func=lambda _args: mcp_main()
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
