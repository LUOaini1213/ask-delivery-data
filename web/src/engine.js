/* 网页里的查数引擎。和 src/askdata 里的 Python 一一对应：同一份词典、同一套规矩、同样的 SQL。
 * tests/test_parity.py 拿同一批问题让两边各跑一遍，结果必须一字不差。
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.AskEngine = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const pad = (n) => String(n).padStart(2, '0');
  const monthDays = (y, m) => new Date(Date.UTC(y, m, 0)).getUTCDate();
  const unique = (list) => Array.from(new Set(list));

  // ---------- 时间词（对应 timewords.py） ----------

  const CN = { 零: 0, 〇: 0, 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 };
  const EN_MONTH = { january: 1, jan: 1, february: 2, feb: 2, march: 3, mar: 3, april: 4, apr: 4, may: 5, june: 6, jun: 6, july: 7, jul: 7,
    august: 8, aug: 8, september: 9, sept: 9, sep: 9, october: 10, oct: 10, november: 11, nov: 11, december: 12, dec: 12 };
  const EN_NUMBER = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11,
    first: 1, second: 2, third: 3, fourth: 4, '1st': 1, '2nd': 2, '3rd': 3, '4th': 4 };
  const N = '(\\d{1,2}|[一二两三四五六七八九十]{1,3})';
  const EN_M = '(' + Object.keys(EN_MONTH).sort((a, b) => b.length - a.length).join('|') + ')';
  const EN_N = '(\\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven)';
  const B = '(?<![a-z0-9])';
  const E = '(?![a-z0-9])';
  const TOKENS = [
    ['season', B + '(?:early|mid|late) (?:in )?(?:20\\d\\d)' + E],
    ['ymd', '(?<!\\d)(20\\d\\d)[-/.](\\d{1,2})[-/.](\\d{1,2})(?!\\d)'],
    ['ym', '(?<!\\d)(20\\d\\d)[-/.](\\d{1,2})(?!\\d)'],
    ['yq', '(?<!\\d)(20\\d\\d) ?q([1-4])' + E],
    ['qy', B + 'q([1-4]) ?(?:of )?(20\\d\\d)(?!\\d)'],
    ['yh', '(?<!\\d)(20\\d\\d) ?h([12])' + E],
    ['hy', B + 'h([12]) ?(?:of )?(20\\d\\d)(?!\\d)'],
    ['span_first', '(?:前|头|开头|最初|开始的?)' + N + '个月'],
    ['span_last', '(?:后|最后|末尾|末)' + N + '个月'],
    ['span_first_en', B + 'first ' + EN_N + ' months' + E],
    ['span_last_en', B + '(?:last|final) ' + EN_N + ' months of(?= (?:the year )?20\\d\\d)'],
    ['quarter', '第?([一二三四1-4])(?:个)?季度?'],
    ['quarter_en', B + '(first|second|third|fourth|1st|2nd|3rd|4th) quarter' + E],
    ['quarter_q', B + 'q([1-4])' + E],
    ['half1', '(?:上|前)半年'],
    ['half2', '(?:下|后)半年'],
    ['half1_en', B + '(?:first half|1st half|h1)' + E],
    ['half2_en', B + '(?:second half|2nd half|last half|h2)' + E],
    ['month_list', '(?<![\\d.])(\\d{1,2})(?=(?:(?:[、,和跟与到至~-]|以及)\\d{1,2})+月)'],
    ['month_list_cn', '([一二三四五六七八九十]{1,2})(?=(?:[、,和跟与到至~-][一二三四五六七八九十]{1,2})+月)'],
    ['month', '(?<!\\d)(\\d{1,2})月份?'],
    ['month_cn', '(?<![一二三四五六七八九十每])([一二三四五六七八九十]{1,2})月份?'],
    ['day_cn', '(?<=月)(\\d{1,2})[日号]'],
    ['md_en', B + EN_M + ' (\\d{1,2})(?:st|nd|rd|th)?(?!\\d)'],
    ['dm_en', '(?<!\\d)(\\d{1,2})(?:st|nd|rd|th)? (?:of )?' + EN_M + E],
    ['month_en', B + EN_M + E],
    ['year', '(?<!\\d)(20\\d\\d)(?:年度|年)?(?!\\d)'],
    ['year_cn', '二[零〇]一([六七八九])年?'],
    ['year_short', '(?<!\\d)(1[5-9])年'],
    ['year_short_cn', '(?<![一二三四五六七八九十])一([六七八九])年'],
  ];
  const RANGE = /^(?:底|末)?[ ,]*(?:到|至|~|-|—|–|一直到|直到|through|thru|to|till|until|up to)(?: the end of| end of)?[ ]*$/;
  const AND = /^[ ,]*and[ ]*$/;
  const LINK = /^[ ,、]*(?:的|第|of|of the year|in|年|,|the)?[ ]*$/;
  const FROM_ON = /^(?:以来|至今|到现在|到目前|开始|起| onwards?| to date| to now)/;
  const AFTER = /^(?:以后|之后|过后)/;
  const BEFORE = /^(?:以前|之前)/;

  function number(text) {
    if (/^\d+$/.test(text)) return parseInt(text, 10);
    if (text in EN_NUMBER) return EN_NUMBER[text];
    if (text === '十') return 10;
    if (text.startsWith('十')) return 10 + CN[text[1]];
    if (text.length === 2 && text.endsWith('十')) return CN[text[0]] * 10;
    if (text.length === 3 && text[1] === '十') return CN[text[0]] * 10 + CN[text[2]];
    return text.length === 1 ? CN[text[0]] : 0;
  }

  const mayIsMonth = (text, a, b) =>
    /(?:in|of|for|from|during|since|and|to|until|through|between|vs|versus|than|by|,) $/.test(text.slice(0, a))
    || /^(?:,? ?(?:20\d\d|and|to|through|until|vs|versus|or)(?![a-z])|'s|$|[?.!,])/.test(text.slice(b))
    || /\d/.test(text.slice(a, b));

  function tokenise(text) {
    const used = new Array(text.length).fill(false);
    const found = [];
    for (const [name, pattern] of TOKENS) {
      for (const hit of text.matchAll(new RegExp(pattern, 'g'))) {
        const a = hit.index;
        const b = a + hit[0].length;
        if (used.slice(a, b).some(Boolean)) continue;
        const groups = hit.slice(1);
        if (['month_en', 'md_en', 'dm_en'].includes(name) && groups.includes('may') && !mayIsMonth(text, a, b)) continue;
        if (['month', 'month_list', 'month_cn', 'month_list_cn'].includes(name)) {
          const n = number(hit[1]);
          if (!(n >= 1 && n <= 12)) continue;
        }
        used.fill(true, a, b);
        found.push([a, b, name, groups]);
      }
    }
    return found.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  }

  function piece(name, g) {
    const i = (k) => parseInt(g[k], 10);
    switch (name) {
      case 'ymd': return { y: i(0), m: i(1), d: i(2) };
      case 'ym': return { y: i(0), m: i(1) };
      case 'yq': return { y: i(0), q: i(1) };
      case 'qy': return { y: i(1), q: i(0) };
      case 'yh': return { y: i(0), h: i(1) };
      case 'hy': return { y: i(1), h: i(0) };
      case 'span_first': case 'span_first_en': return { first: number(g[0]) };
      case 'span_last': case 'span_last_en': return { last: number(g[0]) };
      case 'quarter': case 'quarter_en': case 'quarter_q': return { q: number(g[0]) };
      case 'half1': case 'half1_en': return { h: 1 };
      case 'half2': case 'half2_en': return { h: 2 };
      case 'month_list': case 'month_list_cn': case 'month': case 'month_cn': return { m: number(g[0]) };
      case 'day_cn': return { d: i(0) };
      case 'md_en': return { m: EN_MONTH[g[0]], d: i(1) };
      case 'dm_en': return { m: EN_MONTH[g[1]], d: i(0) };
      case 'month_en': return { m: EN_MONTH[g[0]] };
      case 'year': return { y: i(0) };
      case 'year_cn': return { y: 2010 + CN[g[0]] };
      case 'year_short': return { y: 2000 + i(0) };
      default: return { y: 2010 + CN[g[0]] };
    }
  }

  const fields = (atom) => Object.keys(atom).filter((k) => k !== 'a' && k !== 'b');
  const onlyYear = (atom) => fields(atom).length === 1 && 'y' in atom;

  function atoms(text) {
    const out = [];
    for (const [a, b, name, groups] of tokenise(text)) {
      if (name === 'season') { out.push({ a, b, season: true }); continue; }
      const part = piece(name, groups);
      const last = out[out.length - 1];
      if (last && !('season' in last)) {
        const gap = text.slice(last.b, a);
        const clash = Object.keys(part).some((k) => k in last);
        const yearAfter = onlyYear(part) && !('y' in last);
        const insideYear = 'y' in last && !('y' in part) && onlyYear(last);
        const dayAfter = Object.keys(part).length === 1 && 'd' in part && 'm' in last;
        if (!clash && LINK.test(gap) && (yearAfter || insideYear || dayAfter)) {
          Object.assign(last, part);
          last.b = b;
          continue;
        }
      }
      out.push({ a, b, ...part });
    }
    return out;
  }

  function edges(atom) {
    const y = atom.y;
    let first = 1;
    let last = 12;
    if ('d' in atom) {
      if (!(atom.m >= 1 && atom.m <= 12) || !(atom.d >= 1 && atom.d <= monthDays(y, atom.m))) return null;
      const day = `${y}-${pad(atom.m)}-${pad(atom.d)}`;
      return [day, day];
    }
    if ('m' in atom) first = last = atom.m;
    else if ('q' in atom) { first = atom.q * 3 - 2; last = atom.q * 3; }
    else if ('h' in atom) [first, last] = atom.h === 1 ? [1, 6] : [7, 12];
    else if ('first' in atom) last = atom.first;
    else if ('last' in atom) first = 13 - atom.last;
    if (!(first >= 1 && first <= last && last <= 12)) return null;
    return [`${y}-${pad(first)}-01`, `${y}-${pad(last)}-${pad(monthDays(y, last))}`];
  }

  function fillYears(found, text) {
    let lone = found.filter(onlyYear);
    const bare = found.filter((x) => !('y' in x));
    for (let i = 0; i + 1 < found.length; i++) {
      const x = found[i];
      const next = found[i + 1];
      if (lone.includes(x) && 'y' in next && !lone.includes(next)
        && /^[ ]*(?:和|与|跟|及|、|and|vs|versus|比|对比|or|还是)[ ]*$/.test(text.slice(x.b, next.a))) {
        for (const key of ['m', 'q', 'h', 'first', 'last']) if (key in next) x[key] = next[key];
      }
    }
    lone = found.filter(onlyYear);
    if (bare.length === 1 && lone.length > 1) {
      const shape = {};
      for (const k of fields(bare[0])) shape[k] = bare[0][k];
      for (const x of lone) Object.assign(x, shape);
      return found.filter((x) => x !== bare[0]);
    }
    let year = null;
    for (const x of found) { if ('y' in x) year = x.y; else if (year) x.y = year; }
    year = null;
    for (const x of [...found].reverse()) { if ('y' in x) year = x.y; else if (year) x.y = year; }
    return bare.length ? found.filter((x) => !lone.includes(x)) : found;
  }

  function shiftYear([a, b], years) {
    const move = (d) => `${parseInt(d.slice(0, 4), 10) + years}-${d.slice(5)}`;
    let end = move(b);
    if (['02-28', '02-29'].includes(end.slice(5))) end = `${end.slice(0, 4)}-02-${pad(monthDays(parseInt(end.slice(0, 4), 10), 2))}`;
    return [move(a), end];
  }

  function previousMonth(period) {
    let y = parseInt(period[0].slice(0, 4), 10);
    let m = parseInt(period[0].slice(5, 7), 10);
    [y, m] = m === 1 ? [y - 1, 12] : [y, m - 1];
    return [`${y}-${pad(m)}-01`, `${y}-${pad(m)}-${pad(monthDays(y, m))}`];
  }

  function isMonth(period) {
    const y = parseInt(period[0].slice(0, 4), 10);
    const m = parseInt(period[0].slice(5, 7), 10);
    return period[0].endsWith('-01') && period[1] === `${y}-${pad(m)}-${pad(monthDays(y, m))}`;
  }

  const isLatin = (ch) => (ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9');

  function wholeWord(text, phrase, start) {
    const end = start + phrase.length;
    const left = start === 0 || !(isLatin(phrase[0]) && isLatin(text[start - 1]));
    const right = end === text.length || !(isLatin(phrase[phrase.length - 1]) && isLatin(text[end]));
    return left && right;
  }

  function contains(text, phrases) {
    for (const phrase of phrases) {
      let start = text.indexOf(phrase);
      while (start >= 0) {
        if (wholeWord(text, phrase, start)) return phrase;
        start = text.indexOf(phrase, start + 1);
      }
    }
    return null;
  }

  const nextDay = (day) => new Date(Date.parse(day + 'T00:00:00Z') + 86400000).toISOString().slice(0, 10);
  const dayBefore = (day) => new Date(Date.parse(day + 'T00:00:00Z') - 86400000).toISOString().slice(0, 10);
  const samePeriod = (p, q) => p[0] === q[0] && p[1] === q[1];

  function readTime(text, words, data) {
    let found = atoms(text);
    const result = { periods: [], problem: null, month: null, spans: found.map((x) => [x.a, x.b]) };
    const vagueSeason = found.some((x) => 'season' in x) || contains(text, words.season_time);
    found = found.filter((x) => !('season' in x));
    const relative = contains(text, words.relative_time);
    if (vagueSeason) return { ...result, problem: 'season' };
    if (!found.length) {
      if (relative) result.problem = 'relative';
      else if (contains(text, words.all_time)) result.periods = [[data.first, data.last]];
      else result.problem = 'none';
      return result;
    }
    found = fillYears(found, text);
    const lost = found.find((x) => !('y' in x));
    if (lost) return { ...result, problem: 'no_year', month: 'm' in lost ? lost.m : null };
    const periods = [];
    let i = 0;
    while (i < found.length) {
      const here = edges(found[i]);
      if (!here) return { ...result, problem: 'none' };
      const next = found[i + 1];
      const gap = next ? text.slice(found[i].b, next.a) : '';
      const head = text.slice(0, found[i].a);
      if (next && (RANGE.test(gap) || (AND.test(gap) && /between (?:the )?$/.test(head)))) {
        const there = edges(next);
        if (!there || there[1] < here[0]) return { ...result, problem: 'none' };
        periods.push([here[0], there[1]]);
        i += 2;
        continue;
      }
      const rest = text.slice(found[i].b);
      const single = found.length === 1;
      if (single && (FROM_ON.test(rest) || /(?<![a-z])since (?:the start of |the beginning of )?$/.test(head))) periods.push([here[0], data.last]);
      else if (single && (AFTER.test(rest) || /(?<![a-z])after $/.test(head))) periods.push([nextDay(here[1]), data.last]);
      else if (single && (BEFORE.test(rest) || /(?<![a-z])before $/.test(head))) periods.push([data.first, dayBefore(here[0])]);
      else if (single && /(?:截至|截止到?|(?<![a-z])(?:until|up to|through) )$/.test(head)) periods.push([data.first, here[1]]);
      else periods.push(here);
      i += 1;
    }
    const distinct = [];
    for (const p of periods) if (!distinct.some((q) => samePeriod(p, q))) distinct.push(p);
    if (distinct.length === 1 && contains(text, words.yoy)) distinct.unshift(shiftYear(distinct[0], -1));
    else if (distinct.length === 1 && isMonth(distinct[0]) && contains(text, words.mom)) distinct.unshift(previousMonth(distinct[0]));
    if (distinct.every(([a, b]) => b < data.first || a > data.last)) return { ...result, problem: 'outside', asked: distinct };
    result.periods = distinct.slice(0, 6);
    return result;
  }

  // ---------- 词典和规则（对应 rules.py） ----------

  const TOP_CN = { 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 };
  const TOP_EN = { two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10 };
  const TOP_PATTERNS = [
    [/(?:前|头)(\d{1,2}|[一二两三四五六七八九十])(?=名|位|个(?!月)|大|的|州|地区|区域|品类|$|[,?。])/, 'high'],
    [/(?<![a-z0-9])(?:top|first) (\d{1,2}|two|three|four|five|six|seven|eight|nine|ten)(?![a-z0-9])(?! months| quarters| weeks| days| half)/, 'high'],
    [/(?:倒数|垫底的?)第?(\d{1,2}|[一二两三四五六七八九十])/, 'low'],
    [/(?:后|末)(\d{1,2}|[一二两三四五六七八九十])(?=名|位)/, 'low'],
    [/(?<![a-z0-9])bottom (\d{1,2}|two|three|four|five|six|seven|eight|nine|ten)(?![a-z0-9])/, 'low'],
    [/(\d{1,2}|[二两三四五六七八九十])个(?:州|大区|地区|区域|品类|类别|大类|商品|系列|月份|季度)/, null],
    [/(?<![a-z0-9])(\d{1,2}|two|three|four|five|six|seven|eight|nine|ten) (?:[a-z]+ )?(?:states|regions|months|categories|product groups|product categories)(?![a-z])/, null],
  ];
  const CJK = /[\u4e00-\u9fff]/;
  const EN_MONTHS = Object.keys(EN_MONTH).sort((a, b) => b.length - a.length).join('|');
  const EN_PART = `${EN_MONTHS}|q[1-4]|h[12]`;
  const MONTH_RANGE = new RegExp(`(?<![a-z])(${EN_PART}) ?[-\u2013] ?(${EN_PART})(?![a-z0-9])`, 'g'); // Feb-May 是从二月到五月，Q1-Q2 是两个季度连着

  function normalise(text) {
    let t = text.normalize('NFKC').toLowerCase();
    t = t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').normalize('NFC').replace(/\u2019/g, "'");
    t = t.replace(MONTH_RANGE, '$1 to $2').replace(/([a-z0-9])-(?=[a-z])/g, '$1 ').replace(/\s+/g, ' ').trim();
    return t.replace(/(?<=[\u4e00-\u9fff]) | (?=[\u4e00-\u9fff])/g, '');
  }

  const language = (text) => (CJK.test(text) ? 'zh' : 'en');

  function flatten(words) {
    const rows = [];
    const add = (phrases, kind, key) => { for (const p of phrases) rows.push([p, kind, key, rows.length]); };
    add(words.neutral, 'neutral', 'word');
    for (const group of ['refuse', 'no_data']) for (const item of words[group]) add(item.words, group, item.id);
    for (const p of Object.keys(words.combo)) add([p], 'combo', p);
    for (const [id, lists] of Object.entries(words.metrics)) for (const level of ['strong', 'flipped', 'count', 'weak']) add(lists[level] || [], `metric_${level}`, id);
    add(words.yoy, 'yoy', '');
    add(words.mom, 'mom', '');
    for (const [state, phrases] of Object.entries(words.states)) add(phrases, 'state', state);
    for (const [region, phrases] of Object.entries(words.regions)) add(phrases, 'region', region);
    add(words.nationwide, 'nationwide', '');
    add(words.vague_places, 'vague_place', '');
    for (const [dim, phrases] of Object.entries(words.dims)) add(phrases, 'dim', dim);
    for (const [category, phrases] of Object.entries(words.categories)) add(phrases, 'category', category);
    words.vague_metrics.forEach((item, i) => add(item.words, 'vague_metric', String(i)));
    return rows.sort((x, y) => y[0].length - x[0].length || x[3] - y[3]);
  }

  const byPosition = (x, y) => x[0] - y[0] || x[1] - y[1] || (x[2] < y[2] ? -1 : x[2] > y[2] ? 1 : 0) || (x[3] < y[3] ? -1 : x[3] > y[3] ? 1 : 0);

  return function create(cfg) {
    const { words, data } = cfg;
    const dictionary = flatten(words);
    const table = {};
    for (const kind of ['metrics', 'dims', 'regions', 'states', 'categories', 'weekdays']) {
      table[kind] = Object.fromEntries(cfg[kind].map((row) => [row.id, row]));
    }
    const metricOf = (id) => table.metrics[id];
    // 「SP」「RJ」这种大写的州代码换成州名。整句都是大写时，TO、GO、AM 这些像单词的分不清，只换不会认错的
    const codes = (list) => new RegExp(`(?<![A-Za-z0-9])(?<!\\d )(?:${list.join('|')})(?![A-Za-z0-9])(?! ?region)`, 'g');
    const allCodes = codes(cfg.states.map((s) => s.id));
    const safeCodes = codes(['SP', 'RJ', 'MG', 'RS', 'PR', 'SC', 'BA', 'DF', 'PE', 'MT', 'MS']);
    const spellOut = (question) => question.replace(/[A-Z]{4,}/.test(question) ? safeCodes : allCodes, (code) => table.states[code].en);
    const placeWords = ['states', 'regions', 'categories'].flatMap((kind) => Object.values(words[kind]).flat());

    function scan(text, spans) {
      const used = new Array(text.length).fill(false);
      for (const [a, b] of spans) used.fill(true, a, b);
      const hits = [];
      const claim = (a, b, kind, key) => {
        if (used.slice(a, b).some(Boolean)) return;
        used.fill(true, a, b);
        hits.push([a, b, kind, key]);
      };
      // 补充说明里的词不当成要查的指标。但「除了圣保罗」是真的要排除，这里做不到，就说没有
      for (const pattern of words.asides.exclude) {
        for (const m of text.matchAll(new RegExp(pattern, 'g'))) {
          let end = m.index;
          while (end < m.index + m[0].length && !used[end]) end += 1; // 「除了圣保罗 2018 年」：碰到时间词就停
          if (contains(text.slice(m.index, end), placeWords)) claim(m.index, end, 'no_data', 'exclude');
          else if (end > m.index) claim(m.index, end, 'neutral', '');
        }
      }
      for (const m of text.matchAll(new RegExp(words.asides.exclude_after, 'g'))) { // 「里约以外的地区」：前面是地名才算
        const place = placeWords.filter((p) => text.slice(0, m.index).endsWith(p)).reduce((a, b) => (b.length > a.length ? b : a), '');
        if (place) claim(m.index - place.length, m.index + m[0].length, 'no_data', 'exclude');
      }
      for (const pattern of words.asides.patterns) for (const m of text.matchAll(new RegExp(pattern, 'g'))) claim(m.index, m.index + m[0].length, 'neutral', '');
      for (const item of words.no_data) {
        for (const pattern of item.patterns || []) for (const m of text.matchAll(new RegExp(pattern, 'g'))) claim(m.index, m.index + m[0].length, 'no_data', item.id);
      }
      for (const [phrase, kind, key] of dictionary) {
        let start = text.indexOf(phrase);
        while (start >= 0) {
          if (wholeWord(text, phrase, start)) claim(start, start + phrase.length, kind, key);
          start = text.indexOf(phrase, start + 1);
        }
      }
      const found = [];
      const aside = hits.filter((h) => h[2] === 'neutral' && h[3] !== 'word'); // 只避开补充说明，「物流那边」这种词不碍事
      for (const [id, level, pattern] of words.metric_patterns) {
        for (const m of text.matchAll(new RegExp(pattern, 'g'))) {
          const a = m.index;
          const b = a + m[0].length;
          if (aside.some((h) => a < h[1] && h[0] < b)) continue;
          if (!found.some((f) => a < f[1] && f[0] < b)) found.push([a, b, `metric_${level}`, id]);
        }
      }
      for (const [a, b] of found) used.fill(true, a, b);
      const kept = hits.filter((h) => !((h[2].startsWith('metric_') || h[2].startsWith('vague_metric')) && found.some((f) => f[0] <= h[0] && h[1] <= f[1])));
      return { hits: kept.concat(found).sort(byPosition), used };
    }

    function readRank(text) {
      let direction = null;
      let position = text.length + 1;
      let best = 0;
      for (const [name, phrases] of Object.entries(words.rank)) {
        for (const phrase of phrases) {
          const at = text.indexOf(phrase);
          if (at < 0 || !contains(text, [phrase])) continue;
          if (words.neutral.some((n) => contains(text, [n]) && n.includes(phrase))) continue;
          if (at < position || (at === position && phrase.length > best)) { direction = name; position = at; best = phrase.length; }
        }
      }
      let top = null;
      for (const [pattern, implied] of TOP_PATTERNS) {
        const m = text.match(pattern);
        if (!m) continue;
        if (direction === null && implied === null) continue;
        const token = m[1];
        top = /^\d+$/.test(token) ? parseInt(token, 10) : TOP_CN[token] || TOP_EN[token];
        direction = direction || implied;
        break;
      }
      return [direction, top];
    }

    // 两个说法之间没有逗号、「和」、and，就是在说一件事。「delivered orders」没带「多少、数」时只是在说哪些订单，隔着逗号也算一件事
    const joined = (one, two, text) => {
      const gap = text.slice(Math.min(one[1], two[1]), Math.max(one[0], two[0]));
      const adjective = one[2] === 'delivered_orders' && !/多少|几|数|量|number|count|how many|volume/.test(text.slice(one[0], one[1]));
      return !(adjective ? /[和与及&+]|以及|(?<![a-z])and(?![a-z])/ : /[,，、;；?？和与及]|以及|(?<![a-z])and(?![a-z])/).test(gap);
    };

    function pickMetrics(hits, text, used) {
      const pick = (kinds) => hits.filter((h) => kinds.includes(h[2]));
      const strong = pick(['metric_strong', 'metric_flipped']).map((h) => [h[0], h[1], h[3], h[2] === 'metric_flipped']);
      const count = pick(['metric_count']).map((h) => [h[0], h[1], h[3], false]);
      const main = strong.filter((s) => !['orders', 'delivered_orders'].includes(s[2]));
      const chosen = main.concat(strong.concat(count).filter((s) => !main.includes(s) && !main.some((m) => joined(s, m, text))));
      chosen.sort((x, y) => x[0] - y[0] || x[1] - y[1] || (x[2] < y[2] ? -1 : x[2] > y[2] ? 1 : 0));
      let ids = unique(chosen.map((c) => c[2]));
      const flipped = chosen.some((c) => c[3]);
      const combo = pick(['combo']);
      const weak = pick(['metric_weak']);
      if (!ids.length && combo.length) ids = [words.combo[combo[0][3]].metric];
      if (!ids.length && contains(text, words.speed)) ids = ['delivery_days'];
      if (!ids.length && weak.length && !unread(text, used).length) ids = [weak[0][3]];
      return [ids.slice(0, 3), flipped];
    }

    // 没读懂、也没用上的词。中文要连着两个字以上，英文要一个完整的词
    function unread(text, used) {
      const found = [];
      for (const m of text.matchAll(/[a-z]{3,}/g)) if (!used.slice(m.index, m.index + m[0].length).some(Boolean) && !words.filler.en.includes(m[0])) found.push(m[0]);
      let rest = text.split('').map((ch, i) => (used[i] || !CJK.test(ch) ? '|' : ch)).join('');
      for (const filler of words.filler.zh) rest = rest.split(filler).join('|'); // 词典里已经按长短排好，长的先去掉
      found.push(...rest.split('|').filter((x) => x.length >= 2));
      return unique(found);
    }

    // 「订单最多的州，准时率是多少」：要先按一个数找出州，再看另一个数。这里一次只会做一步
    function twoSteps(hits, text) {
      const m = text.match(new RegExp(words.two_steps));
      if (!m) return false;
      const middle = m.index + m[0].length / 2;
      const metric = (ok) => new Set(hits.filter((h) => h[2].startsWith('metric_') && ok(h[0])).map((h) => h[3]));
      const first = metric((a) => a < middle);
      const then = metric((a) => a >= middle);
      if (contains(m[0], words.speed)) (CJK.test(m[0]) ? first : then).add('delivery_days');
      return first.size > 0 && then.size > 0 && ![...first].some((x) => then.has(x));
    }

    // 「圣保罗和南部」：州和大区放在一起。只有「东南部的圣保罗」这种套着说的才懂
    function mixedPlaces(hits, text) {
      const states = hits.filter((h) => h[2] === 'state');
      const regions = hits.filter((h) => h[2] === 'region');
      if (!states.length || !regions.length) return false;
      const regionOf = (id) => table.states[id].region;
      const gap = (one, two) => text.slice(Math.min(one[1], two[1]), Math.max(one[0], two[0]));
      const nested = states.some((s) => regions.some((r) => regionOf(s[3]) === r[3] && /^ ?(?:的|地区的?|region|\(|, ?| in (?:the )?)? ?$/.test(gap(s, r))));
      return !(nested && states.every((s) => regions.some((r) => regionOf(s[3]) === r[3])));
    }

    function orderFor(direction, id, flipped) {
      const better = metricOf(id).better;
      let highFirst;
      if (direction === 'good' || direction === 'bad') highFirst = (direction === 'good') === (better === 'high');
      else { highFirst = direction === 'high'; if (flipped) highFirst = !highFirst; }
      return highFirst ? 'high_first' : 'low_first';
    }

    function bareAfter(text, used, bare) {
      for (const word of bare) {
        let at = text.indexOf(word);
        while (at >= 0) {
          if (wholeWord(text, word, at) && !used.slice(at, at + word.length).some(Boolean)) return true;
          at = text.indexOf(word, at + 1);
        }
      }
      return false;
    }

    function timeOptions(time) {
      if (time.problem === 'no_year' && time.month) {
        return [2017, 2018].map((y) => [`${y}-${pad(time.month)}-01`, `${y}-${pad(time.month)}-${pad(monthDays(y, time.month))}`])
          .filter((p) => p[0] >= data.full_from && p[1] <= data.full_to);
      }
      return [['2018-08-01', '2018-08-31'], ['2018-01-01', '2018-12-31'], ['2017-01-01', '2017-12-31'], [data.first, data.last]];
    }

    function parse(question) {
      const text = normalise(spellOut(question));
      let time = readTime(text, words, data);
      const { hits, used } = scan(text, time.spans);
      const of = (kind) => hits.filter((h) => h[2] === kind).map((h) => h[3]);
      if (of('refuse').length) return { kind: 'refuse', topic: of('refuse')[0] };
      const [metrics, flipped] = pickMetrics(hits, text, used);
      const yields = words.no_data.filter((item) => item.yields).map((item) => item.id);
      const other = hits.some((h) => ['metric_strong', 'metric_flipped'].includes(h[2]) && h[3] !== 'orders');
      const absent = of('no_data').filter((topic) => !(yields.includes(topic) && other));
      if (absent.length) return { kind: 'no_data', topic: absent[0] };
      if (twoSteps(hits, text)) return { kind: 'no_data', topic: 'two_steps' };
      if (mixedPlaces(hits, text)) return { kind: 'no_data', topic: 'mixed_places' };
      const vague = unique(of('vague_metric'));
      let [direction, top] = readRank(text);
      if (direction === null && of('combo').length) direction = words.combo[of('combo')[0]].rank;

      const states = unique(of('state'));
      const regions = unique(of('region'));
      const categories = unique(of('category'));
      let by = unique(of('dim'));
      let periods = time.periods;
      const timeDims = ['day', 'week', 'month', 'quarter', 'year'];

      if (contains(text, words.trend) && !by.some((d) => timeDims.includes(d) || d === 'weekday')) {
        const short = periods.length === 1 && periods[0][0].slice(0, 7) === periods[0][1].slice(0, 7);
        by.unshift(short ? 'day' : 'month');
      }
      if (direction && !by.length && !(states.length > 1 || regions.length > 1 || categories.length > 1 || periods.length > 1)) {
        for (const [dim, bare] of Object.entries(words.bare_dims)) if (bareAfter(text, used, bare)) { by = [dim]; break; }
      }
      const together = contains(text, words.together) && !contains(text, words.separately) && !direction; // 「三个州加起来」要一个总数，不拆开
      for (const [dim, values] of [['state', states], ['region', regions], ['category', categories]]) if (values.length > 1 && !by.includes(dim) && !together) by.push(dim);
      if (periods.length > 1) by = by.filter((d) => !timeDims.includes(d));
      by = by.slice(0, 2);
      if (periods.length && words.time_leftover.some((p) => Array.from(text.matchAll(new RegExp(p, 'g'))).some((m) => !used.slice(m.index, m.index + m[0].length).some(Boolean)))) {
        periods = [];
        time = { ...time, problem: 'half_read' };
      }

      const missing = [];
      const options = {};
      if (!metrics.length) {
        missing.push('metric');
        options.metric = vague.length ? words.vague_metrics[parseInt(vague[0], 10)].options : ['orders', 'delivery_days', 'on_time_rate', 'freight_per_order'];
      }
      if (of('vague_place').length && !states.length && !regions.length) {
        missing.push('place');
        options.place = cfg.regions.map((r) => r.id);
      }
      if (direction && !by.length && periods.length < 2) {
        missing.push('dim');
        options.dim = ['state', 'region', 'category', 'month'];
      }
      if (!periods.length) {
        if (time.problem === 'outside') return { kind: 'no_data', topic: 'period', asked: time.asked };
        if (time.problem === 'none' && by.some((d) => timeDims.includes(d))) periods = [[data.first, data.last]];
        else { missing.push('time'); options.time = timeOptions(time); }
      }
      if (direction && top === null) {
        top = /哪些|哪几|which (?:states|regions|months|categories|product categories|product groups)|各|每个|排名|排行|rank/.test(text) ? 5 : 1;
      }
      const ranked = by.length > 0 || periods.length > 1;
      const intent = {
        metrics, by, states, regions, categories, periods: periods.map((p) => [p[0], p[1]]),
        order: direction && metrics.length && ranked ? orderFor(direction, metrics[0], flipped) : null,
        top: direction && ranked ? top : null,
      };
      if (missing.length) return { kind: 'ask', missing, options, why: time.problem, partial: intent };
      return { kind: 'answer', ...intent, unread: unread(text, used) };
    }

    return Object.assign({ parse, normalise, language, metricOf, table, scan, readTime: (t) => readTime(normalise(t), words, data) }, answering(cfg, table));
  };

  // ---------- 拼 SQL、算数、写解读（对应 sqlgen.py 和 answer.py） ----------

  function answering(cfg, table) {
    const { data } = cfg;
    const metricOf = (id) => table.metrics[id];
    const DIM_SQL = {
      day: "strftime(order_date, '%Y-%m-%d')",
      week: "strftime(date_trunc('week', order_date), '%Y-%m-%d')",
      month: "strftime(order_date, '%Y-%m')",
      quarter: "strftime(order_date, '%Y') || '-Q' || quarter(order_date)",
      year: "strftime(order_date, '%Y')",
      weekday: 'CAST(isodow(order_date) AS VARCHAR)',
      region: 'region', state: 'state', category: 'category',
    };
    const TIME_DIMS = ['day', 'week', 'month', 'quarter', 'year', 'weekday'];
    const ROUNDED = ['goods_value', 'freight', 'delivery_days_sum', 'handling_days_sum', 'transit_days_sum'];
    const MAX_ROWS = 700;

    function check(intent) {
      const bad = (why) => { throw new Error(why); };
      const clean = { kind: 'answer', metrics: unique(intent.metrics || []), by: unique(intent.by || []) };
      if (clean.metrics.length < 1 || clean.metrics.length > 3 || clean.metrics.some((m) => !metricOf(m))) bad('指标不在名单里');
      if (clean.by.length > 2 || clean.by.some((d) => !DIM_SQL[d])) bad('分组不在名单里');
      for (const key of ['states', 'regions', 'categories']) {
        clean[key] = unique(intent[key] || []);
        if (clean[key].some((v) => !table[key][v])) bad(`${key} 里有名单以外的值`);
      }
      clean.periods = (intent.periods || []).map((p) => [p[0], p[1]]);
      const real = (d) => /^\d{4}-\d{2}-\d{2}$/.test(d) && !Number.isNaN(Date.parse(d + 'T00:00:00Z')) && new Date(d + 'T00:00:00Z').toISOString().slice(0, 10) === d;
      for (const [a, b] of clean.periods) if (!real(a) || !real(b) || a > b) bad('日期写法不对');
      if (clean.periods.length < 1 || clean.periods.length > 6) bad('没有时间段');
      if (clean.periods.length > 1) clean.by = clean.by.filter((d) => !['day', 'week', 'month', 'quarter', 'year'].includes(d));
      clean.order = ['high_first', 'low_first'].includes(intent.order) ? intent.order : null;
      clean.top = clean.order && Number.isInteger(intent.top) && intent.top >= 1 && intent.top <= 50 ? intent.top : null;
      if (!clean.by.length && clean.periods.length === 1) clean.order = clean.top = null;
      return clean;
    }

    const quoted = (values) => values.map((v) => `'${v}'`).join(', ');
    const total = (column) => (ROUNDED.includes(column) ? `round(sum(${column}), 2)` : `sum(${column})`);
    const parts = (m) => (m.den ? [m.num, m.den] : [m.num]);
    const limit = (intent) => (intent.top ? Math.max(intent.top, 5) : MAX_ROWS);

    function layout(intent) {
      const ids = intent.metrics;
      const keys = (intent.periods.length > 1 ? ['period'] : []).concat(intent.by);
      const used = [];
      for (const id of ids) {
        const m = metricOf(id);
        if (m.den) for (const column of parts(m)) if (!used.includes(column) && !ids.includes(column)) used.push(column);
      }
      return { keys, ids, used, columns: keys.concat(ids, used) };
    }

    function buildSql(raw) {
      const intent = check(raw);
      const { keys, ids, used } = layout(intent);
      const several = intent.periods.length > 1;
      const select = several ? ['p.period'] : [];
      for (const dim of intent.by) select.push(DIM_SQL[dim] === dim ? dim : `${DIM_SQL[dim]} AS ${dim}`);
      for (const id of ids) {
        const m = metricOf(id);
        select.push(m.den ? `sum(${m.num}) * 1.0 / nullif(sum(${m.den}), 0) AS ${id}` : `${total(m.num)} AS ${id}`);
      }
      for (const column of used) select.push(`${total(column)} AS ${column}`);
      let source = 'daily';
      const where = [];
      if (several) {
        const rows = intent.periods.map(([a, b]) => `('${a}/${b}', DATE '${a}', DATE '${b}')`).join(',\n              ');
        source += `\nJOIN (VALUES ${rows}) AS p(period, first_day, last_day)\n  ON order_date BETWEEN p.first_day AND p.last_day`;
      } else {
        const [a, b] = intent.periods[0];
        where.push(`order_date BETWEEN DATE '${a}' AND DATE '${b}'`);
      }
      if (intent.states.length) where.push(`state IN (${quoted(intent.states)})`);
      if (intent.regions.length) where.push(`region IN (${quoted(intent.regions)})`);
      if (intent.categories.length) where.push(`category IN (${quoted(intent.categories)})`);
      let sql = 'SELECT ' + select.join(',\n       ') + `\nFROM ${source}`;
      if (where.length) sql += '\nWHERE ' + where.join('\n  AND ');
      if (keys.length) {
        sql += '\nGROUP BY ' + keys.map((_, i) => i + 1).join(', ');
        if (intent.order) sql += `\nORDER BY ${ids[0]} ${intent.order === 'high_first' ? 'DESC' : 'ASC'} NULLS LAST, ` + keys.join(', ');
        else if (TIME_DIMS.includes(keys[0]) || keys[0] === 'period') sql += '\nORDER BY ' + keys.join(', ');
        else sql += `\nORDER BY ${ids[0]} DESC NULLS LAST, ` + keys.join(', ');
        sql += `\nLIMIT ${limit(intent)}`;
      }
      return sql;
    }

    // 在日汇总上直接加总，相当于执行上面那条 SQL
    function run(cube, raw) {
      const intent = check(raw);
      const { keys, ids, used, columns } = layout(intent);
      const several = intent.periods.length > 1;
      const need = unique(ids.flatMap((id) => parts(metricOf(id))));
      const groups = new Map();
      const allowed = (list, names) => (list.length ? names.map((n) => list.includes(n)) : null);
      const okState = allowed(intent.states, cube.stateNames);
      const okRegion = allowed(intent.regions, cube.regionNames);
      const okCategory = allowed(intent.categories, cube.categoryNames);
      intent.periods.forEach(([a, b]) => {
        const from = cube.dayIndex(a);
        const to = cube.dayIndex(b);
        const label = `${a}/${b}`;
        for (let i = cube.lowerBound(from); i < cube.rows && cube.day[i] <= to; i++) {
          if (okState && !okState[cube.state[i]]) continue;
          if (okRegion && !okRegion[cube.region[i]]) continue;
          if (okCategory && !okCategory[cube.category[i]]) continue;
          const key = several ? [label] : [];
          for (const dim of intent.by) key.push(cube.key(dim, i));
          const id = key.join('\u0001');
          let g = groups.get(id);
          if (!g) { g = { key, sum: need.map(() => 0) }; groups.set(id, g); }
          for (let k = 0; k < need.length; k++) g.sum[k] += cube.values[need[k]][i];
        }
      });
      if (!keys.length && !groups.size) return { intent, columns, rows: [columns.map(() => null)] };
      const value = (g, column) => { const s = g.sum[need.indexOf(column)]; return ROUNDED.includes(column) ? s / 100 : s; };
      const rows = Array.from(groups.values()).map((g) => g.key.concat(
        ids.map((id) => {
          const m = metricOf(id);
          if (!m.den) return value(g, m.num);
          return value(g, m.den) ? value(g, m.num) / value(g, m.den) : null;
        }),
        used.map((column) => value(g, column)),
      ));
      if (keys.length) {
        const at = keys.length;
        const text = (x, y) => { for (let k = 0; k < at; k++) if (x[k] !== y[k]) return x[k] < y[k] ? -1 : 1; return 0; };
        const down = !(intent.order === 'low_first');
        const number = (x, y) => {
          if (x[at] === y[at]) return 0;
          if (x[at] === null) return 1;
          if (y[at] === null) return -1;
          return down ? y[at] - x[at] : x[at] - y[at];
        };
        if (!intent.order && (TIME_DIMS.includes(keys[0]) || keys[0] === 'period')) rows.sort(text);
        else rows.sort((x, y) => number(x, y) || text(x, y));
      }
      return { intent, columns, rows: keys.length ? rows.slice(0, limit(intent)) : rows };
    }

    const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

    function fixed(x, digits) {
      const scale = 10 ** digits;
      const n = Math.floor(Math.abs(x) * scale + 0.5 + 1e-9);
      const whole = Math.floor(n / scale);
      const rest = n - whole * scale;
      const text = String(whole).replace(/\B(?=(\d{3})+(?!\d))/g, ',') + (digits ? '.' + String(rest).padStart(digits, '0') : '');
      return (x < 0 && n ? '-' : '') + text;
    }
    const fixedValue = (x, digits) => parseFloat(fixed(x, digits).replace(/,/g, ''));

    function show(value, m, lang) {
      if (value === null || value === undefined) return lang === 'zh' ? '没有数' : 'no value';
      if (m.unit === 'percent') return fixed(value * 100, m.digits) + '%';
      if (m.unit === 'days') return fixed(value, m.digits) + (lang === 'zh' ? ' 天' : ' days');
      if (m.unit === 'money') return lang === 'zh' ? fixed(value, m.digits) + ' 雷亚尔' : 'R$' + fixed(value, m.digits);
      return fixed(value, m.digits) + (lang === 'zh' ? ' 单' : ' orders');
    }

    function periodLabel(start, end, lang) {
      const [y1, m1, d1] = start.split('-').map(Number);
      const [y2, m2, d2] = end.split('-').map(Number);
      const zh = lang === 'zh';
      if (start === data.first && end === data.last) return zh ? `全部数据（${start} 至 ${end}）` : `all data (${start} to ${end})`;
      if (start === end) return zh ? `${y1} 年 ${m1} 月 ${d1} 日` : `${d1} ${MONTHS[m1 - 1]} ${y1}`;
      if (d1 === 1 && d2 === monthDays(y2, m2)) {
        if (y1 === y2 && m1 === 1 && m2 === 12) return zh ? `${y1} 年` : `${y1}`;
        if (y1 === y2 && ((m1 === 1 && m2 === 6) || (m1 === 7 && m2 === 12))) return zh ? `${y1} 年${m1 === 1 ? '上' : '下'}半年` : `the ${m1 === 1 ? 'first' : 'second'} half of ${y1}`;
        if (y1 === y2 && m2 - m1 === 2 && m1 % 3 === 1) return zh ? `${y1} 年第 ${m2 / 3} 季度` : `Q${m2 / 3} ${y1}`;
        if (y1 === y2 && m1 === m2) return zh ? `${y1} 年 ${m1} 月` : `${MONTHS[m1 - 1]} ${y1}`;
        if (y1 === y2) return zh ? `${y1} 年 ${m1} 月至 ${m2} 月` : `${MONTHS[m1 - 1]} to ${MONTHS[m2 - 1]} ${y1}`;
        return zh ? `${y1} 年 ${m1} 月至 ${y2} 年 ${m2} 月` : `${MONTHS[m1 - 1]} ${y1} to ${MONTHS[m2 - 1]} ${y2}`;
      }
      return zh ? `${start} 至 ${end}` : `${start} to ${end}`;
    }

    function keyLabel(dim, key, lang) {
      if (key === null) return lang === 'zh' ? '没有记录' : 'not recorded';
      const zh = lang === 'zh';
      if (dim === 'period') { const [a, b] = key.split('/'); return periodLabel(a, b, lang); }
      if (dim === 'month') { const [y, m] = key.split('-').map(Number); return zh ? `${y} 年 ${m} 月` : `${MONTHS[m - 1]} ${y}`; }
      if (dim === 'quarter') return zh ? `${key.slice(0, 4)} 年第 ${key[6]} 季度` : `Q${key[6]} ${key.slice(0, 4)}`;
      if (dim === 'year') return zh ? `${key} 年` : key;
      if (dim === 'day') return periodLabel(key, key, lang);
      if (dim === 'week') return zh ? `${key} 起的一周` : `week of ${key}`;
      return table[{ weekday: 'weekdays', region: 'regions', state: 'states', category: 'categories' }[dim]][key][lang];
    }

    function places(intent, lang) {
      const names = ['states', 'regions'].flatMap((kind) => intent[kind].map((v) => table[kind][v][lang]));
      const groups = intent.categories.map((v) => table.categories[v][lang]);
      const mark = lang === 'zh' ? '、' : ', ';
      const where = names.length ? names.join(mark) : lang === 'zh' ? '全国' : 'all of Brazil';
      if (!groups.length) return where;
      return lang === 'zh' ? `${where}，${groups.join(mark)}` : `${where}, ${groups.join(mark)}`;
    }

    const baseColumn = (m) => (m.den && m.den !== 'goods_value' ? m.den : null);

    function notes(intent, columns, rows, lang) {
      const out = [];
      const zh = lang === 'zh';
      if (intent.periods.some((p) => p[0] < data.full_from)) {
        out.push(zh ? `2016 年的数据不全，只有 ${data.early_orders} 单，不能代表平时。` : `Data for 2016 is incomplete (${data.early_orders} orders) and not representative.`);
      }
      if (intent.periods.some((p) => p[1] > data.full_to)) {
        out.push(zh ? `2018 年的数据只完整到 8 月，9 月以后只有 ${data.late_orders} 单。` : `Data for 2018 is complete only up to August; there are ${data.late_orders} orders after that.`);
      }
      if (intent.periods.length === 1 && !['by', 'states', 'regions', 'categories'].some((k) => intent[k].length)) {
        const before = previous(intent.periods[0][0], intent.periods[0][1]);
        if (before && before[0] < data.full_from && intent.periods[0][0] >= data.full_from) {
          const label = periodLabel(before[0], before[1], lang);
          out.push(zh ? `${label}的数据不全，没有拿来比。` : `Data for ${label} is incomplete, so there is no comparison with it.`);
        }
      }
      const small = data.small_sample;
      const keys = columns.slice(0, columns.indexOf(intent.metrics[0]));
      for (const id of intent.metrics) {
        const m = metricOf(id);
        const base = baseColumn(m);
        if (!base || !columns.includes(base)) continue;
        const at = columns.indexOf(base);
        const thin = rows.filter((r) => (r[at] || 0) < small);
        if (!thin.length) continue;
        const unit = base === 'reviews' ? ['条评价', 'reviews'] : ['单', 'orders'];
        const count = (r) => fixed(r[at] || 0, 0);
        if (!keys.length) {
          out.push(zh ? `${m.zh}：只有 ${count(thin[0])} ${unit[0]}，样本太少，数字不稳。` : `${m.en}: only ${count(thin[0])} ${unit[1]}, too few for a stable figure.`);
          continue;
        }
        const name = (r) => keys.map((k, i) => keyLabel(k, r[i], lang)).join(' ');
        const listed = thin.slice(0, 3).map((r) => `${name(r)} ${count(r)} ${zh ? unit[0] : unit[1]}`);
        out.push(zh ? `${m.zh}：样本太少，数字不稳的有${spaced(listed.join('、'))}${thin.length > 3 ? `，共 ${thin.length} 组` : ''}。`
          : `${m.en}: too few cases for a stable figure: ${listed.join(', ')}${thin.length > 3 ? ` (${thin.length} groups in all)` : ''}.`);
      }
      return out;
    }

    function fullBuckets(dim, rows) {
      const between = (a, b) => rows.filter((r) => r[0] >= a && r[0] <= b);
      if (dim === 'month') return between(data.full_from.slice(0, 7), data.full_to.slice(0, 7));
      if (dim === 'quarter') return between('2017-Q1', '2018-Q2');
      if (dim === 'year') return rows.filter((r) => r[0] === '2017' || r[0] === '2018');
      if (dim === 'day' || dim === 'week') return between(data.full_from, data.full_to);
      return rows;
    }

    function gapText(now, old, m, lang) {
      const zh = lang === 'zh';
      const up = now - old > 0;
      if (m.unit === 'percent') {
        const size = fixed(Math.abs(fixedValue(now * 100, m.digits) - fixedValue(old * 100, m.digits)), m.digits);
        if (/^[0.,]*$/.test(size)) return zh ? '一样' : 'the same';
        return zh ? `${up ? '高' : '低'} ${size} 个百分点` : `${size} percentage points ${up ? 'higher' : 'lower'}`;
      }
      if (m.unit === 'days') {
        const size = fixed(Math.abs(fixedValue(now, 1) - fixedValue(old, 1)), 1);
        if (/^[0.,]*$/.test(size)) return zh ? '一样' : 'the same';
        return zh ? `${up ? '多' : '少'} ${size} 天` : `${size} days ${up ? 'longer' : 'shorter'}`;
      }
      if (!old) return '';
      const size = fixed((Math.abs(now - old) / old) * 100, 1);
      if (/^[0.,]*$/.test(size)) return zh ? '基本一样' : 'about the same';
      const [more, less] = m.den ? ['高', '低'] : ['多', '少'];
      return zh ? `${up ? more : less} ${size}%` : `${size}% ${up ? 'higher' : 'lower'}`;
    }

    function extreme(order, m, lang) {
      const kind = m.unit === 'days' ? 'days' : m.den === null ? 'total' : 'rate';
      const word = { zh: { days: ['最长', '最短'], total: ['最多', '最少'], rate: ['最高', '最低'] }, en: { days: ['longest', 'shortest'], total: ['highest', 'lowest'], rate: ['highest', 'lowest'] } };
      return word[lang][kind][order === 'high_first' ? 0 : 1];
    }

    const spaced = (text) => (/^\d/.test(text) ? ' ' + text : text);

    const tight = (text) => (/[\u4e00-\u9fff]$/.test(text) ? text : text + ' ');

    function withLate(value, m, lang) {
      const text = show(value, m, lang);
      if (m.id === 'on_time_rate' && value !== null) {
        const late = fixed(100 - fixedValue(value * 100, 1), 1);
        return lang === 'zh' ? `${text}（${late}% 晚到）` : `${text} (${late}% late)`;
      }
      return text;
    }

    // 一个比例，后面写上是多少单，免得人再去算。准时率写晚到了多少
    function withCount(row, columns, m, lang) {
      const zh = lang === 'zh';
      const value = row[columns.indexOf(m.id)];
      const base = baseColumn(m);
      if (m.unit !== 'percent' || !base || value === null) return show(value, m, lang);
      const part = row[columns.indexOf(m.num)];
      const whole = row[columns.indexOf(base)];
      const unit = base === 'reviews' ? ['条', 'reviews'] : ['单', 'orders'];
      const late = m.id === 'on_time_rate';
      const text = withLate(value, m, lang);
      const n = fixed(late ? whole - part : part, 0);
      if (late) return zh ? `${text.slice(0, -1)}，共 ${n} 单）` : `${text.slice(0, -1)}, ${n} orders)`;
      return zh ? `${text}（${n} ${unit[0]}）` : `${text} (${n} ${unit[1]})`;
    }

    function previous(a, b) {
      const [y1, m1, d1] = a.split('-').map(Number);
      const [y2, m2, d2] = b.split('-').map(Number);
      if (d1 !== 1 || d2 !== monthDays(y2, m2)) return null;
      const months = (y2 - y1) * 12 + m2 - m1 + 1;
      if (![1, 3, 6, 12].includes(months) || (m1 - 1) % months) return null;
      const start = y1 * 12 + m1 - 1 - months;
      const end = start + months - 1;
      const ys = Math.floor(start / 12);
      const ye = Math.floor(end / 12);
      const ms = (start % 12) + 1;
      const me = (end % 12) + 1;
      return [`${ys}-${pad(ms)}-01`, `${ye}-${pad(me)}-${pad(monthDays(ye, me))}`];
    }

    function reference(cube, intent) {
      if (intent.periods.length !== 1) return null;
      const wide = { ...intent, states: [], regions: [], categories: [], by: [], order: null, top: null };
      if (intent.states.length || intent.regions.length || intent.categories.length || intent.by.length) {
        const r = run(cube, wide);
        return { kind: 'nation', sql: buildSql(wide), row: r.rows[0], columns: r.columns, period: intent.periods[0] };
      }
      const [a, b] = intent.periods[0];
      const before = previous(a, b);
      if (!before || before[0] < data.full_from || b > data.full_to) return null;
      const earlier = { ...wide, periods: [before] };
      const r = run(cube, earlier);
      return { kind: 'before', sql: buildSql(earlier), row: r.rows[0], columns: r.columns, period: before };
    }

    // 句子开头的范围。按州比较时，州名后面会列出来，开头就不重复
    function leadScope(intent, keys, lang) {
      const rest = { ...intent };
      if (keys.includes('state')) rest.states = [];
      if (keys.includes('region')) rest.regions = [];
      if (keys.includes('category')) rest.categories = [];
      const narrowed = rest.states.length + rest.regions.length + rest.categories.length > 0;
      return narrowed || !keys.length || (keys.length === 1 && keys[0] === 'period') ? places(rest, lang) : '';
    }

    function facts(cube, intent, columns, rows, ref, lang) {
      const zh = lang === 'zh';
      const out = [];
      const keys = columns.slice(0, columns.indexOf(intent.metrics[0]));
      const scope = leadScope(intent, keys, lang);
      const when = intent.periods.map(([a, b]) => periodLabel(a, b, lang)).join(zh ? '、' : ' and ');
      for (const id of intent.metrics) {
        const m = metricOf(id);
        const at = columns.indexOf(id);
        const name = m[lang];
        const lead = zh ? (scope ? `${when}，${scope}的${name}` : `${when}，${name}`) : scope ? `${name}, ${scope}, ${when}` : `${name}, ${when}`;
        const ratio = m.den !== null;
        if (!keys.length) {
          const value = rows[0][at];
          let text = zh ? `${lead}是 ${withCount(rows[0], columns, m, lang)}` : `${lead}: ${withCount(rows[0], columns, m, lang)}`;
          const base = baseColumn(m);
          if (base) {
            const n = fixed(rows[0][columns.indexOf(base)] || 0, 0);
            const what = base === 'reviews' ? ['条评价', 'reviews'] : ['单', 'orders'];
            text += zh ? `，按 ${n} ${what[0]}算` : `, based on ${n} ${what[1]}`;
          }
          out.push(text);
          if (ref && value !== null) {
            const old = ref.row[ref.columns.indexOf(id)];
            if (old !== null && ref.kind === 'before') {
              const label = periodLabel(ref.period[0], ref.period[1], lang);
              out.push(zh ? `${label}是 ${show(old, m, lang)}，这次${gapText(value, old, m, lang)}` : `${label}: ${show(old, m, lang)}; this period is ${gapText(value, old, m, lang)}`);
            } else if (old !== null && ratio) {
              out.push(zh ? `同期全国是 ${show(old, m, lang)}，这里${gapText(value, old, m, lang)}` : `all of Brazil in the same period: ${show(old, m, lang)}; this one is ${gapText(value, old, m, lang)}`);
            } else if (old) {
              const share = fixed((value / old) * 100, 1);
              out.push(zh ? `占同期全国的 ${share}%` : `${share}% of all of Brazil in the same period`);
            }
          }
          continue;
        }
        if (keys.length === 1 && keys[0] === 'period') {
          const label = (r) => keyLabel('period', r[0], lang);
          const listed = rows.map((r) => (zh ? `${label(r)}是 ${show(r[at], m, lang)}` : `${label(r)}: ${show(r[at], m, lang)}`));
          out.push((zh ? `${scope}的${name}：` : `${name}, ${scope}: `) + listed.join(zh ? '；' : '; '));
          if (rows.length === 2 && rows[0][at] !== null && rows[1][at] !== null) {
            const gap = gapText(rows[1][at], rows[0][at], m, lang);
            out.push(zh ? `后一段比前一段${gap}` : `the later period is ${gap}`);
          }
          continue;
        }
        let here = rows;
        let subAt = at;
        let dim = keys[0];
        if (keys.length > 1) {
          const group = keys.find((k) => k !== 'period' && !TIME_DIMS.includes(k));
          if (!group) continue;
          if (intent.periods.length > 1) {
            // 几段时间、几个地方一起比：一段时间说一句
            for (const period of intent.periods) {
              const sub = run(cube, { ...intent, metrics: [id], by: [group], periods: [period], order: 'high_first', top: 50 });
              const label = periodLabel(period[0], period[1], lang);
              const start = zh ? `${label}，${scope ? `${scope}的${name}` : name}` : `${name}, ${scope ? scope + ', ' : ''}${label}`;
              out.push(...highLow(start, sub.rows, group, sub.columns.indexOf(id), m, lang));
            }
            continue;
          }
          const sub = run(cube, { ...intent, metrics: [id], by: [group], order: 'high_first', top: 50 });
          here = sub.rows;
          subAt = sub.columns.indexOf(id);
          dim = group;
        }
        let have = here.filter((r) => r[subAt] !== null);
        if (!have.length) continue;
        if (['day', 'week', 'month', 'quarter', 'year'].includes(dim)) { const full = fullBuckets(dim, have); if (full.length) have = full; }
        const say = (r) => (zh ? `${keyLabel(dim, r[0], lang)}（${show(r[subAt], m, lang)}）` : `${keyLabel(dim, r[0], lang)} (${show(r[subAt], m, lang)})`);
        if (intent.order && keys.length === 1) {
          const word = extreme(intent.order, m, lang);
          const named = have.slice(0, intent.top || have.length);
          let text;
          if (named.length === 1) {
            text = zh ? `${lead}${word}的是${spaced(say(named[0]))}` : `${lead}: ${word} is ${say(named[0])}`;
            if (have.length > 1) text += zh ? `，其次是${spaced(say(have[1]))}` : `, followed by ${say(have[1])}`;
          } else {
            text = zh ? `${lead}${word}的依次是` + spaced(named.map(say).join('、')) : `${lead}, ${word} first: ` + named.map(say).join(', ');
          }
          out.push(text);
        } else {
          out.push(...highLow(lead, have, dim, subAt, m, lang));
          if (have.length > 1 && ['month', 'quarter', 'year'].includes(dim)) {
            const a = have[0];
            const b = have[have.length - 1];
            out.push(zh ? `从${spaced(keyLabel(dim, a[0], lang))}到${spaced(keyLabel(dim, b[0], lang))}，由 ${tight(show(a[subAt], m, lang))}变成 ${show(b[subAt], m, lang)}`
              : `from ${keyLabel(dim, a[0], lang)} to ${keyLabel(dim, b[0], lang)} it went from ${show(a[subAt], m, lang)} to ${show(b[subAt], m, lang)}`);
          }
        }
        if (ref && ratio && ref.kind === 'nation') {
          const old = ref.row[ref.columns.indexOf(id)];
          if (old !== null) out.push(zh ? `同期全国平均是 ${show(old, m, lang)}` : `all of Brazil in the same period: ${show(old, m, lang)}`);
        }
      }
      return out;
    }

    // 一组数里最高的和最低的，写成一句
    function highLow(lead, rows, dim, at, m, lang) {
      const zh = lang === 'zh';
      const have = rows.filter((r) => r[at] !== null).map((r, i) => [r, i]).sort((x, y) => x[0][at] - y[0][at] || x[1] - y[1]).map((x) => x[0]);
      if (!have.length) return [];
      const say = (r) => (zh ? `${keyLabel(dim, r[0], lang)}（${show(r[at], m, lang)}）` : `${keyLabel(dim, r[0], lang)} (${show(r[at], m, lang)})`);
      if (have.length === 1) return [zh ? `${lead}：${say(have[0])}` : `${lead}: ${say(have[0])}`];
      const top = extreme('high_first', m, lang);
      const low = extreme('low_first', m, lang);
      const last = have[have.length - 1];
      return [zh ? `${lead}${top}的是${spaced(say(last))}，${low}的是${spaced(say(have[0]))}` : `${lead}: ${top} is ${say(last)}, ${low} is ${say(have[0])}`];
    }

    function sentence(list, lang) {
      if (!list.length) return lang === 'zh' ? '结果见下面的表。' : 'The result is in the table below.';
      if (lang === 'zh') return list.slice(0, 3).join('；') + '。';
      const text = list.slice(0, 3).join('; ') + '.';
      return text[0].toUpperCase() + text.slice(1);
    }

    function respond(cube, raw, lang) {
      const intent = check(raw);
      const { columns, rows } = run(cube, intent);
      const sql = buildSql(intent);
      const first = columns.indexOf(intent.metrics[0]);
      if (!rows.length || rows.every((r) => r.slice(first, first + intent.metrics.length).every((v) => v === null))) return { kind: 'no_data', topic: 'empty', intent, sql };
      const ref = reference(cube, intent);
      const list = facts(cube, intent, columns, rows, ref, lang);
      return {
        kind: 'answer', intent, sql, columns, rows, reference_sql: ref ? ref.sql : null,
        scope: places(intent, lang), period: intent.periods.map(([a, b]) => periodLabel(a, b, lang)),
        definitions: intent.metrics.map((id) => { const m = metricOf(id); return { id, name: m[lang], text: m[`def_${lang}`], formula: m[`formula_${lang}`], owner: m.owner }; }),
        notes: notes(intent, columns, rows, lang), facts: list, sentence: sentence(list, lang),
      };
    }

    return { check, buildSql, run, respond, show, fixed, periodLabel, keyLabel, places, layout };
  }
});
