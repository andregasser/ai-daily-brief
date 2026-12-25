// Serve the repository first. Run with Playwright installed.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const base = process.env.BRIEF_URL || 'http://127.0.0.1:8766/';
const date = process.env.BRIEF_DATE || '2026-09-24';
const covers = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/covers.json'), 'utf8'));
const newsletter = covers[date]?.layout === 'newsletter';
const digest = covers[date]?.layout === 'digest';
const hasIllustration = !!covers[date]?.illustration;
(async () => {
  const browser = await chromium.launch({headless:true});
  try {
    const page = await browser.newPage({reducedMotion:'reduce'});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    for (const width of [1280, 390, 320]) {
      await page.setViewportSize({width,height:1000});
      for (const lang of ['de','en']) {
        await page.goto(`${base}?date=${date}&lang=${lang}#brief`);
        await page.waitForSelector('#brief-content[aria-busy="false"] .story');
        if (newsletter) {
          assert.equal(await page.getByRole('heading', {level:1}).textContent(), 'AI Daily Brief');
          assert.ok(await page.locator('#edition').evaluate(el => el.offsetHeight <= 1));
          assert.ok(await page.locator('#hero-date').isVisible());
          assert.match(await page.locator('#edition-label').textContent(), /Lesezeit|min read/);
          assert.equal(await page.locator('.cover-action').isVisible(), false);
          assert.equal(await page.locator('.executive, .news-lead, .section-intro').count(), 0);
          for (const [kind, de, en] of [
            ['models', 'Modelle & Plattformen', 'Models & Platforms'],
            ['business', 'Business & Politik', 'Business & Policy'],
          ]) {
            const section = page.locator('.news-' + kind);
            if (await section.count()) {
              assert.equal(await section.locator('h2 .chapter-title').innerText(), lang === 'de' ? de : en);
            }
          }
          const security = page.locator('.news-security');
          assert.equal(await page.locator('h2#ai-security').count(), await security.count());
          if (await security.count()) {
            assert.match(await security.locator('h2#ai-security').innerText(), /AI Security/);
            const count = await security.locator('.story').count();
            assert.ok(count > 0 && count <= 4);
            assert.equal(await security.locator('.story p strong[data-security-type]').count(), count);
          }
          const stories = page.locator('.news-item .story');
          const total = await stories.count();
          assert.ok(total >= 3 && total <= 16);
          assert.ok(await stories.evaluateAll(items => items.every(item =>
            item.querySelector('h3 a')?.href === item.querySelector('.sources a').href)));
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
        } else if (digest) {
          assert.equal(await page.locator('#cover-title').textContent(), 'AI Daily Brief');
          assert.equal(await page.locator('.cover-action').isVisible(), false);
          assert.equal(await page.locator('.digest-content .section-intro, .briefing-intro, .editorial-callout').count(), 0);
          assert.equal(await page.locator('.news-lead .story').count(), 1);
          if (hasIllustration) {
            await page.waitForFunction(() => document.querySelector('.news-lead .lead-illustration img')?.naturalWidth > 0);
          }
          const links = page.locator('.executive a');
          assert.ok([3, 4].includes(await links.count()));
          for (let i = 0; i < await links.count(); i++) {
            await links.nth(i).click();
            assert.equal(new URL(page.url()).hash, '#story-' + (i + 1));
            await page.waitForFunction(() => {
              const rect = document.querySelector(':target .story h3')?.getBoundingClientRect();
              return rect?.top >= document.querySelector('.topbar').getBoundingClientRect().bottom && rect.top < innerHeight;
            });
          }
        } else if (hasIllustration) {
          await page.waitForFunction(() => document.querySelector('.lead-illustration img')?.naturalWidth > 0);
          assert.ok(await page.locator('#back-to-cover').isVisible());
          await page.locator('#back-to-cover').click();
          await page.waitForFunction(() => {
            const rect = document.querySelector('.lead-illustration img').getBoundingClientRect();
            return location.hash === '#edition' && rect.top < innerHeight && rect.bottom > 0;
          });
        } else {
          assert.equal(await page.locator('.lead-illustration').count(), 0);
          assert.equal(await page.locator('#back-to-cover').isVisible(), false);
          await page.locator('.topbar a[href="#edition"]').click();
        }
        if (!digest && !newsletter) {
          await page.locator('.cover-action').click();
          assert.equal(new URL(page.url()).hash, '#brief');
        }
        await page.locator('.topbar a[href="#edition"]').click();
        await page.waitForFunction(() => location.hash === '#edition' && document.querySelector('#edition').getBoundingClientRect().top >= 0);
        await page.locator('.topbar a[href*="archive.html"]').click();
        await page.waitForSelector('#archive-list[aria-busy="false"] .archive-card');
        assert.ok(new URL(page.url()).pathname.endsWith('/archive.html'));
        assert.equal(new URL(page.url()).searchParams.get('lang'), lang);
        const archiveLink = page.locator('.archive-card').filter({has:page.locator('.archive-date', {hasText:date})}).first();
        assert.equal(new URL(await archiveLink.getAttribute('href'),base).hash, '#edition');
        await archiveLink.click();
        await page.waitForSelector('#brief-content[aria-busy="false"] .story');
        await page.waitForFunction(withImage => (!withImage || document.querySelector('.lead-illustration img')?.naturalWidth > 0) && document.querySelector('#edition').getBoundingClientRect().top >= 0, hasIllustration);
        if(width === 1280 && lang === 'de') await page.screenshot({path:'/tmp/ai-brief-cover-visible.png'});
        console.log(`${lang}/${width}: ${hasIllustration ? 'image loads' : 'text-only cover'}; edition menu and archive open the cover.`);
      }
    }
    await page.goto(`${base}?date=2026-09-10&lang=de#edition`);
    await page.waitForSelector('#brief-content[aria-busy="false"] .story');
    assert.equal(await page.locator('.lead-illustration').count(),0);
    assert.equal(await page.locator('#back-to-cover').isVisible(),false);
    assert.deepEqual(errors,[]);
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exit(1)});
