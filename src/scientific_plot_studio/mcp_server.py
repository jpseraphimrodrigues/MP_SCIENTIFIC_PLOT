"""MCP server over stdio: agents create and edit project files through `service.Workspace`."""

import argparse
import functools
import json
import logging
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver import Image
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .cli import COMMANDS
from .service import ServiceError, Workspace

READ_ONLY = ("catalog", "inspect_csv", "describe_project")
DESTRUCTIVE = ("create_project", "remove_layer", "remove_transform", "export_figure")
INSTRUCTIONS = """Scientific Plot Studio: figuras científicas a partir de CSV.
Fluxo: inspect_csv, create_project, add_data, add_layer, configure_panel, preview_figure,
export_figure. Consulte catalog para os tipos e opções. Cada alteração já é salva no projeto
.splot.json; undo a desfaz. Painéis chamam-se p1, p2... Não peça linhas de dados (sample_rows)
sem necessidade: podem ser dados privados do usuário."""


def _explained(operation: Callable) -> Callable:
    """The SDK hides the text of any other exception, and the agent needs to know why."""

    @functools.wraps(operation)
    def call(*args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except ServiceError as error:
            raise ToolError(str(error)) from error

    return call


def build_server(roots: Iterable[str | Path]) -> MCPServer:
    workspace = Workspace(roots)
    folders = ", ".join(str(root) for root in workspace.roots)
    server = MCPServer(
        "scientific-plot-studio",
        instructions=f"{INSTRUCTIONS}\nPastas autorizadas: {folders}",
        log_level="WARNING",
    )
    for name in COMMANDS:
        server.add_tool(
            _explained(getattr(workspace, name)),
            name=name,
            annotations=ToolAnnotations(
                read_only_hint=name in READ_ONLY,
                destructive_hint=name in DESTRUCTIVE,
                open_world_hint=False,
            ),
        )

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def preview_figure(project: str) -> Image:
        """Render the figure as an image, to check the result."""
        return Image(data=_explained(workspace.preview)(project), format="png")

    @server.resource("splot://catalog")
    def catalog_resource() -> str:
        """Layer kinds, transformations and options with their defaults."""
        return json.dumps(workspace.catalog(), ensure_ascii=False)

    return server


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="scientific-plot-studio-mcp")
    parser.add_argument(
        "--root", action="append", required=True, help="pasta autorizada (pode repetir)"
    )
    values = parser.parse_args(arguments)
    logging.basicConfig(stream=sys.stderr)  # stdout belongs to the protocol
    build_server(values.root).run("stdio")


if __name__ == "__main__":
    main()
