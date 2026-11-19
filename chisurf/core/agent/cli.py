"""Command-line driver for the ChiSurf agent.

Run one request and exit::

    python -m chisurf.core.agent "fit every decay in ./data with Lifetime"

or hold a conversation::

    python -m chisurf.core.agent --interactive

The command line is the headless path through the same harness the GUI panel
uses, which is what makes the agent testable and scriptable.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Any

from chisurf.core.agent.context import AgentContext
from chisurf.core.agent.llm import LLMError
from chisurf.core.agent.runtime import AgentConfig, AgentSession, build_session
from chisurf.core.agent.spec import SAFETY_DANGEROUS, SAFETY_READ, SAFETY_WRITE
from chisurf.core.agent.tools import build_default_registry

_EPILOG = """\
examples:
  csc agent "fit the decay in ./data and tell me the lifetime"
  csc agent --example burstwise-distance-distribution -C ./measurements
  csc agent --interactive -C ~/measurements

connect a chat client (Claude Desktop and any MCP client) — put this in the
client's MCP config under "mcpServers":
  {"chisurf": {"command": "python",
               "args": ["-m", "chisurf.core.agent.mcp_server"]}}
The server exposes the read/write tools over stdio; see AGENT.md in the repo
root and the resource chisurf://agent-md for the full setup.
"""


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser for ``python -m chisurf.core.agent``."""
    parser = argparse.ArgumentParser(
        prog="chisurf-agent",
        description="Operate ChiSurf in plain language.",
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("request", nargs="*", help="What you want done.")
    parser.add_argument(
        "--provider", default=None, help="AI provider key (default: the selected one)."
    )
    parser.add_argument("--model", default=None, help="Model identifier override.")
    parser.add_argument(
        "--directory", "-C", default=".", help="Working directory for relative paths."
    )
    parser.add_argument(
        "--interactive", "-i", action="store_true", help="Keep the conversation open."
    )
    parser.add_argument(
        "--safety",
        choices=[SAFETY_READ, SAFETY_WRITE, SAFETY_DANGEROUS],
        default=SAFETY_WRITE,
        help="Highest tool tier the model may use. Default: write — the agent "
        "loads data, fits and exports without asking. 'dangerous' additionally "
        "allows run_python and shell commands, each confirmed on the terminal "
        "unless --yes is given.",
    )
    parser.add_argument("--max-steps", type=int, default=24, help="Model turns per request.")
    parser.add_argument(
        "--yes", "-y", action="store_true", help="Approve dangerous tools without asking."
    )
    parser.add_argument("--quiet", "-q", action="store_true", help="Only print the final answer.")
    parser.add_argument("--json", action="store_true", help="Print the result as JSON.")
    parser.add_argument(
        "--list-tools", action="store_true", help="Print the tool catalogue and exit."
    )
    parser.add_argument(
        "--list-providers",
        action="store_true",
        help="Print the configured AI providers and exit.",
    )
    parser.add_argument(
        "--list-skills", action="store_true", help="Print the skill catalogue and exit."
    )
    parser.add_argument(
        "--list-examples",
        action="store_true",
        help="Print the example prompts and exit.",
    )
    parser.add_argument(
        "--example",
        metavar="ID",
        help="Run one of the example prompts (see --list-examples).",
    )
    parser.add_argument(
        "--no-skills",
        action="store_true",
        help="Do not auto-load skills (they stay reachable through load_skill).",
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable debug logging.")
    parser.add_argument(
        "--acp",
        action="store_true",
        help="Run as an Agent Client Protocol (ACP) server over stdio.",
    )
    return parser


def _print_event(name: str, payload: dict[str, Any]) -> None:
    """Render a runtime event as a single readable console line."""
    if name == "tool.started":
        arguments = json.dumps(payload.get("arguments", {}), default=str)
        print(f"  → {payload.get('tool')} {arguments[:160]}", file=sys.stderr)
    elif name == "tool.completed":
        status = "ok" if payload.get("ok") else "failed"
        print(
            f"  ← {payload.get('tool')} {status} ({payload.get('elapsed_ms')} ms)", file=sys.stderr
        )
    elif name in ("tool.failed", "tool.denied"):
        print(f"  ! {payload.get('tool')}: {payload.get('error')}", file=sys.stderr)
    elif name == "skill.loaded":
        print(
            f"  * skill: {payload.get('skill')} ({payload.get('trigger')})",
            file=sys.stderr,
        )


def _confirm(tool: str, arguments: dict[str, Any]) -> bool:
    """Ask on the terminal before running a dangerous tool."""
    print(f"\nThe agent wants to run '{tool}':", file=sys.stderr)
    print(json.dumps(arguments, indent=2, default=str)[:2000], file=sys.stderr)
    try:
        answer = input("Allow? [y/N] ").strip().lower()
    except EOFError:
        return False
    return answer in ("y", "yes")


def _describe_providers() -> str:
    """Render the configured AI providers as a text table for ``--list-providers``."""
    from chisurf.core.settings import ai_settings

    selected = ai_settings.normalize_provider_key(
        ai_settings.get_api_settings().get("provider", ai_settings.DEFAULT_PROVIDER)
    )
    lines = ["Configured AI providers (selected one marked with *):"]
    for key in sorted(ai_settings.DEFAULT_PROVIDER_SETTINGS):
        settings = ai_settings.get_api_settings(key)
        has_key = bool(ai_settings.get_provider_api_key(key))
        model = str(settings.get("text_model") or settings.get("model") or "—")
        base_url = str(settings.get("base_url") or "—")
        mark = "*" if key == selected else " "
        lines.append(
            f" {mark} {key:<12} model={model:<28} base_url={base_url}"
            f"{'  api_key: set' if has_key else ''}"
        )
    lines.append("")
    lines.append("The agent picks the selected provider unless --provider is given;")
    lines.append("the local provider runs the on-device model with no key needed.")
    return "\n".join(lines)


def build_cli_session(arguments: argparse.Namespace) -> AgentSession:
    """Create the agent session described by parsed command-line *arguments*."""
    context = AgentContext(
        working_directory=arguments.directory,
        allow_code_execution=arguments.safety == SAFETY_DANGEROUS,
        confirm=None if arguments.yes else _confirm,
        event_callback=None if arguments.quiet else _print_event,
    )
    return build_session(
        provider=arguments.provider,
        model=arguments.model,
        working_directory=arguments.directory,
        context=context,
        config=AgentConfig(
            max_steps=arguments.max_steps,
            max_safety=arguments.safety,
            auto_load_skills=not arguments.no_skills,
        ),
    )


def _report(result: Any, as_json: bool) -> None:
    """Print an :class:`AgentResult` in the requested format."""
    if as_json:
        print(
            json.dumps(
                {
                    "text": result.text,
                    "ok": result.ok,
                    "stop_reason": result.stop_reason,
                    "steps": result.steps,
                    "tools": result.tool_names(),
                    "error": result.error,
                },
                indent=2,
            )
        )
    else:
        print(result.text)


def main(argv: list[str] | None = None) -> int:
    """Entry point for ``python -m chisurf.core.agent``.

    Parameters
    ----------
    argv : list of str, optional
        Command-line arguments; ``sys.argv[1:]`` when omitted.

    Returns
    -------
    int
        Process exit status.
    """
    arguments = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if arguments.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    if arguments.list_tools:
        print(build_default_registry().describe(arguments.safety))
        return 0

    if arguments.list_providers:
        print(_describe_providers())
        return 0

    if arguments.list_skills:
        from chisurf.core.agent.skills import SkillLibrary

        library = SkillLibrary.discover()
        for name in library.names():
            skill = library.get(name)
            if skill is None:
                continue
            print(f"{name}\n    {skill.description.strip()}")
            if skill.triggers:
                print(f"    triggers: {', '.join(skill.triggers)}")
            if skill.uses:
                # A composed skill is unreadable without knowing what it is
                # composed of: on its own it is only the joins between steps.
                print(f"    uses: {', '.join(skill.uses)}")
        return 0

    if arguments.list_examples:
        from chisurf.core.agent.example_prompts import describe_examples

        print(describe_examples())
        return 0

    if arguments.acp:
        from chisurf.core.agent.acp_server import run_acp_server

        return run_acp_server(
            provider=arguments.provider,
            model=arguments.model,
            cwd=arguments.directory,
            safety=arguments.safety,
            verbose=arguments.verbose,
        )

    request = " ".join(arguments.request).strip()
    if arguments.example:
        from chisurf.core.agent.example_prompts import get_example, load_examples

        example = get_example(arguments.example)
        if example is None:
            print(
                f"error: no example called {arguments.example!r}. Available: "
                f"{[item.id for item in load_examples()]}",
                file=sys.stderr,
            )
            return 2
        request = example.prompt.strip()
        if not arguments.quiet:
            print(f"# {example.title}\n> {request}\n", file=sys.stderr)
    if not request and not arguments.interactive:
        build_parser().print_help()
        return 2

    try:
        session = build_cli_session(arguments)
    except LLMError as error:
        print(f"error: {error}", file=sys.stderr)
        return 3

    if request:
        result = session.ask(request)
        _report(result, arguments.json)
        if not arguments.interactive:
            return 0 if result.ok else 1

    while arguments.interactive:
        try:
            question = input("\nchisurf> ").strip()
        except (EOFError, KeyboardInterrupt):
            print(file=sys.stderr)
            break
        if not question:
            continue
        if question in ("exit", "quit"):
            break
        try:
            result = session.ask(question)
        except KeyboardInterrupt:
            session.cancel()
            print("cancelled", file=sys.stderr)
            continue
        _report(result, arguments.json)
    return 0
