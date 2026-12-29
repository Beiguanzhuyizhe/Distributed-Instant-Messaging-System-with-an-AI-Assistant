"""Recording controls stay separate from normal client startup."""
import json
from unittest.mock import Mock

import pytest

from client.demo import DemoController
from client.gui import ChatGUI


@pytest.mark.parametrize("role", ["alice", "bob", "carol"])
def test_recording_markers_and_role(tmp_path, role):
    bridge = Mock()
    control = DemoController(
        bridge, demo_role=role, demo_suffix="qa", demo_password="local", demo_user=None,
        demo_delay=1, demo_start_signal=None, demo_control_file=None,
        demo_ack_dir=tmp_path,
    )
    control._demo_sleep = Mock()
    control._demo_register_login = Mock()
    worker = Mock()
    setattr(control, "_demo_" + role, worker)
    control._demo_worker()
    worker.assert_called_once()
    assert control.demo_user == f"demo_{role}_qa"
    marker = tmp_path / f"state-{role}-script_done.json"
    assert json.loads(marker.read_text("utf-8"))["role"] == role


def test_window_wires_optional_demo(tmp_path, monkeypatch):
    import client.gui as gui
    monkeypatch.setattr(gui, "__file__", str(tmp_path / "gui.py"))
    monkeypatch.setattr(gui, "MessageStore", Mock)
    monkeypatch.setattr(gui, "P2PClient", Mock)
    monkeypatch.setattr(gui, "ChatConnection", Mock)
    monkeypatch.setattr(gui, "webview", Mock())
    normal = ChatGUI()
    normal.run()
    assert normal.demo is None
    gui.webview.start.assert_called_once_with(None, debug=False)
    recording = ChatGUI(demo_role="alice")
    recording.run()
    gui.webview.start.assert_called_with(recording.demo.start, debug=False)
