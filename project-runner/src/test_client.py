import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    server = StdioServerParameters(
        command=sys.executable,
        args=["src/server.py"],
    )

    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()

            print([tool.name for tool in tools.tools])

            result = await session.call_tool("run", {"command": "id && pwd", "project_dir": "/home/slavielle/workspace/selectour"})
            print(result.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
