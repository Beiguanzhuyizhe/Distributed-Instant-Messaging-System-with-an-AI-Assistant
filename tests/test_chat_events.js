// Mount the real event subscription without a browser.
const assert = require('node:assert/strict');
const vm = require('node:vm');

const listeners = new Map();
const effects = [];
const states = [];
const React = {
  createElement: () => null,
  useState(initial) {
    const index = states.push(initial) - 1;
    return [initial, update => {
      states[index] = typeof update === 'function' ? update(states[index]) : update;
    }];
  },
  useEffect: effect => effects.push(effect),
  useRef: current => ({current}),
  useMemo: fn => fn(),
  useCallback: fn => fn,
};
const window = {App: {}, Bridge: {
  on(name, fn) {
    assert(!listeners.has(name), name);
    listeners.set(name, fn);
    return () => listeners.delete(name);
  },
}};
const context = vm.createContext({React, window, console});
require('./load_chat')(context);
window.App.ChatLayout({username: 'alice'});
const subscribe = effects.find(fn => fn.toString().includes("'new_message'"));
const cleanup = subscribe();
const receive = id => listeners.get('new_message')({
  type: 'private', from_id: 2, sender: 'bob', target_id: 2,
  chat_key: 'private:2', content: 'hello', msg_id: id, timestamp: 1700000000,
});
receive('id-1');
assert.equal(states[0].messages.length, 1);
assert.equal(states[0].unreadCounts['private:2'], 1);
receive('id-1');
assert.equal(states[0].unreadCounts['private:2'], 1);
receive('id-2');
assert.equal(states[0].unreadCounts['private:2'], 2);
assert.equal(states[0].messages.length, 2);
const {reduce} = window.App.chatState;
const ctx = {username: 'alice', chatType: 'private', targetId: 2, targetName: 'bob'};
let view = reduce(states[0], 'select', 'private:2');
const incoming = {...view.messages[0], server_msg_id: undefined, msg_id: 'id-3'};
view = reduce(view, 'new_message', incoming, ctx);
view = reduce(view, 'history', {chat_key: 'private:2', messages: [incoming]}, ctx);
assert.equal(view.messages.length, 3);
assert.equal(view.unreadCounts['private:2'], undefined);
view = reduce(view, 'new_message', {...incoming, sender: 'alice', from_id: 1,
  msg_id: 'local', local_msg_id: 'local', status: 'pending'}, {username: 'alice'});
view = reduce(view, 'message_acked', {msg_id: 'confirmed', local_msg_id: 'local'}, ctx);
view = reduce(view, 'message_recalled', {msg_id: 'confirmed'}, ctx);
assert(view.messages.find(m => m.msg_id === 'confirmed').is_recalled);
assert.equal(view.unreadCounts['private:2'], undefined);
view = reduce(view, 'leave', 'private:2');
assert.equal(view.lastMsgTimes['private:2'], undefined);
listeners.get('file_incoming')({filename: 'test.txt', from_id: 3});
listeners.get('file_download_result')({filename: 'test.txt', success: true, related_type: 'group', related_target: '9'});
assert.equal(states[0].messages.at(-2).chat_key, 'private:3');
assert.equal(states[0].messages.at(-1).chat_key, 'group:9');
cleanup();
assert.equal(listeners.size, 0);
subscribe()();
assert.equal(listeners.size, 0);
