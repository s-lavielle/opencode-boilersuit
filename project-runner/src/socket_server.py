import asyncio
from pathlib import Path
import sys


SOCKET_PATH = Path(
    sys.argv[1] if len(sys.argv) > 1 else "/tmp/opencode-project-runner.sock"
)
SERVER_PATH = Path(__file__).resolve().parent / "server.py"

# Interpréteur du serveur par connexion : le venv du runner (mode
# classique), sinon l'interpréteur courant (mode container : l'image
# d'outillage porte déjà la dépendance `mcp`).
VENV_PYTHON = Path(__file__).resolve().parent.parent / ".venv" / "bin" / "python"
PYTHON = str(VENV_PYTHON) if VENV_PYTHON.is_file() else sys.executable


async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    process = await asyncio.create_subprocess_exec(
        PYTHON,
        str(SERVER_PATH),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=None,
    )

    async def socket_to_process():
        while data := await reader.read(65536):
            process.stdin.write(data)
            await process.stdin.drain()

        if process.stdin:
            process.stdin.close()

    async def process_to_socket():
        while data := await process.stdout.read(65536):
            writer.write(data)
            await writer.drain()

        writer.close()
        await writer.wait_closed()

    await asyncio.gather(
        socket_to_process(),
        process_to_socket(),
    )

    await process.wait()


async def main():
    if SOCKET_PATH.exists():
        SOCKET_PATH.unlink()

    server = await asyncio.start_unix_server(
        handle_client,
        path=str(SOCKET_PATH),
    )

    print(f"Runner MCP socket : {SOCKET_PATH}", flush=True)

    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
