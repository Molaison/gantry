"""Public console entry point."""
import argparse
import csv
import json
import shlex
import sys
from pathlib import Path

from . import adapter, runner


def parser():
    cli = argparse.ArgumentParser(prog="gantry", description="Prepare and run a local structure prediction.")
    commands = cli.add_subparsers(dest="action", required=True)
    methods = commands.add_parser("methods", help="list the adapter or resolve an alias")
    methods.add_argument("method", nargs="?", default=adapter.METHOD)
    prepare = commands.add_parser("prepare", help="snapshot one protein FASTA")
    run = commands.add_parser("run", help="plan or execute a local CPU attempt")
    run.add_argument("method")
    for cmd in (prepare, run):
        cmd.add_argument("--input", type=Path, required=True,
                         help="FASTA file" if cmd is prepare else "prepared workspace")
        cmd.add_argument("--output", type=Path, required=True,
                         help="new workspace" if cmd is prepare else "run directory")
    run.add_argument("--dry-run", action="store_true", help="save the plan without launching a process")
    run.add_argument("--format", choices=["human", "json"], default="human")
    status = commands.add_parser("status", help="report the recorded task state")
    status.add_argument("output", type=Path)
    status.add_argument("--tasks", action="store_true", help="include command, attempts and errors")
    catalog = commands.add_parser("catalog", help="list delivered coordinate paths relative to the run")
    catalog.add_argument("output", type=Path)
    catalog.add_argument("--format", choices=["json", "tsv"], default="json")
    return cli


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    try:
        if args.action == "methods":
            print(adapter.resolve(args.method))
        elif args.action == "prepare":
            print("prepared:", runner.prepare(args.input, args.output))
        elif args.action == "run":
            plan = runner.run(args.method, args.input, args.output, args.dry_run)
            if args.format == "json":
                print(json.dumps(plan, indent=2))
            else:
                verb = "preview" if args.dry_run else "succeeded"
                print(f"{verb}: {plan['task']} ({plan['method']}, local CPU)")
                print(shlex.join(plan["argv"]))
        elif args.action == "status":
            print(json.dumps(runner.status(args.output, args.tasks), indent=2))
        else:
            rows = runner.catalog(args.output)
            if args.format == "json":
                print(json.dumps(rows, indent=2))
            else:
                writer = csv.DictWriter(sys.stdout, ("task", "method", "path"),
                                        delimiter="\t", lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
    except (OSError, ValueError) as exc:
        cli.exit(1, f"gantry: {exc}\n")
    return 0
