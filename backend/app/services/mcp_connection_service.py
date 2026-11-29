
import sys
from pathlib import Path

from mcp.client.stdio import StdioServerParameters


BACKEND_DIR = Path(__file__).resolve().parents[2]


def get_mcp_server_parameters() -> StdioServerParameters:

    return StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "app.mcp.server",
        ],
        cwd=str(BACKEND_DIR),
    )
