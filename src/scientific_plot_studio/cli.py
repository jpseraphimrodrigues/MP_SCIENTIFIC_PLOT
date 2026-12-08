"""Command line over the same operations as the MCP server: one command per operation."""

import argparse
import inspect
import json
import sys

from .service import ServiceError, Workspace

COMMANDS = (
    "catalog",
    "inspect_csv",
    "describe_project",
    "create_project",
    "add_data",
    "add_layer",
    "update_layer",
    "remove_layer",
    "configure_panel",
    "configure_figure",
    "add_transform",
    "remove_transform",
    "export_figure",
    "undo",
    "redo",
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scientific-plot-studio-cli",
        description="Cria e edita projetos .splot.json sem abrir a janela.",
    )
    parser.add_argument(
        "--root", action="append", help="pasta autorizada (pode repetir; padrão: a atual)"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in COMMANDS:
        method = getattr(Workspace, name)
        summary = (method.__doc__ or "").strip().splitlines()[0]
        command = commands.add_parser(name.replace("_", "-"), help=summary, description=summary)
        command.set_defaults(operation=name)
        for parameter in list(inspect.signature(method).parameters.values())[1:]:
            flag = "--" + parameter.name.replace("_", "-")
            required = parameter.default is inspect.Parameter.empty
            options: dict = {}
            if parameter.annotation in (dict, dict | None):
                options = {"type": json.loads, "metavar": "JSON"}
            elif parameter.annotation is int:
                options = {"type": int}
            if parameter.annotation is bool:
                command.add_argument(flag, action="store_true")
            elif required:
                command.add_argument(parameter.name, **options)
            else:
                command.add_argument(flag, default=parameter.default, **options)
    return parser


def main(arguments: list[str] | None = None) -> int:
    values = vars(_parser().parse_args(arguments))
    values.pop("command")
    operation = values.pop("operation")
    try:
        workspace = Workspace(values.pop("root") or ["."])
        result = getattr(workspace, operation)(**values)
    except ServiceError as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
