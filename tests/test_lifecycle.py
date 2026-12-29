"""Loopback regression tests with no persistent chat data."""
import asyncio
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import AsyncMock, Mock

import pytest
import pytest_asyncio

from server.config import ServerConfig
from server.protocol import Connection
from server.tcp_server import ChatServer

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def live_server(tmp_path):
    server = ChatServer(ServerConfig(
        host="127.0.0.1", tcp_port=0, db_path=str(tmp_path / "chat.db"),
        file_storage_dir=str(tmp_path / "files"), ai_api_key="",
    ))
    task = asyncio.create_task(server.start())
    try:
        async with asyncio.timeout(10):
            while not server._server or not server._server.is_serving():
                if task.done():
                    await task
                await asyncio.sleep(0.01)
        yield server, server._server.sockets[0].getsockname()[1]
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        server.heartbeat.stop()


@pytest.mark.parametrize("peer", ["none", "client", "server"])
async def test_shutdown(live_server, peer):
    server, port = live_server
    if peer != "none":
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        async with asyncio.timeout(3):
            while not server.conn_manager.active_count:
                await asyncio.sleep(0.01)
        if peer == "client":
            writer.close()
            await writer.wait_closed()
            async with asyncio.timeout(3):
                while server.conn_manager.active_count:
                    await asyncio.sleep(0.01)
    try:
        await asyncio.wait_for(server.stop(), 3)
        assert not server.conn_manager.active_count
        assert not server._server.is_serving()
        assert not server._clients
        if peer == "server":
            assert await asyncio.wait_for(reader.read(), 2) == b""
    finally:
        if peer != "none":
            writer.close()
            await writer.wait_closed()


@pytest.mark.parametrize("error", [None, OSError()])
async def test_read_end_still_closes_writer_once(error):
    reader = Mock(read=AsyncMock(return_value=b"", side_effect=error))
    writer = Mock(wait_closed=AsyncMock())
    conn = Connection(reader, writer)
    assert await conn.read_message() is None
    conn.close()
    conn.close()
    await conn.wait_closed()
    writer.close.assert_called_once()
    writer.wait_closed.assert_awaited_once()


async def test_integration_and_stop(live_server):
    server, port = live_server
    script = Path(__file__).with_name("run_integration_tests.py")
    result = await asyncio.to_thread(
        subprocess.run, [sys.executable, str(script)],
        env=dict(os.environ, IM_TEST_PORT=str(port)), capture_output=True,
        timeout=60, text=True, encoding="utf-8",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "11/11 all passed" in result.stdout
    await asyncio.wait_for(server.stop(), 5)
    assert not server.conn_manager.active_count
