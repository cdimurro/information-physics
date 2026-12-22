"""Shipped docs teach only names and commands that exist."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pytest

from information_physics import get_example, list_examples
from information_physics.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]
DOCS = (
    ".agents/skills/information-physics/SKILL.md",
    "CONTRIBUTING.md",
    "README.md",
    "docs/SPECIFICATION.md",
    "docs/agent-integration.md",
    "docs/investor-and-business-guide.md",
    "docs/worked-examples.md",
)
REMOVED_NAMES = (
    "RealValueAccount",
    "act_now",
    "allocate_decision_portfolio",
    "blocked_by_guardrail",
    "build_real_value_account",
    "case_guardrails",
    "check_first",
    "compute_channel_projection",
    "do_not_act",
    "evaluate_channel_identification",
    "evaluate_decision_policy",
    "evaluate_resource_bounded_identifiability",
    "exergy_avoided_by_world",
    "export_value_case",
    "externalities_by_world",
    "financial_payoff_by_world",
    "guardrails",
    "guardrails_by_world",
    "is_safe_fallback",
    "price_measurement",
    "rank_measurement_portfolio",
    "upfront_cost_currency",
    "verify_value_case",
)


def _current_text(doc):
    text = (ROOT / doc).read_text(encoding="utf-8")
    # Migration tables name the old API on purpose.
    return re.sub(r"(?ms)^## [^\n]*Migration.*?(?=^## |\Z)", "", text)


@pytest.mark.parametrize("doc", DOCS)
def test_docs_do_not_teach_removed_names(doc):
    text = _current_text(doc)
    found = [n for n in REMOVED_NAMES if re.search(rf"`[^`\n]*\b{n}\b|\"{n}\"", text)]
    assert found == []


@pytest.mark.parametrize("name", [ex["name"] for ex in list_examples()])
def test_example_files_are_utf8_copies_of_the_built_in_examples(name):
    path = ROOT / "examples" / f"{name.replace('-', '_')}.json"
    on_disk = json.loads(path.read_text(encoding="utf-8"))
    assert on_disk == json.loads(json.dumps(get_example(name)["payload"]))


@pytest.mark.parametrize("doc", DOCS)
def test_documented_cli_commands_exist(doc):
    subcommands = next(
        a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction)
    ).choices
    used = re.findall(r"(?m)(?:^|`)information-physics ([a-z][a-z-]*)", _current_text(doc))
    assert sorted(set(used) - set(subcommands)) == []


def test_readme_keeps_the_mcp_registry_ownership_marker():
    server = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"mcp-name: {server['name']}" in readme
    assert len(server["description"]) <= 100
