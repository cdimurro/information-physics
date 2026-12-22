"""Mechanical IP firewall, zero-dependency, domain-agnostic core, and line-budget audit."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

FORBIDDEN_FILENAMES = {
    "frontend",
    "hosted_workbench.py",
    "workspace_model.py",
    "responses_protocol.py",
    "planned_execution.py",
    "analysis_planning.py",
    "analysis_review.py",
    "capital_routing.py",
    "instruments.py",
    "value_instruments.py",
    "adaptive_forecast.py",
    "ownership.py",
    "cash_bridge.py",
    "fiscal.py",
    "revaluation.py",
    "filing_series.py",
    "executed_financial_brief.py",
    "pdf_extraction.py",
    "local_ocr.py",
    "attachments.py",
    "original_store.py",
    "spreadsheet_calculation.py",
    "ecosystem_raster.py",
    "ecosystem_sampling.py",
    "ecosystem_climate.py",
    "ecosystem_evidence.py",
    "ecosystem_sources.py",
    "web_research.py",
    "domain_registry.py",
    "passport_trust.py",
    "calibration.py",
    "outcome_tracking.py",
    "empirical.py",
    "envex_import.py",
    "forest.py",
    "heatpump.py",
    "finance_benchmark.py",
    "fundamentals_benchmark.py",
    "original_document_benchmark.py",
}

FORBIDDEN_PREFIXES = (
    "workbench",
    "finance",
    "fundamentals",
    "financial_",
    "reported_value",
    "deepseek",
)

FORBIDDEN_IMPORT_ROOTS = {
    "frontend",
    "workbench",
    "copilotkit",
    "openui",
    "react",
    "deepseek",
    "openai",
    "anthropic",
    "langchain",
    "llama_index",
    "domain_registry",
    "passport_trust",
    "calibration",
    "outcome_tracking",
    "empirical",
    "ecosystem_raster",
    "ecosystem_sampling",
    "ecosystem_climate",
    "ecosystem_evidence",
    "ecosystem_sources",
    "web_research",
    "capital_routing",
    "instruments",
    "value_instruments",
    "adaptive_forecast",
    "ownership",
    "cash_bridge",
    "fiscal",
    "revaluation",
    "pdf_extraction",
    "local_ocr",
    "attachments",
    "original_store",
    "spreadsheet_calculation",
    "envex_import",
    "forest",
    "heatpump",
}

STDLIB_ALLOWED = {
    "__future__",
    "argparse",
    "ast",
    "collections",
    "dataclasses",
    "hashlib",
    "io",
    "json",
    "math",
    "pathlib",
    "re",
    "sys",
    "typing",
}

CORE_DOMAIN_AGNOSTIC_MODULES = (
    "model.py",
    "model_case.py",
    "priors.py",
    "channels.py",
    "_case_parse.py",
    "evidence.py",
    "_evidence_rbi.py",
    "decision.py",
    "_decision_core.py",
    "_decision_limits.py",
    "_decision_intervals.py",
    "decision_record.py",
    "robustness.py",
    "portfolio.py",
    "_portfolio_options.py",
    "_phased_portfolio.py",
    "_mckp.py",
    "capture_gap.py",
)


def python_files():
    return sorted(SRC.rglob("*.py"))


def test_no_forbidden_proprietary_filenames():
    offenders = [
        str(path.relative_to(ROOT))
        for path in SRC.rglob("*")
        if path.name in FORBIDDEN_FILENAMES
        or any(path.stem.startswith(prefix) for prefix in FORBIDDEN_PREFIXES)
        or path.name.startswith("frontend")
    ]
    assert offenders == []


def imported_roots():
    roots = set()
    for path in python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    roots.add(node.module.split(".")[0])
    return roots


def test_no_private_or_provider_imports():
    offenders = sorted(imported_roots() & FORBIDDEN_IMPORT_ROOTS)
    assert offenders == []


def test_only_stdlib_and_own_package_are_imported():
    extra = imported_roots() - STDLIB_ALLOWED
    assert extra <= {"information_physics"}, f"unexpected import roots: {sorted(extra)}"


def test_no_third_party_runtime_dependencies():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    project = text.split("[project]", 1)[1].split("\n[", 1)[0]
    match = re.search(r"^dependencies\s*=\s*(\[.*?\])\s*$", project, re.MULTILINE | re.DOTALL)
    assert match is not None, "pyproject.toml must declare [project].dependencies"
    assert match.group(1).strip() == "[]"


def test_license_is_mit():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^license\s*=\s*"MIT"', text, re.MULTILINE)
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert license_text.startswith("MIT License")
    assert "Exergy Lab" in license_text
    assert "Permission is hereby granted, free of charge" in license_text


def test_package_version_matches_pyproject():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    py_match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert py_match is not None
    ver_text = (SRC / "information_physics" / "_version.py").read_text(encoding="utf-8")
    ver_match = re.search(r'^__version__\s*=\s*"([^"]+)"', ver_text, re.MULTILINE)
    assert ver_match is not None
    assert py_match.group(1) == ver_match.group(1)


def test_no_private_repository_paths_are_referenced():
    pattern = re.compile(r"projects[\\/]+information-physics(?!-public)")
    offenders = [
        str(path.relative_to(ROOT))
        for path in list(SRC.rglob("*.py")) + list((ROOT / "tests").rglob("*.py"))
        if pattern.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_every_source_module_is_within_the_line_budget():
    oversized = {
        path.name: len(path.read_text(encoding="utf-8").splitlines())
        for path in python_files()
        if len(path.read_text(encoding="utf-8").splitlines()) > 300
    }
    assert oversized == {}


def test_core_primitives_contain_no_energy_specific_fields():
    pattern = re.compile(r"\b(sink_c|MWh_ex|exergy_avoided|entropy_avoided)\b|MJ/K")
    offenders = []
    for fname in CORE_DOMAIN_AGNOSTIC_MODULES:
        body = (SRC / "information_physics" / fname).read_text(encoding="utf-8")
        if pattern.search(body):
            offenders.append(fname)
    assert offenders == [], f"energy-specific tokens leaked into core modules: {offenders}"


def test_mcp_server_preserves_downstream_contract_and_6_tool_cap():
    from information_physics import mcp_server

    for sym in ("McpSession", "TOOLS", "handle_request", "SERVER_NAME", "main"):
        assert hasattr(mcp_server, sym), f"missing required downstream export {sym}"
    assert len(mcp_server.TOOLS) == 6
    assert mcp_server.SERVER_NAME == "information-physics"
