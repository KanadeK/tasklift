from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from tasklift import __version__
from tasklift.migration import MappingError, parse_path_mappings, parse_user_mappings
from tasklift.plan import PlanOutputError, audit_target, plan_target
from tasklift.report import render_json, render_text
from tasklift.xmlio import TaskXmlError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tasklift",
        description="Compile portable copies of exported Windows Task Scheduler XML.",
    )
    parser.add_argument("--version", action="store_true", help="show the installed version")
    subparsers = parser.add_subparsers(dest="command")

    audit = subparsers.add_parser("audit", help="audit exported XML without writing")
    audit.add_argument("target", type=Path)
    _add_mapping_arguments(audit)
    audit.add_argument("--format", choices=("text", "json"), default="text")

    plan = subparsers.add_parser("plan", help="write reviewed migration copies")
    plan.add_argument("target", type=Path)
    plan.add_argument("--out", type=Path, required=True)
    _add_mapping_arguments(plan)
    plan.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        print(f"tasklift {__version__}")
        return 0
    if args.command is None:
        parser.print_usage(sys.stderr)
        return 2

    try:
        paths = parse_path_mappings(args.path_map)
        users = parse_user_mappings(args.user_map)
        if args.command == "audit":
            report = audit_target(args.target, path_mappings=paths, user_mappings=users)
        else:
            report = plan_target(
                args.target,
                args.out,
                path_mappings=paths,
                user_mappings=users,
            )
    except (MappingError, PlanOutputError, TaskXmlError) as error:
        print(error, file=sys.stderr)
        return 2

    print(render_json(report) if args.format == "json" else render_text(report), end="")
    if report.output is not None:
        print(f"written: {report.output}")
    return 1 if report.has_errors else 0


def _add_mapping_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--path-map",
        action="append",
        default=[],
        metavar="SOURCE=TARGET",
        help="explicit absolute Windows path prefix mapping; repeatable",
    )
    parser.add_argument(
        "--user-map",
        action="append",
        default=[],
        metavar="SOURCE=TARGET",
        help="exact Task Scheduler UserId mapping; repeatable",
    )
