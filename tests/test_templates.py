"""Every starter template returned by `schema --template` must run as is."""

from __future__ import annotations

import copy

import pytest

from information_physics import TEMPLATES, get_schema
from information_physics._mcp_handlers import HANDLERS


@pytest.mark.parametrize("name", sorted(TEMPLATES))
def test_starter_template_runs_unchanged(name):
    result = HANDLERS[name](copy.deepcopy(get_schema(name)["template"]))
    if name == "verify_passport":
        assert result["valid"] is True
        assert result["reproduced"] is True
