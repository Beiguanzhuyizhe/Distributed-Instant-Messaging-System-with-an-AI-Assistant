"""Session-scoped state for outgoing private and group text messages."""
import logging
import threading
import time


def local_message(kind, sender_id, username, target_id, content, local_id, name):
    target = str(target_id)
    msg = {
        "type": kind, "from_id": sender_id, "sender": username or "You",
        "target_id": target if kind == "group" else target_id,
        "related_type": kind, "related_target": target, "chat_key": f"{kind}:{target}",
        "content": content, "timestamp": int(time.time()), "status": "pending",
        "local_msg_id": str(local_id), "msg_id": str(local_id),
    }
    if kind == "group":
        msg.update(group_id=target, group_name=name)
    else:
        msg.update(receiver_id=target_id, receiver=name)
    return msg


class OutgoingMessages:
    def __init__(self):
        self.pending = {}
        self.last_id = None
        self._lock = threading.Lock()

    def send(self, handler, kind, sender_id, username, target_id, content, name,
             save, show, on_ack, on_error):
        send = handler.send_group_msg if kind == "group" else handler.send_private_msg
        local_id, seq = handler.next_msg_id(), handler.next_msg_id()
        msg = local_message(kind, sender_id, username, target_id, content, local_id, name)
        # Publish the pending row before the socket can produce a reply.
        try:
            save(msg)
        except OSError:
            error = "Cannot save message locally. Message not sent."
            on_error(msg, error)
            return {"ok": False, "error": error}
        show(msg.copy())
        with self._lock:
            self.pending[seq] = msg
        try:
            result = send(sender_id, target_id, content, msg_id=local_id, seq=seq)
            sent = result["ok"]
        except (OSError, ValueError):
            sent = False
        if not sent:
            self._unconfirmed(seq, on_ack)
        if msg["status"] == "unconfirmed":
            return {"ok": False, "msg": msg, "error": "Delivery not confirmed"}
        return {"ok": True, "msg": msg}

    @staticmethod
    def _unconfirmed(seq, on_ack):
        on_ack(seq, {"status": "unconfirmed", "error": "Delivery not confirmed"})

    def disconnected(self, on_ack):
        with self._lock:
            outstanding = list(self.pending)
        for seq in outstanding:
            self._unconfirmed(seq, on_ack)

    def confirm(self, seq, payload, username, store):
        """Only the first terminal event owns persistence and notification."""
        server_id = str(payload.get("msg_id") or "")
        with self._lock:
            msg = self.pending.pop(seq, None)
            if msg is None:
                return None
            local_id = str(msg.get("local_msg_id", msg.get("msg_id", "")))
            msg["status"] = payload.get("status", "ack")
            if payload.get("timestamp"):
                msg["timestamp"] = payload["timestamp"]
            if server_id:
                msg.update(server_msg_id=server_id, msg_id=server_id)
                self.last_id = server_id

        try:
            if username and server_id:
                store.update_message_id(username, local_id, server_id,
                                        timestamp=msg.get("timestamp"), status=msg["status"])
            elif username:
                store.update_message_status(username, local_id, msg["status"])
        except OSError:
            # A local disk error must not suppress an actual server receipt.
            logging.exception("Unable to save receipt for %s", local_id)
        return msg
