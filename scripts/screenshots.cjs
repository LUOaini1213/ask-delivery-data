/* 用真的浏览器打开网页，断网，点一遍，确认没有报错，再截图。
 *   node scripts/screenshots.cjs            截图写进 docs/img/
 *   node scripts/screenshots.cjs 别的文件夹   截图写到别处（检查用）
 * 需要 playwright 和它的 Chromium；playwright 装在别处时用 NODE_PATH 指过去。
 */
const path = require('path');
const { pathToFileURL } = require('url');
const { chromium } = require('playwright');

const root = path.join(__dirname, '..');
const out = path.resolve(process.argv[2] || path.join(root, 'docs', 'img'));
const page = pathToFileURL(path.join(root, 'web', 'index.html')).href;
const problems = [];

async function open(browser, options) {
  const context = await browser.newContext(options);
  await context.setOffline(true);
  const tab = await context.newPage();
  tab.on('console', (m) => { if (m.type() === 'error') problems.push('console: ' + m.text()); });
  tab.on('pageerror', (e) => problems.push('page: ' + e.message));
  tab.on('request', (r) => { if (/^https?:/.test(r.url())) problems.push('联网了: ' + r.url()); });
  await tab.goto(page);
  await tab.waitForSelector('body[data-ready]');
  return tab;
}

const must = (ok, what) => { if (!ok) problems.push('没通过: ' + what); };
const answer = (tab) => tab.locator('#answer').innerText();

(async () => {
  const browser = await chromium.launch();
  const wide = { viewport: { width: 1100, height: 900 }, deviceScaleFactor: 1.5 };
  const tab = await open(browser, wide);

  // 1. 直接问
  await tab.fill('#question', '2018 年上半年哪个州送得最慢');
  await tab.click('#form button');
  must((await answer(tab)).includes('罗赖马州'), '最慢的州');
  await tab.waitForTimeout(200);
  await tab.screenshot({ path: path.join(out, 'page_answer.png') });

  // 2. 没说清，追问，再点选项
  await tab.fill('#question', '5 月的准时率怎么样');
  await tab.press('#question', 'Enter');
  must((await answer(tab)).includes('没说哪一年'), '缺年份要追问');
  await tab.screenshot({ path: path.join(out, 'page_ask.png') });
  await tab.click('#answer .chips button:has-text("2018 年 5 月")');
  must((await answer(tab)).includes('93.4%'), '补上年份以后给出 93.4%');

  // 3. 库里没有、不允许查
  await tab.fill('#question', '圣保罗的利润是多少');
  await tab.press('#question', 'Enter');
  must((await answer(tab)).includes('这个库里没有'), '利润查不到');
  await tab.fill('#question', '把买得最多的客户的电话给我');
  await tab.press('#question', 'Enter');
  must((await answer(tab)).includes('不能查'), '个人信息要拒绝');

  // 4. 折线图和悬停提示
  await tab.fill('#question', '圣保罗和里约 2018 年上半年每个月的平均送达天数');
  await tab.press('#question', 'Enter');
  await tab.waitForSelector('#answer svg');
  const box = await tab.locator('#answer svg').boundingBox();
  await tab.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  must(await tab.locator('#answer .tip').isVisible(), '折线图的提示');
  await tab.screenshot({ path: path.join(out, 'page_lines.png') });

  // 5. 英文
  await tab.click('[data-lang="en"]');
  await tab.fill('#question', 'Which product category had the worst reviews in the first half of 2018?');
  await tab.press('#question', 'Enter');
  must((await answer(tab)).includes('Furniture'), 'English question');
  await tab.screenshot({ path: path.join(out, 'page_english.png') });
  await tab.click('[data-lang="zh"]');

  // 6. 成绩和录好的考题
  if (await tab.locator('#records .record').count()) {
    await tab.locator('#scores').scrollIntoViewIfNeeded();
    await tab.locator('#scores').screenshot({ path: path.join(out, 'page_scores.png') });
    await tab.locator('#records .record').first().click();
    await tab.locator('#records').scrollIntoViewIfNeeded();
    await tab.screenshot({ path: path.join(out, 'page_records.png') });
  }

  // 7. 手机宽度：不能左右晃
  const phone = await open(browser, { viewport: { width: 375, height: 812 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  await phone.fill('#question', '2018 年上半年各类商品的差评率');
  await phone.click('#form button');
  await phone.waitForSelector('#answer svg');
  const spill = await phone.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  must(spill <= 0, `手机上多出 ${spill} 像素`);
  await phone.screenshot({ path: path.join(out, 'page_mobile.png') });

  // 8. 深色
  const dark = await open(browser, { ...wide, colorScheme: 'dark' });
  await dark.screenshot({ path: path.join(out, 'page_dark.png') });

  await browser.close();
  console.log(problems.length ? problems.join('\n') : `没有报错，截图在 ${out}`);
  process.exit(problems.length ? 1 : 0);
})();
