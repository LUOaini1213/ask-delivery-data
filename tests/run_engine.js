/* 给测试用：从标准输入读问题，用网页的引擎答一遍，结果写到标准输出。
 * 输入 {config, cube（文件路径）, questions: [...], intents: [{intent, lang}]}
 */
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const create = require(path.join(__dirname, '..', 'web', 'src', 'engine.js'));
const decode = require(path.join(__dirname, '..', 'web', 'src', 'cube.js'));

const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const engine = create(input.config);
const cube = decode(new Uint8Array(zlib.gunzipSync(fs.readFileSync(input.cube))));
const out = { questions: [], intents: [] };
for (const q of input.questions || []) {
  const lang = engine.language(q);
  const parsed = engine.parse(q);
  out.questions.push({ lang, parsed, answer: parsed.kind === 'answer' ? engine.respond(cube, parsed, lang) : null });
}
for (const item of input.intents || []) out.intents.push(engine.respond(cube, item.intent, item.lang));
process.stdout.write(JSON.stringify(out));
