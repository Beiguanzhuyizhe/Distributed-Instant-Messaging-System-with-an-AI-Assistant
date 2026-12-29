const fs = require('fs');
const path = require('path');
const vm = require('vm');

module.exports = function loadChat(context) {
  const root = path.join(__dirname, '../client/webui');
  const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
  for (const match of html.matchAll(/src="(js\x2fchat[\w-]*\.js)"/g)) {
    const file = match[1];
    vm.runInContext(fs.readFileSync(path.join(root, file), 'utf8'), context, {filename: file});
  }
};
