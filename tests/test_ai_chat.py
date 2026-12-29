from unittest.mock import AsyncMock, Mock

import pytest

from server import ai_service
from server.ai_chat import AIChat, QueryError, client_history, strip_speaker


def test_context_limits_and_roles():
    raw = [{"role": "user", "content": str(i)} for i in range(11)]
    raw.extend([None, {"role": "system", "content": "skip"},
                {"role": "assistant", "content": "x" * 9000}])
    result = client_history(raw)
    assert result[0]["content"] == "4"
    assert len(result) == 8
    assert len(result[-1]["content"]) == 8000
    assert strip_speaker("Alice: Bob：1: hi", {"Alice", "Bob"}) == "1: hi"


@pytest.mark.asyncio
async def test_client_context_precedes_history(monkeypatch):
    service = Mock(available=True, query_with_context=AsyncMock(return_value="Alice: ok"))
    monkeypatch.setattr(ai_service, "get_ai_service", lambda _: service)
    users = Mock(get_user_info=AsyncMock(return_value={"username": "Alice"}))
    groups = Mock(is_member=AsyncMock(return_value=True),
                  get_group_members=AsyncMock(return_value=[]))
    history = Mock(get_group_history=AsyncMock(return_value=[{"recalled": 1}]))
    chat = AIChat(None, users, groups, history)
    payload = {"group_id": "9", "query": " hi ", "context": [{"role": "user", "content": "ctx"}]}
    assert await chat.answer(1, payload) == ("hi", 9, "ok")
    history.get_group_history.assert_not_called()
    assert service.query_with_context.call_args.kwargs["history"][1:] == payload["context"]
    payload["context"] = []
    await chat.answer(1, payload)
    history.get_group_history.assert_awaited_once_with(9, limit=10)
    assert len(service.query_with_context.call_args.kwargs["history"]) == 1
    groups.is_member.return_value = False
    with pytest.raises(QueryError, match="不是群成员"):
        await chat.answer(1, payload)
    assert service.query_with_context.await_count == 2
