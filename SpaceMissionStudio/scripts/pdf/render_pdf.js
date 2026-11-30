// SpaceMissionStudio: print one HTML file to PDF with Chromium (Playwright).
// SPDX-License-Identifier: EUPL-1.2
//
// Called by scripts/build_pdf_docs.py (decision PDF-1):
//
//     node scripts/pdf/render_pdf.js PAGE.html OUT.pdf
//
// The page sets its own paper size, margins, running header and footer
// with CSS paged media (@page and its margin boxes). The PDF gets the
// document outline (bookmarks, from the headings) and tags. Only file:
// and data: URLs load: every other request is refused, so a build never
// uses the network. The exit status is 1 when a font of the page does not
// load or Chromium fails.

const path = require('path');
const { pathToFileURL } = require('url');

let chromium;
try {
  ({ chromium } = require('playwright'));
} catch (error) {
  console.error('render_pdf.js: the Node package "playwright" is missing ' +
                '(install it with npm and its Chromium with "npx playwright install chromium")');
  process.exit(2);
}

async function main() {
  const [htmlPath, pdfPath] = process.argv.slice(2);
  if (!htmlPath || !pdfPath) {
    console.error('usage: node render_pdf.js PAGE.html OUT.pdf');
    return 2;
  }
  const browser = await chromium.launch();
  try {
    const context = await browser.newContext();
    await context.route('**/*', (route) => {
      const url = route.request().url();
      return url.startsWith('file:') || url.startsWith('data:') ? route.continue() : route.abort();
    });
    const page = await context.newPage();
    const failed = [];
    page.on('requestfailed', (request) => failed.push(request.url()));
    await page.goto(pathToFileURL(path.resolve(htmlPath)).href, { waitUntil: 'load' });
    await page.emulateMedia({ media: 'print' });
    const fonts = await page.evaluate(async () => {
      await document.fonts.ready;
      return Array.from(document.fonts).map((face) => `${face.family} ${face.weight} ${face.status}`);
    });
    const broken = fonts.filter((face) => !face.endsWith(' loaded') && !face.endsWith(' unloaded'));
    if (broken.length || failed.length) {
      console.error(`render_pdf.js: not loaded: ${broken.concat(failed).join(', ')}`);
      return 1;
    }
    await page.pdf({
      path: pdfPath,
      preferCSSPageSize: true,
      printBackground: true,
      outline: true,
      tagged: true,
    });
    return 0;
  } finally {
    await browser.close();
  }
}

main().then((status) => process.exit(status), (error) => {
  console.error(`render_pdf.js: ${error.message}`);
  process.exit(1);
});
