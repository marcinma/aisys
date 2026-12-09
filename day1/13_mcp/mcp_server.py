"""MCP server that exposes ops_tools.py to an AI client (e.g. Claude Code).

Install:  pip install -r requirements.txt
Run:      started by the MCP client (see mcp.json.example), transport stdio.

Change tools take `execute: bool`. The default is False (dry-run).
The MCP client also asks the user before each tool call - keep that
confirmation ON for change tools.
"""
try:  # mcp SDK 2.x
    from mcp.server.mcpserver import MCPServer as Server
except ImportError:  # mcp SDK 1.x
    from mcp.server.fastmcp import FastMCP as Server
from mcp.types import ToolAnnotations

import ops_tools as ops

mcp = Server("ops-lab")
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False)
CHANGE = ToolAnnotations(readOnlyHint=False, destructiveHint=True)


@mcp.tool(annotations=READ)
def jboss_status(area: str = "server") -> dict:
    """READ-ONLY. Check a JBoss/WildFly area. area: server | deployments | datasource."""
    return ops.jboss_status(area)


@mcp.tool(annotations=READ)
def container_status(name: str) -> dict:
    """READ-ONLY. Docker container status, health and last 20 log lines."""
    return ops.container_status(name)


@mcp.tool(annotations=CHANGE)
def jboss_reload(execute: bool = False) -> dict:
    """CHANGE. Reload JBoss/WildFly. Default dry-run. Set execute=true ONLY after
    the user approved it in this conversation."""
    return ops.jboss_reload(execute)


@mcp.tool(annotations=CHANGE)
def container_restart(name: str, execute: bool = False) -> dict:
    """CHANGE. Restart an allowlisted container. Default dry-run. Set execute=true
    ONLY after the user approved it in this conversation."""
    return ops.container_restart(name, execute)


@mcp.tool()
def notify(subject: str, body: str) -> dict:
    """Send an e-mail notification. Subject must start with priority, e.g. [P3]."""
    return ops.notify(subject, body)


if __name__ == "__main__":
    mcp.run()
