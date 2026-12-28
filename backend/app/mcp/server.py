from mcp.server.fastmcp import FastMCP

from ..core.config import Settings
from .tools import register


def main():
    c = Settings()
    server = FastMCP("InstallJail")
    register(server, c)
    server.run(transport=c.mcp_transport)


if __name__ == "__main__":
    main()
