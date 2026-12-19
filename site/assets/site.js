// SPDX-License-Identifier: MIT OR Apache-2.0
'use strict';

const $ = (selector) => document.querySelector(selector);
const zh = document.documentElement.lang === 'zh-CN';
const t = (en, cn) => (zh ? cn : en);

function choose(group, callback) {
  const buttons = group.querySelectorAll('button');
  for (const button of buttons) {
    button.addEventListener('click', () => {
      for (const item of buttons) item.setAttribute('aria-pressed', item === button);
      callback(button.dataset);
    });
  }
}

function navigation() {
  const menu = $('#menu');
  const close = () => menu.setAttribute('aria-expanded', 'false');
  menu.addEventListener('click', () => {
    menu.setAttribute('aria-expanded', menu.getAttribute('aria-expanded') !== 'true');
  });
  document.addEventListener('click', (event) => {
    if (!menu.contains(event.target)) close();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
      close();
      menu.focus();
    }
  });
  $('[data-language]').addEventListener('click', (event) => {
    event.currentTarget.hash = location.hash;
  });
}

function playground() {
  // A two-bit code describes membership in A (1), B (2), or both (3).
  const cells = [...document.querySelectorAll('[data-bit]')];
  let op = 'union';
  const operations = {
    union: ['A ∪ B', (n) => n !== 0],
    intersection: ['A ∩ B', (n) => n === 3],
    difference: ['A − B', (n) => n === 1],
  };
  const initial = [
    '00002200',
    '00022220',
    '01032222',
    '11133220',
    '01113320',
    '11111200',
    '01110010',
    '00100000',
  ]
    .join('')
    .split('')
    .map(Number);
  let state = initial;

  function paint() {
    let count = 0;
    const [symbol, selected] = operations[op];
    for (const cell of cells) {
      const n = state[Number(cell.dataset.bit)];
      const active = selected(n);
      cell.dataset.layer = String(active ? n : 0);
      cell.classList.toggle('dim', !active && n > 0);
      if (active) count++;
    }
    $('#count-a').textContent = state.filter((n) => n & 1).length;
    $('#count-b').textContent = state.filter((n) => n & 2).length;
    $('#members').textContent = '|' + symbol + '| = ' + count;
  }

  choose($('#operation'), (data) => {
    op = data.op;
    paint();
  });
  $('#shuffle').addEventListener('click', () => {
    // Shuffle both inputs independently, preserving their individual sizes.
    const bits = initial.map((x) => x & 1);
    const other = initial.map((x) => x & 2);
    for (const list of [bits, other]) {
      for (let i = list.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [list[i], list[j]] = [list[j], list[i]];
      }
    }
    state = bits.map((x, i) => x | other[i]);
    paint();
  });
  paint();
}

function containerDemo() {
  // Work with an entire 16-bit container. Display its first few values or bits.
  const start = [0, 2, 5, 7, ...Array.from({ length: 4092 }, (_, i) => 8 + i)];
  let array = Uint16Array.from(start);
  let words = null;

  function render() {
    const dense = words !== null;
    const lowBits = dense ? Number(words[0] & 255n) : 0;
    let size = 0;
    if (dense) {
      for (let bits of words) {
        while (bits) {
          bits &= bits - 1n;
          size++;
        }
      }
    } else {
      size = array.length;
    }
    $('.stays').hidden = !(dense ? lowBits & (1 << 5) : array.includes(5));
    const visible = dense
      ? Array.from({ length: 8 }, (_, i) => (lowBits >> i) & 1)
      : Array.from(array.slice(0, 7)).concat('…');
    $('#store-type').textContent = dense ? t('Dense bitmap', '稠密位图') : t('Sorted array', '有序数组');
    $('#cardinality').textContent = size.toLocaleString('en-US') + t(' members', ' 个成员');
    $('#layout').textContent = dense ? '1,024 × u64' : '4,096 × u16';
    $('#convert').textContent = dense ? t('−  Remove 3', '−  删除 3') : t('+  Insert 3', '+  插入 3');
    const cells = visible.map((value, index) => {
      const cell = document.createElement('span');
      const low = dense ? index : value;
      const label = document.createElement('small');
      label.textContent = dense ? String(index) : '';
      cell.append(label, String(value));
      if (low === 5) cell.className = 'kept';
      if (low === 3) cell.className = 'added';
      return cell;
    });
    $('#storage').replaceChildren(...cells);
  }

  $('#convert').addEventListener('click', () => {
    if (array) {
      words = new BigUint64Array(1024);
      for (const x of array) words[x >> 6] |= 1n << BigInt(x & 63);
      words[0] |= 1n << 3n;
      array = null;
    } else {
      words[0] &= ~(1n << 3n);
      const values = [];
      for (let i = 0; i < words.length; i++) {
        if (!words[i]) continue;
        for (let j = 0; j < 64; j++) {
          if ((words[i] >> BigInt(j)) & 1n) values.push(i * 64 + j);
        }
      }
      array = Uint16Array.from(values);
      words = null;
    }
    render();
  });
  render();
}

