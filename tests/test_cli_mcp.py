"""The command line and the MCP server expose the same operations."""

import json
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters

from scientific_plot_studio.cli import main
from scientific_plot_studio.mcp_server import build_server


def test_command_line_creates_and_exports(tmp_path, capsys):
    (tmp_path / "d.csv").write_text("x,y\n1,2\n2,3\n", encoding="utf-8")
    project, root = str(tmp_path / "f.splot.json"), ["--root", str(tmp_path)]
    assert main([*root, "create-project", project]) == 0
    assert main([*root, "add-data", project, str(tmp_path / "d.csv")]) == 0
    assert (
        main(
            [
                *root,
                "add-layer",
                project,
                "line",
                "--x",
                "x",
                "--y",
                "y",
                "--options",
                '{"color": "red"}',
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert main([*root, "describe-project", project]) == 0
    layer = json.loads(capsys.readouterr().out)["figure"]["panels"][0]["layers"][0]
    assert layer["color"] == "red"
    assert main([*root, "export-figure", project, str(tmp_path / "f.pdf")]) == 0
    assert main([*root, "export-figure", project, str(tmp_path / "f.pdf")]) == 1
    assert "já existe" in capsys.readouterr().err


async def session(server, root):
    async with Client(server) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
        assert {"inspect_csv", "add_layer", "preview_figure", "undo"} <= set(tools)
        assert tools["describe_project"].annotations.read_only_hint
        assert tools["remove_layer"].annotations.destructive_hint
        project = str(root / "m.splot.json")
        assert not (await client.call_tool("create_project", {"project": project})).is_error
        refused = await client.call_tool("create_project", {"project": project})
        assert refused.is_error and "já existe" in refused.content[0].text
        shown = await client.call_tool("preview_figure", {"project": project})
        assert shown.content[0].type == "image"


def test_mcp_tools(tmp_path):
    anyio.run(session, build_server([tmp_path]), tmp_path)


def test_mcp_over_stdio(tmp_path):
    arguments = ["-m", "scientific_plot_studio.mcp_server", "--root", str(tmp_path)]
    anyio.run(session, StdioServerParameters(command=sys.executable, args=arguments), tmp_path)


def test_the_server_refuses_to_start_without_an_allowed_folder(capsys):
    from scientific_plot_studio import mcp_server

    with pytest.raises(SystemExit):
        mcp_server.main([])
    assert "--root" in capsys.readouterr().err
