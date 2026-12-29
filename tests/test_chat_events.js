// Mount the real event subscription without a browser.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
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
const js = path.join(__dirname, '../client/webui/js');
vm.runInContext(fs.readFileSync(path.join(js, 'chat.js'), 'utf8'), context);
window.App.ChatLayout({username: 'alice'});
const subscribe = effects.find(fn => fn.toString().includes("'new_message'"));
const cleanup = subscribe();
const receive = id => listeners.get('new_message')({
  type: 'private', from_id: 2, sender: 'bob', target_id: 2,
  chat_key: 'private:2', content: 'hello', msg_id: id, timestamp: 1700000000,
});
receive('id-1');
assert.equal(states[0].length, 1);
assert.equal(states[10]['private:2'], 1);
cleanup();
assert.equal(listeners.size, 0);
subscribe()();
assert.equal(listeners.size, 0);
