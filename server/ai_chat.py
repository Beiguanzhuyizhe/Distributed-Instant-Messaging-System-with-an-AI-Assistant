"""Validate AI requests and construct conversation context independently of TCP."""
from server import ai_service


class QueryError(ValueError):
    """An error message intended for the requesting client."""


def add_alias(aliases: set, value):
    """记录可能被模型误当前缀的群成员显示名。纯数字不作为别名，避免误删“1: ...”编号列表。"""
    if value is None:
        return
    alias = str(value).strip()
    if not alias or alias.isdigit():
        return
    aliases.add(alias)


def strip_speaker(reply: str, aliases: set) -> str:
    """群聊 AI 回复应直接显示内容；若模型模仿“用户名: 内容”格式，这里在广播前统一清理。"""
    if not isinstance(reply, str):
        return ""
    text = reply.strip()
    if not text or not aliases:
        return text

    # 最多连续清理三层前缀，覆盖 “Bob: Alice: ...” 这类模型复读格式，同时避免无限循环。
    for _ in range(3):
        matched = False
        for alias in sorted(aliases, key=len, reverse=True):
            if not alias:
                continue
            head = text[:len(alias)]
            if head.casefold() != alias.casefold():
                continue
            rest = text[len(alias):].lstrip()
            if rest.startswith(":") or rest.startswith("："):
                text = rest[1:].lstrip()
                matched = True
                break
        if not matched:
            break
    return text


def client_history(context):
    history = []
    for item in context[-10:]:
        if not isinstance(item, dict):
            continue
        role, content = item.get("role"), item.get("content")
        if role in {"user", "assistant"} and isinstance(content, str):
            history.append({"role": role, "content": content[:8000]})
    return history


class AIChat:
    def __init__(self, config, users, groups, messages):
        self.config = config
        self.users = users
        self.groups = groups
        self.messages = messages

    async def _group_id(self, raw, user_id):
        if raw in (None, "", 0, "0"):
            return None
        try:
            group_id = int(raw)
        except (ValueError, TypeError, OverflowError):
            raise QueryError("群组ID无效") from None
        if group_id <= 0:
            raise QueryError("群组ID无效")
        if not await self.groups.is_member(group_id, user_id):
            raise QueryError("不是群成员")
        return group_id

    async def _speakers(self, user_id, group_id):
        # 获取用户信息用于上下文
        user_info = await self.users.get_user_info(user_id)
        username = user_info.get("username", f"用户{user_id}") if user_info else f"用户{user_id}"

        speaker_aliases = set()
        add_alias(speaker_aliases, username)
        add_alias(speaker_aliases, f"User#{user_id}")
        add_alias(speaker_aliases, f"用户{user_id}")
        group_member_names = {}
        if group_id:
            try:
                members = await self.groups.get_group_members(group_id)
            except Exception:
                members = []
            for member in members:
                member_id = member.get("id") or member.get("user_id")
                member_name = member.get("username")
                if member_id is not None and member_name:
                    group_member_names[member_id] = member_name
                add_alias(speaker_aliases, member_name)
                if member_id is not None:
                    add_alias(speaker_aliases, f"User#{member_id}")
                    add_alias(speaker_aliases, f"用户{member_id}")
        return username, speaker_aliases, group_member_names

    async def _history(self, group_id, context, names):
        history = []
        if group_id:
            history.append({
                "role": "system",
                "content": (
                    "以下内容是群聊历史上下文，仅用于理解问题。请以 AI Assistant 身份直接回答，"
                    "不要在回复开头添加任何群成员姓名、User#编号或“姓名:”格式前缀。"
                ),
            })
        if context:
            history.extend(client_history(context))
        elif group_id:
            messages = await self.messages.get_group_history(group_id, limit=10)
            for message in messages:
                if message.get("recalled") == 1:
                    continue
                sender_id = message["sender_id"]
                name = names.get(sender_id)
                if not name:
                    info = await self.users.get_user_info(sender_id)
                    name = info.get("username", str(sender_id)) if info else str(sender_id)
                content = message.get("content", "")
                history.append({
                    "role": "user",
                    "content": f"群聊历史消息（发送者：{name}）：{content}"[:8000],
                })
        return history

    async def answer(self, user_id, payload):
        query = payload.get("query")
        if not isinstance(query, str) or not query.strip():
            raise QueryError("查询内容为空")
        query = query.strip()
        if len(query) > 8000:
            raise QueryError("查询内容过长")
        group_id = await self._group_id(payload.get("group_id"), user_id)
        context = payload.get("context")
        if context is not None and not isinstance(context, list):
            raise QueryError("上下文格式无效")

        ai = ai_service.get_ai_service(self.config)
        if not ai.available:
            raise QueryError("AI 服务未配置")
        username, aliases, names = await self._speakers(user_id, group_id)
        history = await self._history(group_id, context, names)
        reply = await ai.query_with_context(query, username=username, history=history)
        return query, group_id, strip_speaker(reply, aliases)