function benchmarks() {
  const samples = JSON.parse($('#samples').textContent);
  const workloads = {
    union: t('Elements in A or B, including shared members.', '并集包含 A 和 B 中出现过的所有元素。'),
    intersection: t('Only elements common to A and B.', '交集只保留 A 与 B 共有的元素。'),
    difference: t('Elements of A that are absent from B.', '差集保留 A 中有、B 中没有的元素。'),
    contains: t('100,000 lookups with a 50% hit rate.', '10 万次成员查询，命中率为 50%。'),
  };
  let dataset = 'sparse',
    op = 'difference';
  const time = (n) => n.toLocaleString('en-US', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  function update() {
    const v = samples[dataset][op];
    const max = Math.max(v.rattle, v.croaring, v['roaring-rs']);
    const ratio = v.baseline / v.rattle;
    const sparse = dataset === 'sparse';
    $('#dataset-info').textContent = sparse
      ? t('128 container pairs, 512 values per side, 50% overlap.', '128 对容器，每侧 512 个值，重叠 50%。')
      : t(
          'Census Income · 101,212 values in A, 72,028 in B.',
          'Census Income · A 有 101,212 个值，B 有 72,028 个值。',
        );
    for (const row of document.querySelectorAll('[data-driver]')) {
      const value = v[row.dataset.driver];
      row.querySelector('i').style.width = (100 * value) / max + '%';
      row.querySelector('b').textContent = time(value);
    }
    $('#ratio').textContent = ratio.toFixed(2) + '×';
    $('#baseline').textContent = time(v.baseline) + ' µs' + '  →  ' + time(v.rattle) + ' µs';
    const n = sparse ? '65,536' : '101,212';
    $('#workload-info').textContent =
      op === 'insert'
        ? t('Build A from ' + n + ' sorted values.', '从空集合开始，依次插入 ' + n + ' 个有序值。')
        : workloads[op];
  }
  choose($('#dataset'), (data) => {
    dataset = data.case;
    update();
  });
  choose($('#workload'), (data) => {
    op = data.op;
    update();
  });
  update();
}

function proof() {
  const a = 0b10110010,
    b = 0b00110101;
  const expected = a | b;
  function illustrate(op) {
    const result = op === 'or' ? expected : a & b;
    const rows = [
      ['a', a],
      ['b', b],
      [t('Required', '契约要求'), expected],
      [t('Result', '实际结果'), result],
    ];
    const display = $('#bit-check');
    display.replaceChildren();
    for (const [line, [label, value]] of rows.entries()) {
      const row = document.createElement('div');
      const title = document.createElement('span');
      title.textContent = label;
      row.append(title);
      for (let i = 7; i >= 0; i--) {
        const cell = document.createElement('b');
        cell.textContent = (value >> i) & 1;
        if (value & (1 << i)) cell.className = 'active';
        if (line === 3 && (expected ^ result) & (1 << i)) cell.className = 'missing';
        row.append(cell);
      }
      display.append(row);
    }
    const valid = result === expected;
    $('#verdict').classList.toggle('error', !valid);
    $('#verdict').textContent = valid
      ? t('✓  Union contract holds', '✓  满足并集契约')
      : t('×  Four members missing', '×  丢失了四个成员');
  }
  choose($('#operator'), (data) => illustrate(data.op));
  illustrate('or');
}

function setup() {
  $('#copy').addEventListener('click', async () => {
    const label = $('#copy span');
    try {
      await navigator.clipboard.writeText($('#commands').textContent);
      label.textContent = t('Copied', '已复制');
    } catch {
      const range = document.createRange();
      range.selectNodeContents($('#commands'));
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      label.textContent = t('Text selected', '已选中');
    }
    setTimeout(() => {
      label.textContent = t('Copy', '复制');
    }, 2200);
  });
}

function article() {
  const toc = [...document.querySelectorAll('aside nav a')];
  function scroll() {
    const length = document.documentElement.scrollHeight - innerHeight;
    $('#progress').style.transform = 'scaleX(' + (length > 0 ? scrollY / length : 0) + ')';
    const active = toc.filter((a) => $(a.hash).getBoundingClientRect().top < 150).pop();
    for (const link of toc) link.classList.toggle('current', link === active);
  }
  addEventListener('scroll', scroll, { passive: true });
  scroll();
}

navigation();
if ($('.playground')) {
  playground();
  containerDemo();
  benchmarks();
  proof();
  setup();
} else {
  article();
}
