'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../ui/app.js'), 'utf8');

async function test(backend) {
  const container = {textContent: 'loading'};
  let renders = 0;
  let tree;
  const events = {};
  const kit = {
    h: (...args) => args, Button: 'button',
    mount: () => {container.textContent = ''; return {render: value => {renders++; tree = value;}, unmount() {}};}
  };
  vm.runInNewContext(source, {
    document: {getElementById: () => container},
    astra: {loadUi: async () => kit, callBackend: backend},
    addEventListener: (name, handler) => {events[name] = handler;},
    setTimeout: () => 1, clearTimeout() {}, Date, Promise
  });
  await new Promise(resolve => setImmediate(resolve));
  assert.ok(renders >= 1, 'UI must render before the backend replies');
  assert.match(JSON.stringify(tree), /Здоров, я Кот/);
  assert.match(JSON.stringify(tree), /Неофициальная адаптация BatteryHub/);
  const aboutLinks = [];
  function collectLinks(node) {
    if (!Array.isArray(node)) return;
    if (node[0] === 'a' && node[1]?.className === 'about-link') aboutLinks.push(node[1]);
    for (const child of node) collectLinks(child);
  }
  collectLinks(tree);
  assert.deepEqual(aboutLinks.map(link => link.href), [
    'https://github.com/ferloom/Wireless-Device-Battery-Monitor',
    'https://github.com/ferloom', 'https://t.me/super_ded_kot']);
  for (const link of aboutLinks) {
    assert.equal(link.target, '_blank');
    assert.equal(link.rel, 'noopener noreferrer');
  }
  if (tree && JSON.stringify(tree).includes('X23 Pro')) {
    assert.match(JSON.stringify(tree), /30%/);
    assert.match(JSON.stringify(tree), /История заряда/);
    assert.match(JSON.stringify(tree), /состояние зарядки не сообщается/);
  }
  events.error({message: 'visible failure'});
  assert.match(container.textContent, /visible failure/);
}
async function widgetTest() {
  const container = {textContent: ''};
  const events = {};
  let change, tree, calls = 0, surfaces = 0, cleaned = false;
  const tasks = new Map();
  let nextId = 0;
  const kit = {h: (...args) => args, Button: 'button',
    mount: () => ({render: value => {tree = value;}, unmount() {cleaned = true;}})};
  vm.runInNewContext(source, {
    document: {getElementById: () => container, documentElement: {dataset: {widget: 'true'}}},
    astra: {loadUi: async () => kit,
      callBackend: async method => {
        assert.equal(method, 'widget_snapshot'); calls++;
        return {devices: [{id: 'x', name: 'Mouse live', kind: 'mouse', battery: 0, connected: true},
          {id: 'y', name: 'Headset live', kind: 'headset', battery: 70, connected: true}],
          warnings: [], statusError: '', at: Date.now()/1000};
      },
      widget: {getContext: async () => ({active: false, preview: true, formatId: 'compact', config: {}}),
        onContextChange: handler => {change = handler; return () => {change = null;};},
        openSurface: async name => {assert.equal(name, 'details'); surfaces++;}}},
    addEventListener: (name, handler) => {events[name] = handler;},
    setTimeout: fn => {tasks.set(++nextId, fn); return nextId;},
    clearTimeout: id => tasks.delete(id), Date, Promise
  });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls, 0, 'preview must not query backend');
  assert.match(JSON.stringify(tree), /Пример отображения/);
  change({active: true, preview: false, formatId: 'list', config: {kind: 'mouse'}});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls, 1);
  assert.match(JSON.stringify(tree), /Mouse live/);
  assert.match(JSON.stringify(tree), /0%/);
  assert.doesNotMatch(JSON.stringify(tree), /Headset live|пример/);
  function findButton(node) {
    if (!Array.isArray(node)) return;
    if (node[0] === 'button' && node.includes('Подробнее')) return node;
    for (const child of node) { const found = findButton(child); if (found) return found; }
  }
  await findButton(tree)[1].onClick();
  assert.equal(surfaces, 1);
  change({active: false, preview: false, formatId: 'list', config: {}});
  assert.equal(calls, 1, 'inactive widget must not query backend');
  events.pagehide();
  assert.ok(cleaned);
  assert.equal(change, null);
}
async function positionTest() {
  let tree;
  const calls = [];
  const snapshot = {devices: [], warnings: [], at: Date.now()/1000,
    taskbar: {enabled: false, position: 1000}};
  vm.runInNewContext(source, {
    document: {getElementById: () => ({})},
    astra: {loadUi: async () => ({h: (...args) => args, Button: 'button',
      mount: () => ({render: value => {tree = value;}, unmount() {}})}),
      callBackend: async (method, params) => {
        calls.push([method, params]);
        if (method === 'set_taskbar_position') snapshot.taskbar.position = params.position;
        return snapshot;
      }},
    addEventListener() {}, setTimeout: () => 1, clearTimeout() {}, Date, Promise
  });
  await new Promise(resolve => setImmediate(resolve));
  function findRange(node) {
    if (!Array.isArray(node)) return;
    if (node[0] === 'input' && node[1]?.type === 'range') return node;
    for (const child of node) {const found = findRange(child); if (found) return found;}
  }
  assert.equal(findRange(tree)[1].max, 8000);
  assert.equal(findRange(tree)[1].value, 1000);
  await findRange(tree)[1].onChange({target: {value: '8000'}});
  assert.equal(calls.at(-1)[0], 'set_taskbar_position');
  assert.equal(calls.at(-1)[1].position, 8000);
  assert.match(JSON.stringify(tree), /8000 px/);
}
(async () => {
  await test(() => new Promise(() => {}));
  await test(async () => {throw new Error('backend unavailable');});
  await test(async () => ({devices: [{id: 'x', name: 'X23 Pro', battery: 30,
    connected: true, chargingKnown: null, history: {points: [[Date.now()/1000, 30, false, true]]}}],
    warnings: [], at: Date.now()/1000, statusError: ''}));
  await widgetTest();
  await positionTest();
  console.log('PASS: page render/errors; widget preview, activation, filters, zero, details and cleanup');
})().catch(error => {console.error(error); process.exitCode = 1;});