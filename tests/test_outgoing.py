"""Exercise both adapters through their actual callback registration."""
from unittest.mock import Mock

import pytest

from client.cli import ChatCLI
from client.message_handler import MessageHandler
from client.message_store import MessageStore
from client.web_bridge import WebBridge


@pytest.fixture(params=["cli", "web"])
def adapter(request, tmp_path, monkeypatch):
    conn = Mock(is_connected=True)
    store = MessageStore(str(tmp_path))
    if request.param == "cli":
        import client.cli as cli
        monkeypatch.setattr(cli, "ChatConnection", lambda: conn)
        monkeypatch.setattr(cli, "MessageStore", lambda: store)
        monkeypatch.setattr(cli, "P2PClient", Mock)
        monkeypatch.setattr(ChatCLI, "_new_prompt_session", staticmethod(Mock))
        monkeypatch.setattr(cli, "__file__", str(tmp_path / "cli.py"))
        app = ChatCLI()
        app._print = Mock()
    else:
        app = WebBridge(conn, MessageHandler(conn), store, Mock(), str(tmp_path))
        app._push = Mock()
    app._username, app._user_id = "alice", 1
    app._online_users = {"bob": 2}
    app._groups = {"9": "study"}
    return app


def send(app, group=False):
    if isinstance(app, ChatCLI):
        return app._send_group(9, "hello") if group else app._send_private("bob", "hello")
    return app.send_group_msg(9, "hello") if group else app.send_private_msg(2, "hello")


def ack(app, call, server_id="uuid-1"):
    app.handler._dispatch(call.args[0], call.kwargs["seq"], {
        "_ack": True, "msg_id": server_id, "timestamp": 100,
        "status": "sent" if server_id else "rejected",
    })


@pytest.mark.parametrize("group", [True, False])
def test_round_trip(adapter, group):
    send(adapter, group)
    call = adapter.conn.send_message.call_args
    assert adapter._messages[0]["chat_key"] == ("group:9" if group else "private:2")
    ack(adapter, call)
    ack(adapter, call, "duplicate")
    assert adapter._messages[0]["msg_id"] == "uuid-1"
    assert adapter.store.get_messages("alice")[0]["msg_id"] == "uuid-1"
    assert not adapter._outgoing.pending
