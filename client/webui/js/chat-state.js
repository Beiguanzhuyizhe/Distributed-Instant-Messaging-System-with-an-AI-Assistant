// All updates for a single event are computed from the same snapshot.
(function () {
  'use strict';
  const {makeChatKey, chatKeyForMessage, messageBelongsToChat, messageEquivalent,
    mergeMessages, sortMessages} = window.App.chatRouting;

  function initial() {
    return {messages: [], unreadCounts: {}, lastMsgTimes: {}};
  }

  function receive(state, data, ctx, now) {
    const messages = mergeMessages(state.messages, [data], ctx.username);
    const key = chatKeyForMessage(data, ctx.username);
    const next = {...state, messages};
    // A single incoming event adds at most one row. Replays may update
    // metadata, but they must not increment unread or reorder the sidebar.
    if (key && messages.length > state.messages.length) {
      next.lastMsgTimes = {...state.lastMsgTimes, [key]: data.timestamp || now};
      if (data.sender !== ctx.username && !messageBelongsToChat(data, ctx)) {
        next.unreadCounts = {...state.unreadCounts, [key]: (state.unreadCounts[key] || 0) + 1};
      }
    }
    return next;
  }

  function history(prev, data, ctx) {
    const {username, targetName: currentTarget} = ctx;
    if (!data.messages) return prev;
    var historyKey = data.chat_key || (
      data.type === 'group'
        ? makeChatKey('group', data.target_id != null ? data.target_id : currentTarget)
        : makeChatKey('private', data.target_id)
    );
    var incoming = data.messages.map(function (hm) {
      if (!hm.chat_key && historyKey) {
        return Object.assign({}, hm, { chat_key: historyKey });
      }
      return hm;
    });
    var kept = prev.filter(function (m) {
      var key = chatKeyForMessage(m, username);
      if (historyKey && key !== historyKey) return true;
      return !incoming.some(function (hm) { return messageEquivalent(m, hm, username); });
    });
    return sortMessages(kept.concat(incoming));
  }

  function recall(prev, data) {
    return prev.map(function (m) {
      if (m.msg_id === data.msg_id || m.local_msg_id === data.msg_id || m.server_msg_id === data.msg_id) {
        return Object.assign({}, m, { is_recalled: true, content: '[Message recalled]' });
      }
      return m;
    });
  }

  function acknowledge(prev, data, username) {
    var updated = prev.map(function (m) {
      if ((data.local_msg_id && m.local_msg_id === data.local_msg_id) || (data.msg_id && m.msg_id === data.msg_id)) {
        var hasServerId = data.msg_id && data.msg_id !== data.local_msg_id;
        var status = data.status || (hasServerId ? 'sent' : (m.status || 'sent'));
        var next = Object.assign({}, m, {
          status: status,
          timestamp: data.timestamp || m.timestamp
        });
        if (data.msg_id && data.msg_id !== data.local_msg_id) {
          next.msg_id = data.msg_id;
          next.server_msg_id = data.msg_id;
        }
        if (data.error) next.error = data.error;
        return next;
      }
      return m;
    });
    return mergeMessages([], updated, username);
  }

  function clear(state, key, forget) {
    const unreadCounts = {...state.unreadCounts};
    delete unreadCounts[key];
    if (!forget) return {...state, unreadCounts};
    const lastMsgTimes = {...state.lastMsgTimes};
    delete lastMsgTimes[key];
    return {...state, unreadCounts, lastMsgTimes};
  }

  function reduce(state, type, data, ctx, now) {
    switch (type) {
      case 'new_message': return receive(state, data, ctx, now);
      case 'history': return {...state, messages: history(state.messages, data, ctx)};
      case 'message_recalled': return {...state, messages: recall(state.messages, data)};
      case 'message_acked': return {...state, messages: acknowledge(state.messages, data, ctx.username)};
      case 'select': return clear(state, data, false);
      case 'leave': return clear(state, data, true);
      default: return state;
    }
  }

  window.App.chatState = {initial, reduce};
})();
