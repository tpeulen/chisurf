"""The agent CLI: default safety tier, catalogue flags, csc forwarding.

The CLI is the headless path through the same harness the GUI panel uses;
these tests pin the surface a script or an agent shells out to:
``python -m chisurf.core.agent`` / ``csc agent`` / ``chisurf-agent``.
"""

from __future__ import annotations

import pytest
from click.testing import CliRunner

from chisurf.core.agent.cli import build_parser, main
from chisurf.core.agent.spec import SAFETY_DANGEROUS, SAFETY_WRITE


def test_the_default_safety_tier_is_write_not_dangerous():
    """A scripted run must not silently get code-execution tools."""
    arguments = build_parser().parse_args(["do something"])
    assert arguments.safety == SAFETY_WRITE
    # ... and dangerous stays explicitly opt-in.
    assert build_parser().parse_args(["--safety", "dangerous", "x"]).safety == SAFETY_DANGEROUS


def test_list_providers_prints_the_provider_table(capsys):
    assert main(["--list-providers"]) == 0
    out = capsys.readouterr().out
    assert "local" in out and "selected" in out


def test_list_tools_lists_the_workflow_tools(capsys):
    assert main(["--list-tools"]) == 0
    out = capsys.readouterr().out
    for name in ("load_data", "create_fit", "run_fit", "detect_smfret", "ask_user"):
        assert name in out


def test_help_shows_the_mcp_config_hint(capsys):
    with pytest.raises(SystemExit) as excinfo:
        build_parser().parse_args(["--help"])
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    assert "mcp_server" in out
    assert "mcpServers" in out
    assert "csc agent" in out


def test_csc_agent_forwards_to_the_agent_cli():
    """`csc agent <args>` runs the same main() as `python -m chisurf.core.agent`."""
    from chisurf.core.cli import cli

    runner = CliRunner()
    result = runner.invoke(cli, ["agent", "--list-providers"])
    assert result.exit_code == 0, result.output
    assert "local" in result.output


def test_csc_help_lists_the_agent_command():
    from chisurf.core.cli import cli

    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "agent" in result.output
