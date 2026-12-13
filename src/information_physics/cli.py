"""Command line interface: ``information-physics``.

Every subcommand accepts ``--json`` for machine-readable output and can read its
payload from a file or from stdin (``--input -``).
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence

from . import _version
from .accounts import build_real_value_account
from .canonical import canonical_json
from .channels import ObservationChannel
from .examples import WORKED_EXAMPLES, list_worked_examples, run_worked_example
from .exergy_bridge import from_exergy_ledger_record, from_exergy_match
from .exergy_voi import value_of_exergy_information
from .identification import (
    WorldState,
    evaluate_channel_identification,
)
from .passport import verify_value_case


def _load(path: str) -> Dict[str, Any]:
    if path == "-":
        payload = json.load(sys.stdin)
    else:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    if not isinstance(payload, dict):
        raise SystemExit("input must be a JSON object")
    return payload


def _emit(payload: Any, as_json: bool, lines: Sequence[str] = ()) -> int:
    if as_json:
        print(canonical_json(payload))
        return 0
    for line in lines:
        print(line)
    return 0


def _worlds(payload: Sequence[Mapping[str, Any]]) -> List[WorldState]:
    return [
        WorldState(
            id=str(item["id"]),
            description=str(item.get("description", "")),
            value=float(item["value"]),
            probability=item.get("probability"),
            protected_requirement_met=bool(item.get("protected_requirement_met", True)),
            exergy_destroyed_mwh=item.get("exergy_destroyed_mwh"),
        )
        for item in payload
    ]


def _channels(payload: Sequence[Mapping[str, Any]]) -> List[ObservationChannel]:
    return [
        ObservationChannel(
            id=str(item["id"]),
            matrix={str(w): dict(row) for w, row in dict(item["matrix"]).items()},
            description=str(item.get("description", "")),
            cost=float(item.get("cost", 0.0)),
        )
        for item in payload
    ]


def cmd_examples(args: argparse.Namespace) -> int:
    if args.name:
        case = run_worked_example(args.name)
        lines = [
            case["title"],
            case["narrative"],
            f"claim_status = {case['identification']['claim_status']}",
            f"go_permitted = {case['identification']['go_permitted']}",
            f"passport digest = {case['value_case']['digest']}",
        ]
        return _emit(case, args.json, lines)
    catalogue = list_worked_examples()
    return _emit(catalogue, args.json, [f"{item['id']}: {item['title']}" for item in catalogue])


def cmd_identify(args: argparse.Namespace) -> int:
    payload = _load(args.input)
    result = evaluate_channel_identification(
        claim=str(payload["claim"]),
        threshold=float(payload["threshold"]),
        worlds=_worlds(payload["worlds"]),
        channels=_channels(payload["channels"]),
        current_channel_id=str(payload["current_channel_id"]),
    ).to_dict()
    lines = [
        f"claim_status = {result['claim_status']}",
        f"identified interval = {result['identified_value_interval']}",
        f"go_permitted = {result['go_permitted']}",
        f"evpi = {result['evpi']:.6g}  evsi = {result['evsi']:.6g}",
        f"net VoI = {result['net_value_of_information']:.6g}",
    ]
    return _emit(result, args.json, lines)


def cmd_account(args: argparse.Namespace) -> int:
    payload = _load(args.input)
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
    ).to_dict()
    lines = [
        f"{account['label']} ({account['affected_party']}) admissible = {account['admissible']}",
        *[f"  - {reason}" for reason in account["inadmissibility_reasons"]],
    ]
    return _emit(account, args.json, lines)


def cmd_exergy_voi(args: argparse.Namespace) -> int:
    payload = _load(args.input)
    result = value_of_exergy_information(
        _worlds(payload["worlds_with_x_dest"]),
        _channels([payload["current_channel"]])[0],
        _channels(payload.get("candidate_channels") or []),
        sink_c=float(payload.get("sink_c", 20.0)),
    ).to_dict()
    lines = [
        f"expected X_dest = {result['expected_exergy_destruction_mwh_ex']:.6g} MWh_ex",
        f"EVSI = {result['evsi_mwh_ex']:.6g} MWh_ex",
        f"net VoI = {result['net_value_of_information_mwh_ex']:.6g} MWh_ex",
        f"entropy avoided = {result['evsi_mj_per_k_avoided']:.6g} MJ/K",
        f"at T0 = {result['sink_c']} C",
    ]
    return _emit(result, args.json, lines)


def cmd_bridge(args: argparse.Namespace) -> int:
    payload = _load(args.input)
    if args.kind == "match":
        account = from_exergy_match(payload).to_dict()
        return _emit(
            account, args.json, [f"{account['label']}: admissible = {account['admissible']}"]
        )
    interop = from_exergy_ledger_record(
        payload,
        sink_c=float(payload.get("sink_c", 20.0)),
        demand_fx=float(payload.get("demand_fx", 0.5)),
    ).to_dict()
    lines = [
        f"{interop['record_id']} fidelity = {interop['fidelity_tier']}",
        f"unidentified = {interop['unidentified']}",
        f"retention = {interop['projection']['information_retention_ratio']:.6g}",
        f"recommendation = {interop['measurement_recommendation']['action']}: "
        f"{interop['measurement_recommendation']['reason']}",
    ]
    return _emit(interop, args.json, lines)


def cmd_verify_case(args: argparse.Namespace) -> int:
    payload = _load(args.input)
    result = verify_value_case(payload)
    lines = [
        f"valid = {result['valid']}",
        f"case_id = {result['case_id']}",
        f"recomputed digest = {result['recomputed_digest']}",
        "certifies source truth = False; authorizes spending = False",
    ]
    return _emit(result, args.json, lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="information-physics",
        description=(
            "The Physics of Information Capital: channels, identification, "
            "Value of Information, Real-Value Accounts."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"information-physics {_version.__version__}"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    examples = sub.add_parser("examples", help="list or run the four worked examples")
    examples.add_argument("name", nargs="?", choices=sorted(WORKED_EXAMPLES))
    examples.add_argument("--json", action="store_true")
    examples.set_defaults(func=cmd_examples)

    identify = sub.add_parser(
        "identify", help="evaluate channel identification and value of information"
    )
    identify.add_argument("--input", required=True, help="JSON payload path, or - for stdin")
    identify.add_argument("--json", action="store_true")
    identify.set_defaults(func=cmd_identify)

    account = sub.add_parser("account", help="build a vector Real-Value Account")
    account.add_argument("--input", required=True)
    account.add_argument("--json", action="store_true")
    account.set_defaults(func=cmd_account)

    voi = sub.add_parser("exergy-voi", help="thermodynamic value of information in MWh_ex and MJ/K")
    voi.add_argument("--input", required=True)
    voi.add_argument("--json", action="store_true")
    voi.set_defaults(func=cmd_exergy_voi)

    bridge = sub.add_parser("bridge", help="ingest an Exergy Match or exergy-ledger record")
    bridge.add_argument("kind", choices=["match", "ledger"])
    bridge.add_argument("--input", required=True)
    bridge.add_argument("--json", action="store_true")
    bridge.set_defaults(func=cmd_bridge)

    verify = sub.add_parser("verify-case", help="verify a Value Case passport digest")
    verify.add_argument("--input", required=True)
    verify.add_argument("--json", action="store_true")
    verify.set_defaults(func=cmd_verify_case)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
