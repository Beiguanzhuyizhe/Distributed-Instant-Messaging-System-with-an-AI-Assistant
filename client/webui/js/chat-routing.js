// Message identity, conversation routing and display labels.
(function () {
  'use strict';

  function makeChatKey(chatType, target) {
    if (chatType == null || target == null || target === '') return '';
    return String(chatType) + ':' + String(target);
  }

  function chatKeyForMessage(m, username) {
    if (!m) return '';
    if (m.chat_key) return String(m.chat_key);
    if (m.related_type && m.related_target != null && m.related_target !== '') {
      return makeChatKey(m.related_type, m.related_target);
    }
    if (m.type === 'system') {
      return '';
    }
    if (m.type === 'ai' && m.group_id != null && m.group_id !== '') {
      return makeChatKey('group', m.group_id);
    }
    if (m.type === 'group') {
      return makeChatKey('group', m.group_id || m.target_id);
    }
    if (m.type === 'ai') {
      return makeChatKey('ai', 'AI Assistant');
    }
    if (m.type === 'private') {
      if (m.target_id != null && m.target_id !== '') return makeChatKey('private', m.target_id);
      if (m.sender && m.sender !== username && m.from_id != null && m.from_id !== '') return makeChatKey('private', m.from_id);
      if (m.sender === username && m.receiver_id != null && m.receiver_id !== '') return makeChatKey('private', m.receiver_id);
      if (m.sender === username && m.to_id != null && m.to_id !== '') return makeChatKey('private', m.to_id);
      if (m.receiver && m.sender === username) return makeChatKey('private', m.receiver);
      if (m.sender && m.sender !== username) return makeChatKey('private', m.sender);
    }
    return '';
  }

  function messageBelongsToChat(m, ctx) {
    if (!m || !ctx || !ctx.chatType) return false;
    var chatType = ctx.chatType;
    var targetName = ctx.targetName;
    var targetId = ctx.targetId;
    var username = ctx.username;
    var keyTarget = chatType === 'private' ? targetId : chatType === 'ai' ? 'AI Assistant' : targetName;
    var currentKey = makeChatKey(chatType, keyTarget);
    var msgKey = chatKeyForMessage(m, username);

    if (chatType === 'ai') {
      return msgKey === makeChatKey('ai', 'AI Assistant');
    }

    if (!currentKey || !msgKey || msgKey !== currentKey) return false;

    if (chatType === 'private') {
      return m.type === 'private' || m.type === 'system' || m.type === 'ai';
    }

    if (chatType === 'group') {
      return m.type === 'group' || m.type === 'system' || m.type === 'ai';
    }

    return false;
  }

  function messageIdentity(m, username) {
    var key = chatKeyForMessage(m, username);
    var id = m.server_msg_id || m.msg_id || m.local_msg_id || m.event_id;
    if (key && id) return key + '|' + String(id);
    return '';
  }

  function newEventId(prefix) {
    return String(prefix || 'evt') + '-' + Date.now() + '-' + Math.random().toString(36).slice(2);
  }

  function isLocalMessage(m) {
    if (!m) return false;
    var localId = m.local_msg_id ? String(m.local_msg_id) : '';
    var serverId = m.server_msg_id ? String(m.server_msg_id) : '';
    var msgId = m.msg_id ? String(m.msg_id) : '';
    return m.status === 'pending' ||
      Boolean(localId && (!serverId || serverId === localId || msgId === localId));
  }

  function senderKeyForMessage(m, username) {
    if (!m) return '';
    if (m.from_id != null && m.from_id !== '') return 'id:' + String(m.from_id);
    if (m.sender === username) return 'self:' + String(username || '');
    if (m.sender) return 'name:' + String(m.sender);
    return '';
  }

  function timestampValue(m) {
    var value = Number(m && (m.sort_ts || m.timestamp || 0));
    return isFinite(value) ? value : 0;
  }

  function isLocalServerDuplicate(a, b, username) {
    var aLocal = isLocalMessage(a);
    var bLocal = isLocalMessage(b);
    if (aLocal === bLocal) return false;
    // Two tracked sends may legitimately repeat the same text.
    if (a.local_msg_id && b.local_msg_id && a.local_msg_id !== b.local_msg_id) return false;
    if (['rejected', 'unconfirmed'].includes((aLocal ? a : b).status)) return false;
    if (a.type !== b.type) return false;
    if (a.type === 'system' || b.type === 'system') return false;

    var keyA = chatKeyForMessage(a, username);
    var keyB = chatKeyForMessage(b, username);
    if (!keyA || keyA !== keyB) return false;

    if (String(a.content || '') !== String(b.content || '')) return false;

    var senderA = senderKeyForMessage(a, username);
    var senderB = senderKeyForMessage(b, username);
    if (senderA && senderB && senderA !== senderB) return false;

    var tsA = timestampValue(a);
    var tsB = timestampValue(b);
    if (tsA && tsB && Math.abs(tsA - tsB) > 8) return false;

    return true;
  }

  function messageEquivalent(a, b, username) {
    if (!a || !b) return false;
    if (messageIdentity(a, username) && messageIdentity(a, username) === messageIdentity(b, username)) {
      return true;
    }
    if (isLocalServerDuplicate(a, b, username)) {
      return true;
    }
    return false;
  }

  function preferMergedMessage(existing, incoming) {
    var merged = Object.assign({}, existing, incoming);
    if (existing.local_msg_id && !merged.local_msg_id) merged.local_msg_id = existing.local_msg_id;
    if (incoming.server_msg_id || (incoming.msg_id && !isLocalMessage(incoming))) {
      merged.server_msg_id = incoming.server_msg_id || incoming.msg_id;
      merged.msg_id = incoming.msg_id || incoming.server_msg_id;
      if (existing.local_msg_id) merged.local_msg_id = existing.local_msg_id;
      if (!incoming.status || incoming.status === 'pending') merged.status = 'sent';
    } else if (existing.server_msg_id) {
      merged.server_msg_id = existing.server_msg_id;
      merged.msg_id = existing.msg_id || existing.server_msg_id;
    }
    return merged;
  }

  function mergeMessages(prev, incoming, username) {
    var next = prev.slice();
    incoming.forEach(function (msg) {
      var idx = -1;
      for (var i = 0; i < next.length; i++) {
        if (messageEquivalent(next[i], msg, username)) {
          idx = i;
          break;
        }
      }
      if (idx >= 0) {
        next[idx] = preferMergedMessage(next[idx], msg);
      } else {
        next.push(msg);
      }
    });
    return sortMessages(next);
  }

  function messageSortValue(m) {
    return Number(m.sort_ts || m.timestamp || 0);
  }

  function sortMessages(messages) {
    return messages.slice().sort(function (a, b) {
      return messageSortValue(a) - messageSortValue(b);
    });
  }

  function buildAiDirectContext(messages, username) {
    return (messages || []).filter(function (m) {
      return m.type !== 'system' && messageBelongsToChat(m, {
        chatType: 'ai',
        targetName: 'AI Assistant',
        targetId: -1,
        username: username,
      });
    }).slice(-10).map(function (m) {
      return { sender: m.sender, content: m.content };
    });
  }

  function formatGroupTitle(groupId, groupName) {
    var gid = String(groupId || '').trim();
    var name = String(groupName || '').trim();
    return name || ('Group #' + gid);
  }

  function avatarNameForChat(chatType, targetName, groupName) {
    if (chatType === 'ai') return 'AI';
    if (chatType === 'group') return formatGroupTitle(targetName, groupName);
    return targetName;
  }

  function connectionStatusText(connected) {
    return connected ? 'Online' : 'Offline';
  }

  function connectionStatusClass(connected) {
    return 'status-dot ' + (connected ? 'online' : 'offline');
  }

  function connectionStatusTextClass(connected) {
    return 'status-text ' + (connected ? 'online' : 'offline');
  }

  window.App = window.App || {};
  window.App.chatRouting = {
    makeChatKey, chatKeyForMessage, messageBelongsToChat, messageEquivalent,
    mergeMessages, sortMessages, buildAiDirectContext, newEventId,
    formatGroupTitle, avatarNameForChat, connectionStatusText,
    connectionStatusClass, connectionStatusTextClass,
  };
  window.App.__chatRouting = window.App.chatRouting;
})();
