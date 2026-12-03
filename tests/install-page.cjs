const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const test = require('node:test');

const page = readFileSync(join(__dirname, '..', 'START-HERE.html'), 'utf8');
const script = page.match(/<script>([\s\S]*?)<\/script>/)[1];

function installButton(location) {
  const button = { hidden: true };
  vm.runInNewContext(script, {
    URL, location: new URL(location),
    document: { getElementById(id) { assert.equal(id, 'install'); return button; } },
  });
  return button;
}

const paths = [
  ['file:///Users/Jean%20Lee/moct/START-HERE.html', '/Users/Jean Lee/moct/.agents/plugins/marketplace.json'],
  ['file:///C:/Users/%D0%AF%20Li/moct/START-HERE.html', 'C:\\Users\\Я Li\\moct\\.agents\\plugins\\marketplace.json'],
  ['file://office/moct%20share/START-HERE.html', '\\\\office\\moct share\\.agents\\plugins\\marketplace.json'],
];
for (const [file, expected] of paths) {
  test(file, () => {
    const button = installButton(file);
    assert.equal(button.hidden, false);
    const link = new URL(button.href);
    assert.equal(link.protocol, 'codex:');
    assert.equal(link.host + link.pathname, 'plugins/moct');
    assert.equal(link.searchParams.get('marketplacePath'), expected);
  });
}
test('only an extracted local page can offer a local installation', () => {
  const button = installButton('https://example.com/START-HERE.html');
  assert.equal(button.hidden, true);
  assert.equal(button.href, undefined);
});
