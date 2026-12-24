/* 页面本身：输入框、答案、图、追问、录好的考题。算数和读问题都在 engine.js 里。 */
(function () {
  'use strict';
  const config = JSON.parse(document.getElementById('config').textContent);
  const recorded = JSON.parse(document.getElementById('recorded').textContent);
  const engine = window.AskEngine(config);
  let cube = null;
  let lang = 'zh';
  let last = null; // 上一次的问题和结果，换语言时重画

  const T = {
    zh: {
      title: '用一句话查物流数据',
      subtitle: '巴西一个电商平台 2016 到 2018 年的 99,441 个真实订单。不用联网，数在你的浏览器里算。',
      askTitle: '想知道什么？', askButton: '查',
      askNote: '这里能随便问，跑的是「关键词规则」：靠一份词典认字，认得的说法有限。大模型的回答是录好的，在页面下方。',
      examples: ['2018 年 5 月圣保罗的准时率', '2018 年上半年哪个州送得最慢', '5 月的准时率怎么样', '2017 年每个月的订单数',
        '圣保罗和里约 2018 年上半年每个月的平均送达天数', '2018 年上半年各类商品的差评率', '2017 年 5 月和 2018 年 5 月的单均运费', '圣保罗的利润是多少'],
      read: { metrics: '指标', by: '分组', place: '地方', category: '商品', time: '时间', rank: '排名' },
      whole: '全国', all: '不限', none: '不分组', top: (n, w) => `${w}的 ${n} 个`,
      detail: '看数字', definition: '口径', formula: '算法', owner: (m) => `来源：${m.source.map((s) => ({ orders: '订单表', order_items: '商品明细表', order_reviews: '评价表' }[s])).join('、')}。负责人：${m.owner}。`, sql: '看 SQL', sql2: '对照数用的 SQL', copy: '复制', copied: '已复制',
      askHead: '还差一样没说清，选一个：', askWhich: { metric: '想看哪个数？', time: '哪段时间？', place: '哪个地方？', dim: '按什么来比？' },
      why: { relative: '数据是 2016 到 2018 年的，「最近、上个月」这类话对不上具体日子。', no_year: '只说了月份，没说哪一年。', season: '年底、旺季、节日这类说法没有统一的起止日期。', half_read: '有一部分时间词没读懂，怕算错范围。', none: '' },
      cannot: (what, instead) => `这里还做不到${what}。${instead}。`,
      noData: '这个库里没有', noDataPlain: '这个库里查不到这个问题。', near: '相近的有：', refuse: '这个不能查：', refuseNote: '这里只给汇总数字，不给单个买家或卖家的信息，也不能改数据。',
      empty: '这个范围里没有订单，算不出来。', outside: '数据只有 2016 年 9 月到 2018 年 10 月，你问的时间不在里面。',
      canAsk: '能查的有这些，点一个试试：', chartFirst: (n) => `图里只画订单最多的 ${n} 个，全部在「看数字」里。`, noChart: '这种分组不画图，请看数字。',
      loading: '正在读数据……', old: '这个浏览器太旧，解不开页面里的数据。请换新一点的 Chrome、Edge、Safari 或 Firefox。',
      first: '先看一个例子：', unread: (w) => `这几个字没读懂，也没有用上：${w.map((x) => `「${x}」`).join('、')}。`,
    },
    en: {
      title: 'Ask delivery data in one sentence',
      subtitle: '99,441 real orders from a Brazilian marketplace, 2016 to 2018. Works offline; the numbers are computed in your browser.',
      askTitle: 'What would you like to know?', askButton: 'Ask',
      askNote: 'You can ask anything here. This box runs the keyword rules: it reads with a dictionary, so it knows a limited set of phrases. The answers of the language model are recorded and shown further down.',
      examples: ['On-time rate in São Paulo in May 2018', 'Which state had the slowest delivery in the first half of 2018?', 'What was the on-time rate in May?', 'Orders per month in 2017',
        'Average delivery time in São Paulo and Rio de Janeiro by month, first half of 2018', 'Bad-review rate by product category in the first half of 2018', 'Freight per order in May 2017 and May 2018', 'What was the profit in São Paulo?'],
      read: { metrics: 'Metric', by: 'Split by', place: 'Place', category: 'Products', time: 'Period', rank: 'Ranking' },
      whole: 'all of Brazil', all: 'all', none: 'no split', top: (n, w) => `${n} ${w}`,
      detail: 'Show the figures', definition: 'Definition', formula: 'Formula', owner: (m) => `Source: ${m.source.map((s) => ({ orders: 'orders', order_items: 'order items', order_reviews: 'reviews' }[s])).join(', ')} table. Owner: (placeholder).`, sql: 'Show the SQL', sql2: 'SQL for the comparison figure', copy: 'Copy', copied: 'Copied',
      askHead: 'One thing is still open. Pick one:', askWhich: { metric: 'Which number?', time: 'Which period?', place: 'Which place?', dim: 'Compare what?' },
      why: { relative: 'The data covers 2016 to 2018, so “recently” or “last month” does not point to a date.', no_year: 'You gave a month but no year.', season: 'Year-end, peak season and holidays have no agreed start and end dates.', half_read: 'Part of the period was not understood, so the range could be wrong.', none: '' },
      cannot: (what, instead) => `Not supported yet: ${what}. ${instead}.`,
      noData: 'This database has no data on ', noDataPlain: 'This database cannot answer that question.', near: 'The closest it has: ', refuse: 'Not allowed: ', refuseNote: 'Only totals and averages are shown here. No information about a single buyer or seller, and no changes to the data.',
      empty: 'There are no orders in this range, so there is nothing to compute.', outside: 'The data runs from September 2016 to October 2018. Your period is outside it.',
      canAsk: 'These are the numbers it has. Pick one to try:', chartFirst: (n) => `The chart shows the ${n} with the most orders; the figures list them all.`, noChart: 'This split has no chart; see the figures.',
      loading: 'Reading the data…', old: 'This browser is too old to unpack the data in this page. Please use a recent Chrome, Edge, Safari or Firefox.',
      first: 'An example to start with:', unread: (w) => `These words were not understood and not used: ${w.map((x) => `“${x}”`).join(', ')}.`,
    },
  };
  const t = () => T[lang];
  const $ = (id) => document.getElementById(id);

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === 'text') node.textContent = v;
      else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
      else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v);
    }
    for (const c of children.flat()) if (c) node.append(c);
    return node;
  }
  const svg = (tag, attrs, text) => {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
    if (text !== undefined) node.textContent = text;
    return node;
  };

  // ---------- 提问 ----------

  function ask(question) {
    const text = question.trim();
    if (!text) return;
    const answerLang = engine.language(text);
    const read = engine.parse(text);
    last = { question: text, lang: answerLang, read };
    const small = window.matchMedia('(max-width: 560px)').matches;
    try { history.replaceState(null, '', '#q=' + encodeURIComponent(text)); } catch (e) { /* 双击打开时有的浏览器不让改地址，不影响使用 */ }
    show();
    if (small) $('answer').scrollIntoView({ block: 'start' });
  }

  function show() {
    const box = $('answer');
    box.replaceChildren();
    if (!last) return;
    const { read } = last;
    box.append(el('p', { class: 'quiet', text: (last.example ? t().first + ' ' : '') + last.question }));
    if (read.kind === 'ask') return showAsk(box, read);
    if (read.kind !== 'answer') return showRefusal(box, read);
    const out = engine.respond(cube, read, last.lang);
    if (out.kind !== 'answer') { box.append(el('p', { class: 'sentence', text: t().empty })); addSql(box, out); return undefined; }
    return showAnswer(box, out);
  }

  function showAsk(box, read) {
    const slot = read.missing[0];
    const why = slot === 'time' ? t().why[read.why] : '';
    box.append(el('h2', { text: t().askHead }), el('p', { text: t().askWhich[slot] + (why ? ' ' + why : '') }));
    const pick = (label, patch) => el('button', { type: 'button', text: label, onclick: () => {
      const partial = { ...read.partial, ...patch };
      if (slot === 'dim' || slot === 'metric') partial.order = orderAgain(partial, read);
      const missing = read.missing.slice(1);
      last = { ...last, example: false, read: missing.length ? { ...read, missing, partial } : { ...partial, kind: 'answer' } };
      show();
      box.scrollIntoView({ block: 'nearest' });
    } });
    const row = el('div', { class: 'chips' });
    for (const option of read.options[slot]) {
      if (slot === 'metric') row.append(pick(engine.metricOf(option)[lang], { metrics: [option] }));
      else if (slot === 'time') row.append(pick(engine.periodLabel(option[0], option[1], lang), { periods: [option] }));
      else if (slot === 'place') row.append(pick(engine.table.regions[option][lang], { regions: [option] }));
      else row.append(pick(engine.table.dims[option][lang], { by: [option], top: 1 }));
    }
    if (slot === 'place') row.append(pick(t().whole, {}));
    box.append(row);
  }

  // 排名的方向要等指标定了才知道
  function orderAgain(partial, read) {
    if (partial.order) return partial.order;
    if (!read.missing.includes('dim') && !partial.top) return null;
    const words = config.words.rank;
    const said = Object.keys(words).find((k) => words[k].some((w) => engine.normalise(last.question).includes(w))) || 'high';
    const better = partial.metrics.length ? engine.metricOf(partial.metrics[0]).better : 'high';
    if (said === 'good' || said === 'bad') return (said === 'good') === (better === 'high') ? 'high_first' : 'low_first';
    return said === 'high' ? 'high_first' : 'low_first';
  }

  function showRefusal(box, read) {
    const list = read.kind === 'refuse' ? config.words.refuse : config.words.no_data;
    const item = list.find((x) => x.id === read.topic);
    if (read.kind === 'refuse') {
      box.append(el('p', { class: 'sentence', text: t().refuse + (item ? item[lang] : '') }), el('p', { text: t().refuseNote }));
      return;
    }
    if (item && item.unsupported) box.append(el('p', { class: 'sentence', text: t().cannot(item[lang], item[`instead_${lang}`]) }));
    const text = item && item.unsupported ? '' : read.topic === 'period' ? t().outside : item ? (lang === 'zh' ? `${t().noData}「${item.zh}」。` : `${t().noData}${item.en}.`) : t().noDataPlain;
    if (text) box.append(el('p', { class: 'sentence', text }));
    if (item && item.near) box.append(el('p', { text: t().near + engine.metricOf(item.near)[lang] }));
    box.append(el('p', { class: 'quiet', text: t().canAsk }));
    const row = el('div', { class: 'chips' });
    for (const m of config.metrics) {
      const q = lang === 'zh' ? `2018 年上半年的${m.zh}` : `${m.en} in the first half of 2018`;
      row.append(el('button', { type: 'button', text: m[lang], title: m[`def_${lang}`], onclick: () => { $('question').value = q; ask(q); } }));
    }
    box.append(row);
  }

  // ---------- 答案 ----------

  function understood(intent) {
    const r = t().read;
    const items = [[r.metrics, intent.metrics.map((m) => engine.metricOf(m)[lang]).join(' / ')],
      [r.time, intent.periods.map(([a, b]) => engine.periodLabel(a, b, lang)).join(' / ')],
      [r.place, intent.states.map((s) => engine.table.states[s][lang]).concat(intent.regions.map((s) => engine.table.regions[s][lang])).join(' / ') || t().whole]];
    if (intent.categories.length) items.push([r.category, intent.categories.map((c) => engine.table.categories[c][lang]).join(' / ')]);
    if (intent.by.length) items.push([r.by, intent.by.map((d) => engine.table.dims[d][lang]).join(' / ')]);
    if (intent.order) {
      const days = engine.metricOf(intent.metrics[0]).unit === 'days';
      const word = lang === 'zh' ? (intent.order === 'high_first' ? (days ? '最长' : '最高') : days ? '最短' : '最低') : intent.order === 'high_first' ? (days ? 'longest' : 'highest') : days ? 'shortest' : 'lowest';
      items.push([r.rank, t().top(intent.top, word)]);
    }
    return el('div', { class: 'read' }, items.map(([k, v]) => el('span', {}, `${k}${lang === 'zh' ? '：' : ': '}`, el('b', { text: v }))));
  }

  function showAnswer(box, out) {
    const { intent, columns, rows } = out;
    box.append(understood(intent), el('p', { class: 'sentence', text: out.sentence }));
    const { keys } = engine.layout(intent);
    if (!keys.length) {
      for (const id of intent.metrics) box.append(el('div', {}, el('div', { class: 'quiet', text: engine.metricOf(id)[lang] }), el('div', { class: 'hero', text: engine.show(rows[0][columns.indexOf(id)], engine.metricOf(id), lang) })));
    } else {
      for (const id of intent.metrics) box.append(chart(out, id, keys));
    }
    if (last.read.unread && last.read.unread.length) out.notes.unshift(t().unread(last.read.unread));
    if (out.notes.length) box.append(el('div', { class: 'notes' }, out.notes.map((n) => el('p', { text: n }))));
    for (const d of out.definitions) {
      const m = engine.metricOf(d.id);
      box.append(el('h3', { text: `${t().definition}${lang === 'zh' ? '：' : ': '}${m[lang]}` }),
        el('p', { class: 'quiet', text: `${m[`def_${lang}`]} ${t().formula}${lang === 'zh' ? '：' : ': '}${m[`formula_${lang}`]}${lang === 'zh' ? '。' : '. '}${t().owner(m)}` }));
    }
    if (keys.length) box.append(el('details', {}, el('summary', { text: t().detail }), figures(out, keys)));
    addSql(box, out);
  }

  function figures(out, keys) {
    const names = { period: t().read.time };
    const head = el('tr', {}, keys.map((k) => el('th', { text: names[k] || engine.table.dims[k][lang] })), out.intent.metrics.map((id) => el('th', { class: 'n', text: engine.metricOf(id)[lang] })));
    const at = keys.length;
    const body = out.rows.map((r) => el('tr', {}, keys.map((k, i) => el('td', { text: engine.keyLabel(k, r[i], lang) })), out.intent.metrics.map((id, i) => el('td', { class: 'n', text: engine.show(r[at + i], engine.metricOf(id), lang) }))));
    return el('div', { class: 'scroll' }, el('table', {}, el('thead', {}, head), el('tbody', {}, body)));
  }

  function addSql(box, out) {
    const block = (sql) => {
      const button = el('button', { type: 'button', class: 'verdict', text: t().copy, onclick: () => { navigator.clipboard && navigator.clipboard.writeText(sql).then(() => { button.textContent = t().copied; }); } });
      return [el('pre', { text: sql }), button];
    };
    const extra = out.reference_sql ? [el('p', { class: 'quiet', style: 'margin:12px 0 0', text: t().sql2 }), ...block(out.reference_sql)] : [];
    box.append(el('details', {}, el('summary', { text: t().sql }), ...block(out.sql), ...extra));
  }

  // ---------- 图 ----------

  const TIME = ['day', 'week', 'month', 'quarter', 'year'];
  const COLOURS = ['var(--s1)', 'var(--s2)', 'var(--s3)', 'var(--s4)', 'var(--s5)'];

  function chart(out, id, keys) {
    const m = engine.metricOf(id);
    const at = out.columns.indexOf(id);
    const holder = el('div', { class: 'chart' });
    const several = out.intent.metrics.length > 1;
    if (several) holder.append(el('h3', { text: m[lang] }));
    const timeKey = keys.find((k) => TIME.includes(k));
    let draw = null;
    if (keys.length === 1 && timeKey && out.rows.length > 3) draw = () => lines(holder, [{ name: m[lang], points: out.rows.map((r) => [r[0], r[at]]) }], timeKey, m);
    else if (keys.length === 1) draw = () => bars(holder, out.rows.map((r) => [engine.keyLabel(keys[0], r[0], lang), r[at], r]), m, out);
    else if (timeKey && keys.length === 2) {
      const ti = keys.indexOf(timeKey);
      const other = keys[1 - ti];
      const groups = new Map();
      for (const r of out.rows) { if (!groups.has(r[1 - ti])) groups.set(r[1 - ti], []); groups.get(r[1 - ti]).push([r[ti], r[at]]); }
      let list = Array.from(groups, ([key, points]) => ({ key, name: engine.keyLabel(other, key, lang), points: points.sort((x, y) => (x[0] < y[0] ? -1 : 1)) }));
      const most = 5;
      if (list.length > most) {
        const size = new Map(engine.run(cube, { ...out.intent, metrics: ['orders'], by: [other], order: 'high_first', top: 50 }).rows.map((r) => [r[0], r[1]]));
        list = list.sort((x, y) => (size.get(y.key) || 0) - (size.get(x.key) || 0)).slice(0, most);
        holder.append(el('p', { class: 'quiet', text: t().chartFirst(most) }));
      }
      draw = () => lines(holder, list, timeKey, m);
    } else { holder.append(el('p', { class: 'quiet', text: t().noChart })); return holder; }
    requestAnimationFrame(draw);
    let width = 0;
    new ResizeObserver(() => { if (Math.abs(holder.clientWidth - width) > 8) { width = holder.clientWidth; draw(); } }).observe(holder);
    return holder;
  }

  // svg 没有 offsetTop，自己量它离外框多远
  const topOf = (node, holder) => node.getBoundingClientRect().top - holder.getBoundingClientRect().top;

  function clear(holder) { holder.querySelectorAll('svg,.legend,.tip').forEach((n) => n.remove()); }

  function niceTicks(low, high, count) {
    const span = high - low || Math.abs(high) || 1;
    const raw = span / count;
    const power = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].map((s) => s * power).find((s) => s >= raw * 0.999);
    const out = [];
    for (let v = Math.floor(low / step) * step; v <= high + step * 0.999; v += step) out.push(Math.round(v / step) * step);
    return out;
  }

  function tick(value, m) {
    if (m.unit === 'percent') { const p = value * 100; return `${Math.abs(p % 1) > 1e-6 ? p.toFixed(1) : Math.round(p)}%`; }
    if (Math.abs(value) >= 10000) return lang === 'zh' ? `${+(value / 10000).toFixed(1)} 万` : value >= 1e6 ? `${+(value / 1e6).toFixed(1)}M` : `${+(value / 1000).toFixed(1)}K`;
    return String(+value.toFixed(2)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  const shortTime = (dim, key) => {
    if (dim === 'month') { const [y, mo] = key.split('-').map(Number); return lang === 'zh' ? `${y % 100}/${mo}` : ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][mo - 1] + ` ${y % 100}`; }
    if (dim === 'day' || dim === 'week') return key.slice(5).replace('-', '/');
    if (dim === 'quarter') return key.slice(2).replace('-', ' ');
    return key;
  };

  function lines(holder, series, dim, m) {
    clear(holder);
    const W = Math.max(280, holder.clientWidth);
    const H = 260;
    const pad = { l: 52, r: 16, t: 14, b: 30 };
    const xs = Array.from(new Set(series.flatMap((s) => s.points.map((p) => p[0])))).sort();
    const values = series.flatMap((s) => s.points.map((p) => p[1])).filter((v) => v !== null);
    if (!values.length) return;
    const count = m.den === null;
    const ticks = niceTicks(count ? 0 : Math.min(...values), Math.max(...values), 4);
    const lo = ticks[0];
    const hi = ticks[ticks.length - 1];
    const x = (key) => pad.l + (xs.length === 1 ? 0.5 : xs.indexOf(key) / (xs.length - 1)) * (W - pad.l - pad.r);
    const y = (v) => H - pad.b - ((v - lo) / (hi - lo || 1)) * (H - pad.t - pad.b);
    const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, height: H, role: 'img', 'aria-label': `${m[lang]}: ${series.map((s) => s.name).join(', ')}`, tabindex: 0 });
    for (const v of ticks) {
      root.append(svg('line', { x1: pad.l, x2: W - pad.r, y1: y(v), y2: y(v), stroke: 'var(--grid)' }), svg('text', { x: pad.l - 8, y: y(v) + 4, 'text-anchor': 'end' }, tick(v, m)));
    }
    const every = Math.ceil(xs.length / Math.max(2, Math.floor((W - pad.l) / 62)));
    xs.forEach((key, i) => { if (i % every === 0) root.append(svg('text', { x: x(key), y: H - 8, 'text-anchor': i === 0 ? 'start' : 'middle' }, shortTime(dim, key))); });
    series.forEach((s, i) => {
      const have = s.points.filter((p) => p[1] !== null);
      root.append(svg('path', { d: have.map((p, k) => `${k ? 'L' : 'M'}${x(p[0]).toFixed(1)} ${y(p[1]).toFixed(1)}`).join(''), fill: 'none', stroke: COLOURS[i], 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
      const end = have[have.length - 1];
      if (end) root.append(svg('circle', { cx: x(end[0]), cy: y(end[1]), r: 4.5, fill: COLOURS[i], stroke: 'var(--surface)', 'stroke-width': 2 }));
    });
    const hair = svg('line', { y1: pad.t, y2: H - pad.b, stroke: 'var(--text-2)', visibility: 'hidden' });
    root.append(hair);
    if (series.length > 1) holder.append(el('div', { class: 'legend' }, series.map((s, i) => el('span', {}, el('i', { style: `background:${COLOURS[i]}` }), s.name))));
    holder.append(root);
    const tip = el('div', { class: 'tip', hidden: '' });
    holder.append(tip);
    let at = xs.length - 1;
    const point = (i) => {
      at = Math.max(0, Math.min(xs.length - 1, i));
      const key = xs[at];
      hair.setAttribute('x1', x(key)); hair.setAttribute('x2', x(key)); hair.setAttribute('visibility', 'visible');
      tip.replaceChildren(el('div', { class: 'quiet', text: engine.keyLabel(dim, key, lang) }), ...series.map((s, k) => {
        const p = s.points.find((q) => q[0] === key);
        return el('div', {}, series.length > 1 ? el('i', { style: `display:inline-block;width:12px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle;background:${COLOURS[k]}` }) : null, el('b', { text: engine.show(p ? p[1] : null, m, lang) }), series.length > 1 ? ' ' + s.name : '');
      }));
      tip.hidden = false;
      const left = x(key) + 12;
      tip.style.left = `${left + tip.offsetWidth > W ? Math.max(0, x(key) - tip.offsetWidth - 12) : left}px`;
      tip.style.top = `${topOf(root, holder) + 10}px`;
    };
    const hide = () => { tip.hidden = true; hair.setAttribute('visibility', 'hidden'); };
    root.addEventListener('pointermove', (e) => {
      const box = root.getBoundingClientRect();
      const px = ((e.clientX - box.left) / box.width) * W;
      point(Math.round(((px - pad.l) / (W - pad.l - pad.r)) * (xs.length - 1)));
    });
    root.addEventListener('pointerleave', hide);
    root.addEventListener('blur', hide);
    root.addEventListener('focus', () => point(at));
    root.addEventListener('keydown', (e) => { if (e.key === 'ArrowLeft') { point(at - 1); e.preventDefault(); } if (e.key === 'ArrowRight') { point(at + 1); e.preventDefault(); } });
  }

  function bars(holder, rows, m, out) {
    clear(holder);
    const W = Math.max(280, holder.clientWidth);
    const row = 30;
    const H = rows.length * row + 6;
    const canvas = document.createElement('canvas').getContext('2d');
    canvas.font = `13px ${getComputedStyle(document.body).fontFamily}`;
    const wide = Math.min(W * 0.42, Math.max(...rows.map((r) => canvas.measureText(r[0]).width)) + 12);
    const room = Math.max(...rows.map((r) => canvas.measureText(engine.show(r[1], m, lang)).width)) + 12;
    const max = Math.max(...rows.map((r) => r[1] || 0)) || 1;
    const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, height: H, role: 'img', 'aria-label': `${m[lang]}: ${rows.map((r) => `${r[0]} ${engine.show(r[1], m, lang)}`).join(', ')}` });
    const tip = el('div', { class: 'tip', hidden: '' });
    rows.forEach(([name, value, raw], i) => {
      const y = i * row + 5;
      const width = Math.max(2, ((value || 0) / max) * (W - wide - room));
      let label = name;
      while (canvas.measureText(label).width > wide - 10 && label.length > 4) label = label.slice(0, -2) + '…';
      const group = svg('g', { tabindex: 0 });
      const bar = svg('path', { d: `M${wide} ${y}h${Math.max(0, width - 4)}q4 0 4 4v12q0 4 -4 4h${-Math.max(0, width - 4)}z`, fill: 'var(--s1)' });
      group.append(svg('rect', { x: 0, y: y - 5, width: W, height: row, fill: 'transparent' }), svg('text', { class: 'v', x: wide - 8, y: y + 14.5, 'text-anchor': 'end', style: 'font-size:13px' }, label), bar,
        svg('text', { class: 'v', x: wide + width + 6, y: y + 14.5, style: 'font-size:13px' }, engine.show(value, m, lang)));
      const over = () => {
        bar.setAttribute('opacity', '0.8');
        const parts = m.den ? [[m.den === 'goods_value' ? 'goods_value' : m.den, raw[out.columns.indexOf(m.den)]]] : [];
        tip.replaceChildren(el('div', {}, el('b', { text: engine.show(value, m, lang) })), el('div', { text: name }), ...parts.filter((p) => p[1] !== undefined && p[0] !== 'goods_value').map((p) => el('div', { class: 'quiet', text: lang === 'zh' ? `按 ${engine.fixed(p[1] || 0, 0)} ${p[0] === 'reviews' ? '条评价' : '单'}算` : `based on ${engine.fixed(p[1] || 0, 0)} ${p[0] === 'reviews' ? 'reviews' : 'orders'}` })));
        tip.hidden = false;
        tip.style.left = `${Math.min(W - tip.offsetWidth, wide + 10)}px`;
        tip.style.top = `${topOf(root, holder) + y + 26}px`;
      };
      const away = () => { bar.removeAttribute('opacity'); tip.hidden = true; };
      group.addEventListener('pointerenter', over); group.addEventListener('pointerleave', away);
      group.addEventListener('focus', over); group.addEventListener('blur', away);
      root.append(group);
    });
    holder.append(root, tip);
  }

  // ---------- 成绩和录好的考题 ----------

  function showScores() {
    const box = $('scores');
    box.replaceChildren();
    if (!recorded.scores) { box.hidden = true; return; }
    const s = recorded.text[lang];
    box.append(el('h2', { text: s.scoresTitle }), el('p', { text: s.scoresLead }));
    const legend = [['var(--s1)', s.right], ['var(--neutral)', s.visible], ['var(--bad)', s.silent]];
    box.append(el('div', { class: 'legend' }, legend.map(([c, name]) => el('span', {}, el('i', { class: 'box', style: `background:${c}` }), name))));
    for (const row of recorded.scores) {
      const parts = [['var(--s1)', row.right, s.right, '#fff'], ['var(--neutral)', row.total - row.right - row.silent, s.visible, 'var(--text)'], ['var(--bad)', row.silent, s.silent, '#fff']];
      box.append(el('div', { text: s.names[row.id], style: 'font-weight:600' }),
        el('div', { class: 'split', role: 'img', 'aria-label': parts.map((p) => `${p[2]} ${p[1]}`).join(', ') },
          parts.filter((p) => p[1]).map(([c, n, name, ink]) => el('span', { style: `background:${c};color:${ink};flex:${n} 0 0`, title: `${name}: ${n}`, text: String(n) }))));
    }
    const table = (rows) => el('div', { class: 'scroll' }, el('table', {}, el('thead', {}, el('tr', {}, s.columns.map((c, i) => el('th', { class: i ? 'n' : '', text: c })))),
      el('tbody', {}, rows.map((row) => el('tr', {}, [s.names[row.id], ...row.cells[lang]].map((c, i) => el('td', { class: i ? 'n' : '', text: c })))))));
    box.append(table(recorded.scores));
    for (const line of s.scoresNotes) box.append(el('p', { class: 'quiet', style: 'margin:10px 0 0', text: line }));
    if (recorded.second) box.append(el('h3', { text: s.secondTitle }), el('p', { class: 'quiet', text: s.secondLead }), table(recorded.second));
    if (recorded.free) box.append(el('h3', { text: s.freeTitle }), el('p', { class: 'quiet', text: s.freeLead }), table(recorded.free));
  }

  let approach = 'ours';
  let filter = 'all';

  function showRecords() {
    const box = $('records');
    box.replaceChildren();
    if (!recorded.questions) { box.hidden = true; return; }
    const s = recorded.text[lang];
    box.append(el('h2', { text: s.recordsTitle }), el('p', { text: s.recordsLead }));
    const toggle = (current, value, label, set) => el('button', { type: 'button', 'aria-pressed': String(current === value), text: label, onclick: () => { set(value); showRecords(); } });
    box.append(el('div', { class: 'chips' }, ['ours', 'pick', 'sql', 'words'].map((a) => toggle(approach, a, s.names[a], (v) => { approach = v; }))));
    const groups = { all: () => true, right: (r) => r.good, silent: (r) => r.silent, other: (r) => !r.good && !r.silent };
    const rows = recorded.questions.map((q) => ({ q, r: q.answers[approach] }));
    box.append(el('div', { class: 'chips', style: 'margin:10px 0 14px' }, Object.keys(groups).map((g) => toggle(filter, g, `${s.filters[g]} ${rows.filter((x) => groups[g](x.r)).length}`, (v) => { filter = v; }))));
    for (const { q, r } of rows.filter((x) => groups[filter](x.r))) {
      const mark = r.good ? '✓ ' : r.silent ? '✕ ' : '– ';
      const item = el('details', { class: 'record' }, el('summary', {}, el('span', { text: q.question }), el('span', { class: `verdict ${r.good ? 'good' : r.silent ? 'bad' : ''}`, text: mark + (lang === 'zh' ? r.verdict : s.verdicts[r.verdict]) })));
      const line = (k, v) => (v ? el('p', { style: 'margin:0 0 6px' }, el('b', { text: `${k}${lang === 'zh' ? '：' : ': '}` }), v) : null);
      const w = r.written; // 大模型写的那句解读，和程序核对的结果
      item.append(...[line(s.wanted, q.wanted[lang]), line(s.said, r.said[lang]), w ? line(s.wrote, `${w.text} ${s.checks[w.state]}`) : null,
        r.table ? small(r.table) : null, r.sql ? el('pre', { text: r.sql }) : null].filter(Boolean));
      box.append(item);
    }
  }

  function small(table) {
    return el('div', { class: 'scroll' }, el('table', {}, el('thead', {}, el('tr', {}, table.columns.map((c) => el('th', { text: c })))),
      el('tbody', {}, table.rows.map((r) => el('tr', {}, r.map((v) => el('td', { text: v === null ? '' : String(v) })))))));
  }

  // ---------- 语言和启动 ----------

  function setLanguage(next) {
    lang = next;
    document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en';
    document.title = t().title;
    document.querySelectorAll('[data-t]').forEach((n) => { n.textContent = t()[n.dataset.t] || (recorded.text ? recorded.text[lang][n.dataset.t] : ''); });
    document.querySelectorAll('[data-lang]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.lang === lang)));
    $('examples').replaceChildren(...t().examples.map((q) => el('button', { type: 'button', text: q, onclick: () => { $('question').value = q; ask(q); } })));
    $('about').replaceChildren(...recorded.text[lang].about.map((line) => el('li', { text: line })));
    if (last) { last.lang = last.fixed ? last.lang : lang; if (last.example) { last = example(); } show(); }
    showScores();
    showRecords();
  }

  function example() {
    const q = t().examples[1];
    return { question: q, lang: engine.language(q), read: engine.parse(q), example: true };
  }

  async function unpack() {
    const text = $('cube').textContent.trim();
    const packed = Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
    const stream = new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'));
    return window.AskCube(new Uint8Array(await new Response(stream).arrayBuffer()));
  }

  $('form').addEventListener('submit', (e) => { e.preventDefault(); ask($('question').value); });
  document.querySelectorAll('[data-lang]').forEach((b) => b.addEventListener('click', () => setLanguage(b.dataset.lang)));
  setLanguage('zh');
  $('answer').textContent = t().loading;
  if (typeof DecompressionStream === 'undefined') { $('answer').textContent = t().old; return; }
  unpack().then((ready) => {
    cube = ready;
    const given = /[#&]q=([^&]+)/.exec(location.hash);
    if (given) { const q = decodeURIComponent(given[1]); if (engine.language(q) === 'en') setLanguage('en'); $('question').value = q; ask(q); } else { last = example(); show(); }
    document.body.dataset.ready = 'yes';
  });
})();
