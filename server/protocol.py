"""Compatibility imports. The wire format lives in shared.protocol."""
if not __package__:
    # Legacy scripts sometimes add only client/ or server/ to sys.path.
    import sys
    from pathlib import Path

    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)

from shared.protocol import (
    MAGIC as MAGIC,
    VERSION as VERSION,
    HEADER_FORMAT as HEADER_FORMAT,
    HEADER_SIZE as HEADER_SIZE,
    MessageType as MessageType,
    ErrorCode as ErrorCode,
    SequenceGenerator as SequenceGenerator,
    encode_message as encode_message,
    decode_message as decode_message,
    decode_messages as decode_messages,
    MessageProtocol as MessageProtocol,
    Connection as Connection,
    make_login_payload as make_login_payload,
    make_register_payload as make_register_payload,
    make_private_msg_payload as make_private_msg_payload,
    make_group_msg_payload as make_group_msg_payload,
    make_error_payload as make_error_payload,
    make_p2p_hole_punch_payload as make_p2p_hole_punch_payload,
    make_ai_query_payload as make_ai_query_payload,
    make_ai_resp_payload as make_ai_resp_payload,
    make_content_warn_payload as make_content_warn_payload,
    make_file_init_payload as make_file_init_payload,
    make_file_data_payload as make_file_data_payload,
    make_file_ack_payload as make_file_ack_payload,
    make_recall_payload as make_recall_payload,
    _now as _now,
)
