"""Pre-refactor wire bytes plus compatibility imports."""
import struct
from concurrent.futures import ThreadPoolExecutor

from client import protocol as client
from server import protocol as server
from shared import protocol


def test_imports_share_sequence_and_types(protocol_module):
    for mod in (client, server, protocol_module):
        assert mod.SequenceGenerator is protocol.SequenceGenerator
        assert mod.MessageType is protocol.MessageType
    with ThreadPoolExecutor(4) as pool:
        ids = list(pool.map(lambda mod: mod.SequenceGenerator.next(), [client, server] * 200))
    assert len(set(ids)) == 400


def test_v1_fragmented_and_coalesced_frames():
    body = '{"content":"你好"}'.encode()
    frame = struct.pack("!HBBII", 0xCAFE, 1, 5, 42, len(body)) + body
    empty = bytes.fromhex("cafe01060000002b000000027b7d")
    for sender, receiver in ((client, server), (server, client)):
        assert sender.encode_message(sender.MessageType.PRIVATE_MSG, {"content": "你好"}, 42) == frame
        assert sender.encode_message(sender.MessageType.GROUP_MSG, {}, 43) == empty
        stream = receiver.MessageProtocol()
        stream.feed(frame[:13])
        assert stream.next_message() is None
        stream.feed(frame[13:] + empty)
        assert list(stream.next_messages()) == [(5, 42, {"content": "你好"}), (6, 43, {})]
