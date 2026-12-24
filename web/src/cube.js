/* 解开网页里那一小包日汇总（格式见 src/askdata/cube.py）。 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.AskCube = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const DAY = 86400000;

  return function decode(bytes) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const size = view.getUint32(0, true);
    const head = JSON.parse(new TextDecoder().decode(bytes.subarray(4, 4 + size)));
    let at = 4 + size;
    const read = (Kind) => {
      const out = new Kind(head.rows);
      for (let i = 0; i < head.rows; i++) {
        let value = 0;
        let scale = 1;
        let byte;
        do { byte = bytes[at++]; value += (byte & 127) * scale; scale *= 128; } while (byte & 128);
        out[i] = value;
      }
      return out;
    };
    const day = read(Int32Array);
    for (let i = 1; i < head.rows; i++) day[i] += day[i - 1];
    const state = read(Uint8Array);
    const category = read(Uint8Array);
    const region = state.map((s) => head.region_of_state[s]);
    const values = {};
    for (const name of head.columns) values[name] = read(Float64Array);

    const start = Date.parse(head.first + 'T00:00:00Z');
    const labels = new Map(); // 一天一次，免得每行都算日期
    const labelOf = (dim, d) => {
      const id = dim + d;
      let text = labels.get(id);
      if (text !== undefined) return text;
      const date = new Date(start + d * DAY);
      const iso = date.toISOString().slice(0, 10);
      const weekday = date.getUTCDay() || 7;
      if (dim === 'day') text = iso;
      else if (dim === 'week') text = new Date(start + (d - weekday + 1) * DAY).toISOString().slice(0, 10);
      else if (dim === 'month') text = iso.slice(0, 7);
      else if (dim === 'quarter') text = `${iso.slice(0, 4)}-Q${Math.floor(date.getUTCMonth() / 3) + 1}`;
      else if (dim === 'year') text = iso.slice(0, 4);
      else text = String(weekday);
      labels.set(id, text);
      return text;
    };
    return {
      rows: head.rows, day, state, region, category, values,
      stateNames: head.states, regionNames: head.regions, categoryNames: head.categories,
      dayIndex: (iso) => Math.round((Date.parse(iso + 'T00:00:00Z') - start) / DAY),
      lowerBound(d) { let a = 0; let b = head.rows; while (a < b) { const m = (a + b) >> 1; if (day[m] < d) a = m + 1; else b = m; } return a; },
      key(dim, i) {
        if (dim === 'state') return head.states[state[i]];
        if (dim === 'region') return head.regions[region[i]];
        if (dim === 'category') return head.categories[category[i]];
        return labelOf(dim, day[i]);
      },
    };
  };
});
