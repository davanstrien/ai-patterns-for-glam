#!/usr/bin/env node
/**
 * Build an accessible, tagged PDF snapshot from any rendered Quarto HTML book
 * (live URL or local `quarto preview` / HTTP server).
 *
 * Why HTML -> Chrome instead of Quarto LaTeX:
 *   - Preserves browser-rendered Mermaid diagrams and Observable JS cells.
 *   - Produces a single tagged PDF with document outline/bookmarks via Chrome CDP
 *     (merging per-page PDFs with pdfunite/qpdf strips accessibility tags).
 *   - Auto-downsamples oversized raster images before printing so the PDF stays
 *     emailable (~5 MB) without post-print Ghostscript compression stripping tags.
 *
 * Requirements:
 *   - Node 18+
 *   - playwright-core (installed locally, or run via: npx -p playwright-core node scripts/build_pdf.mjs)
 *   - Google Chrome / Chromium (auto-detected, or set CHROME_PATH)
 *   - Optional: ImageMagick (`magick`) for auto-downsampling large images, `exiftool` for PDF/XMP metadata
 *
 * Usage:
 *   node scripts/build_pdf.mjs [options]
 *
 * Options:
 *   --base-url <url>      Book root URL (default: https://danielvanstrien.xyz/ai-patterns-for-glam/)
 *   --out <path>          Output PDF path (default: ./AI-Design-Patterns-for-Information-Professionals.pdf)
 *   --alt-map <path>      JSON file mapping image/diagram suffixes to alt text
 *   --exclude <csv>       Comma-separated URL suffixes to omit (e.g. planned stub chapters)
 *   --max-bytes <n>       Downsample fetched images larger than N bytes (default: 600000)
 *   --max-px <n>          Max longest side in px when downsampling (default: 1200)
 *   --title <str>         Override PDF document Title (default: extracted from book HTML)
 *   --author <str>        Override PDF Author / Creator (default: extracted from book HTML)
 *   --subject <str>       PDF Subject metadata
 *   --keywords <str>      PDF Keywords metadata
 *   --license <str>       Rights / licence text for XMP Rights
 *   --license-short <str> Short licence text for PDF running footer
 *   --license-url <url>   Licence URL for XMP-cc:License / WebStatement
 *   --no-exiftool         Skip exiftool metadata step
 *   --keep-html <path>    Save stitched HTML for debugging
 *   --help                Show this message
 */

import { createRequire } from 'module';
import { execFileSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));

const args = process.argv.slice(2);
if (args.includes('--help') || args.includes('-h')) {
  console.log(fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').match(/\/\*\*[\s\S]*?\*\//)[0]);
  process.exit(0);
}

function getArg(flag, fallback = null) {
  const idx = args.indexOf(flag);
  return idx !== -1 && args[idx + 1] && !args[idx + 1].startsWith('--') ? args[idx + 1] : fallback;
}

const BASE_URL = getArg('--base-url', 'https://danielvanstrien.xyz/ai-patterns-for-glam/').replace(/\/?$/, '/');
const OUT_PDF = path.resolve(getArg('--out', 'AI-Design-Patterns-for-Information-Professionals.pdf'));
const DEFAULT_ALT_MAP = path.join(__dirname, 'pdf-alt-text.json');
const ALT_MAP_PATH = getArg('--alt-map', fs.existsSync(DEFAULT_ALT_MAP) ? DEFAULT_ALT_MAP : null);
const EXCLUDE_LIST = (getArg('--exclude', '') || '').split(',').map((s) => s.trim()).filter(Boolean);
const MAX_IMAGE_BYTES = Number(getArg('--max-bytes', '600000'));
const MAX_IMAGE_PX = Number(getArg('--max-px', '1200'));
const KEEP_HTML = getArg('--keep-html', null);
const SKIP_EXIFTOOL = args.includes('--no-exiftool');

const META_OVERRIDES = {
  title: getArg('--title', null),
  author: getArg('--author', null),
  subject: getArg(
    '--subject',
    'Practical AI design patterns for libraries, archives, museums and other information professionals'
  ),
  keywords: getArg(
    '--keywords',
    'AI, machine learning, GLAM, libraries, information professionals, National Library of Scotland'
  ),
  license: getArg('--license', 'Licensed under Creative Commons Attribution 4.0 International (CC BY 4.0)'),
  licenseShort: getArg('--license-short', 'Licensed under CC BY 4.0'),
  licenseUrl: getArg('--license-url', 'https://creativecommons.org/licenses/by/4.0/'),
};

function commandExists(cmd) {
  try {
    execFileSync('which', [cmd], { stdio: 'ignore' });
    return true;
  } catch {
    return false;
  }
}

function findChrome() {
  if (process.env.CHROME_PATH && fs.existsSync(process.env.CHROME_PATH)) {
    return process.env.CHROME_PATH;
  }
  const candidates = [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ];
  for (const p of candidates) {
    if (fs.existsSync(p)) return p;
  }
  return undefined;
}

function loadPlaywright() {
  for (const mod of ['playwright-core', 'playwright']) {
    try {
      return require(mod);
    } catch {}
  }
  const npxDir = path.join(os.homedir(), '.npm', '_npx');
  if (fs.existsSync(npxDir)) {
    for (const entry of fs.readdirSync(npxDir)) {
      const candidate = path.join(npxDir, entry, 'node_modules', 'playwright-core');
      if (fs.existsSync(candidate)) {
        try {
          return require(candidate);
        } catch {}
      }
    }
  }
  throw new Error(
    'Could not load playwright-core. Run with:\n  npx -p playwright-core node scripts/build_pdf.mjs'
  );
}

function loadAltMap() {
  if (!ALT_MAP_PATH || !fs.existsSync(ALT_MAP_PATH)) {
    return { images: {}, diagrams: {} };
  }
  const parsed = JSON.parse(fs.readFileSync(ALT_MAP_PATH, 'utf8'));
  return {
    images: parsed.images || parsed,
    diagrams: parsed.diagrams || {},
  };
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

async function maybeDownsampleImage(url, tmpDir, idx, hasMagick) {
  if (!hasMagick) return null;
  const res = await fetch(url);
  if (!res.ok) return null;
  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('svg')) return null;

  const buf = Buffer.from(await res.arrayBuffer());
  if (buf.length <= MAX_IMAGE_BYTES) return null;

  const ext = contentType.includes('jpeg') || contentType.includes('jpg') ? 'jpg' : 'png';
  const rawPath = path.join(tmpDir, `raw_${idx}.${ext}`);
  const optPath = path.join(tmpDir, `opt_${idx}.jpg`);
  fs.writeFileSync(rawPath, buf);

  execFileSync('magick', [
    rawPath,
    '-background', 'white',
    '-alpha', 'remove',
    '-alpha', 'off',
    '-resize', `${MAX_IMAGE_PX}x${MAX_IMAGE_PX}>`,
    '-quality', '82',
    optPath,
  ]);
  const optBuf = fs.readFileSync(optPath);
  if (optBuf.length >= buf.length * 0.85) return null;

  console.log(
    `  Downsampled ${path.basename(new URL(url).pathname)}: ${(buf.length / 1e6).toFixed(2)} MB -> ${(optBuf.length / 1e6).toFixed(2)} MB`
  );
  return `data:image/jpeg;base64,${optBuf.toString('base64')}`;
}

async function main() {
  const { chromium } = loadPlaywright();
  const altConfig = loadAltMap();
  const hasMagick = commandExists('magick');
  const hasExiftool = !SKIP_EXIFTOOL && commandExists('exiftool');
  const chromePath = findChrome();

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'quarto-book-pdf-'));
  console.log(`Base URL: ${BASE_URL}`);
  console.log(`Output:   ${OUT_PDF}`);
  if (ALT_MAP_PATH) console.log(`Alt map:  ${ALT_MAP_PATH}`);

  const browser = await chromium.launch({
    ...(chromePath ? { executablePath: chromePath } : {}),
    headless: true,
  });

  try {
    const page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
    await page.goto(BASE_URL, { waitUntil: 'networkidle' });

    const bookMeta = await page.evaluate((baseUrl) => {
      const stylesheets = Array.from(document.querySelectorAll('head link[rel="stylesheet"]')).map((l) =>
        new URL(l.getAttribute('href'), window.location.href).href
      );
      const lang = document.documentElement.getAttribute('lang') || 'en';
      const title =
        document.querySelector('#title-block-header .title')?.textContent?.trim() ||
        document.title?.trim() ||
        'Book';

      // Collect all authors (supports multi-author Quarto books)
      const metaAuthors = Array.from(document.querySelectorAll('meta[name="author"]'))
        .map((m) => m.getAttribute('content')?.trim())
        .filter(Boolean);
      const domAuthors = Array.from(document.querySelectorAll('.quarto-title-meta-contents .author, .quarto-title-author-name'))
        .map((el) => el.textContent?.trim())
        .filter(Boolean);
      const uniqueAuthors = Array.from(new Set(metaAuthors.length ? metaAuthors : domAuthors));

      const links = Array.from(document.querySelectorAll('#quarto-sidebar a.sidebar-item-text[href]'));
      const seen = new Set();
      const chapters = [];
      for (const a of links) {
        const url = new URL(a.getAttribute('href'), window.location.href).href.split('#')[0];
        if (!seen.has(url) && url.startsWith(baseUrl)) {
          seen.add(url);
          chapters.push({ title: a.textContent.trim(), url });
        }
      }
      return { stylesheets, lang, title, authors: uniqueAuthors, chapters };
    }, BASE_URL);

    const docTitle = META_OVERRIDES.title || bookMeta.title;
    const docAuthor = META_OVERRIDES.author || bookMeta.authors.join(', ');
    const chapters = bookMeta.chapters.filter(
      (c) => !EXCLUDE_LIST.some((ex) => c.url.endsWith(ex))
    );

    console.log(`Book:     ${docTitle} (${docAuthor || 'no author detected'})`);
    console.log(`Chapters: ${chapters.length}`);

    const sectionsHtml = [];
    const downsampleCache = new Map();

    for (let i = 0; i < chapters.length; i++) {
      const ch = chapters[i];
      const relUrl = ch.url.replace(BASE_URL, '');
      await page.goto(ch.url, { waitUntil: 'networkidle' });
      await page.waitForTimeout(800);

      const extracted = await page.evaluate(
        ({ chapterIndex, relUrl, diagramAlts }) => {
          const main = document.querySelector('main#quarto-document-content');
          if (!main) return null;
          const clone = main.cloneNode(true);

          clone
            .querySelectorAll('.code-copy-button, a.anchorjs-link, script, noscript')
            .forEach((el) => el.remove());

          clone.querySelectorAll('a[href]').forEach((a) => {
            const raw = a.getAttribute('href');
            if (!raw || raw.startsWith('#') || raw.startsWith('mailto:')) return;
            try {
              a.setAttribute('href', new URL(raw, window.location.href).href);
            } catch {}
          });

          const imgUrls = [];
          clone.querySelectorAll('img').forEach((img) => {
            const raw = img.getAttribute('src');
            if (raw && !raw.startsWith('data:')) {
              const abs = new URL(raw, window.location.href).href;
              img.setAttribute('src', abs);
              imgUrls.push(abs);
            } else if (raw) {
              imgUrls.push(raw);
            }
          });

          clone.querySelectorAll('thead th').forEach((th) => {
            if (!th.getAttribute('scope')) th.setAttribute('scope', 'col');
          });

          clone.querySelectorAll('figure').forEach((fig) => {
            fig.setAttribute('role', 'group');
          });

          let diagramIdx = 0;
          clone.querySelectorAll('svg').forEach((svg) => {
            const isMermaid =
              svg.classList.contains('flowchart') ||
              !!svg.closest('.mermaid') ||
              (svg.getAttribute('id') || '').startsWith('mermaid');

            if (isMermaid) {
              const vb = svg.getAttribute('viewBox');
              if (vb) {
                const parts = vb.trim().split(/[\s,]+/).map(Number);
                if (parts.length === 4 && parts[2] > 0 && parts[3] > 0) {
                  svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
                  svg.style.maxWidth = '100%';
                  svg.style.width = 'auto';
                  svg.style.height = 'auto';
                  svg.style.maxHeight = '210mm';
                }
              }
              svg.setAttribute('role', 'img');
              const key = `${relUrl}#${diagramIdx}`;
              const figCap = svg.closest('figure')?.querySelector('figcaption')?.textContent?.trim();
              const label = diagramAlts[key] || figCap || `Diagram ${chapterIndex + 1}.${diagramIdx + 1}`;
              svg.setAttribute('aria-label', label);
              diagramIdx++;
            }

            const prefix = `ch${chapterIndex}_svg${diagramIdx}_`;
            const idMap = [];
            if (svg.hasAttribute('id')) {
              const oldId = svg.getAttribute('id');
              const newId = prefix + oldId;
              idMap.push([oldId, newId]);
              svg.setAttribute('id', newId);
            }
            svg.querySelectorAll('[id]').forEach((el) => {
              const oldId = el.getAttribute('id');
              const newId = prefix + oldId;
              idMap.push([oldId, newId]);
              el.setAttribute('id', newId);
            });

            if (idMap.length > 0) {
              idMap.sort((a, b) => b[0].length - a[0].length);
              svg.querySelectorAll('style').forEach((st) => {
                let css = st.textContent;
                for (const [oldId, newId] of idMap) {
                  css = css.split(`#${oldId}`).join(`#${newId}`);
                }
                st.textContent = css;
              });
              const refAttrs = ['marker-end', 'marker-start', 'marker-mid', 'clip-path', 'mask', 'fill', 'href', 'xlink:href'];
              svg.querySelectorAll('*').forEach((el) => {
                for (const attr of refAttrs) {
                  const val = el.getAttribute(attr);
                  if (!val || !val.includes('#')) continue;
                  let next = val;
                  for (const [oldId, newId] of idMap) {
                    next = next.split(`#${oldId}`).join(`#${newId}`);
                  }
                  if (next !== val) el.setAttribute(attr, next);
                }
              });
            }
          });

          if (chapterIndex === 0) {
            const welcomeH1 = clone.querySelector('section#welcome > h1');
            if (welcomeH1) {
              const h2 = document.createElement('h2');
              h2.className = welcomeH1.className;
              h2.innerHTML = welcomeH1.innerHTML;
              welcomeH1.replaceWith(h2);
            }
          }

          const prefix = `ch${chapterIndex}-`;
          clone.querySelectorAll('[id]').forEach((el) => {
            if (el.closest('svg')) return;
            el.setAttribute('id', prefix + el.getAttribute('id'));
          });

          return { html: clone.innerHTML, imgUrls };
        },
        { chapterIndex: i, relUrl, diagramAlts: altConfig.diagrams }
      );

      if (!extracted) {
        console.warn(`  WARNING: no main#quarto-document-content on ${ch.url}`);
        continue;
      }

      for (const imgUrl of extracted.imgUrls) {
        if (!imgUrl.startsWith('data:') && !downsampleCache.has(imgUrl)) {
          const opt = await maybeDownsampleImage(imgUrl, tmpDir, downsampleCache.size + 1, hasMagick);
          downsampleCache.set(imgUrl, opt);
        }
      }

      sectionsHtml.push(`<article class="book-chapter" data-chapter-index="${i}">\n${extracted.html}\n</article>`);
      console.log(`  [${i + 1}/${chapters.length}] ${ch.title}`);
    }

    const combinedHtml = `<!DOCTYPE html>
<html lang="${escapeHtml(bookMeta.lang)}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>${escapeHtml(docTitle)}</title>
  ${docAuthor ? `<meta name="author" content="${escapeHtml(docAuthor)}" />` : ''}
  ${bookMeta.stylesheets.map((href) => `<link rel="stylesheet" href="${href}" />`).join('\n  ')}
  <style>
    @page {
      size: A4;
      margin: 18mm 16mm 20mm 16mm;
    }
    body {
      max-width: 100%;
      margin: 0;
      padding: 0;
      font-size: 10.5pt;
      line-height: 1.5;
      color: #1f2937;
      background: #ffffff;
    }
    article.book-chapter {
      break-before: page;
      page-break-before: always;
    }
    article.book-chapter[data-chapter-index="0"] {
      break-before: auto;
      page-break-before: auto;
    }
    pre, pre code, div.sourceCode, div.sourceCode pre {
      white-space: pre-wrap !important;
      word-break: break-word !important;
      overflow-wrap: anywhere !important;
      overflow-x: visible !important;
      max-width: 100% !important;
      font-size: 8.5pt !important;
      line-height: 1.4 !important;
    }
    code {
      overflow-wrap: anywhere;
    }
    figure, .cell-output-display, .mermaid, .callout, blockquote {
      break-inside: avoid;
      page-break-inside: avoid;
    }
    h1, h2, h3, h4 {
      break-after: avoid;
      page-break-after: avoid;
    }
    img {
      max-width: 100% !important;
      max-height: 205mm !important;
      width: auto !important;
      height: auto !important;
      object-fit: contain;
    }
    svg {
      max-width: 100% !important;
      max-height: 210mm !important;
      height: auto !important;
      display: block;
      margin: 0.75rem auto;
    }
    table {
      width: 100% !important;
      max-width: 100% !important;
      font-size: 9pt;
      border-collapse: collapse;
    }
    tr {
      break-inside: avoid;
      page-break-inside: avoid;
    }
    a {
      color: #1d4ed8;
      text-decoration: underline;
    }
    header#ch0-title-block-header {
      margin-bottom: 1.1rem;
      padding-bottom: 0.75rem;
      border-bottom: 2px solid #e5e7eb;
    }
    .quarto-title .title {
      font-size: 22pt;
      margin-bottom: 0.5rem;
    }
    .quarto-title-meta-author {
      display: grid !important;
      grid-template-columns: 1fr 1fr !important;
      gap: 0.1rem 1.5rem !important;
      margin-bottom: 0.5rem !important;
    }
    .quarto-title-meta-heading {
      font-size: 8pt !important;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: #6b7280;
      margin-bottom: 0.1rem !important;
    }
    .quarto-title-meta-contents p {
      margin: 0 0 0.15rem 0 !important;
    }
    .quarto-title-meta {
      margin-top: 0.25rem !important;
    }
    article.book-chapter[data-chapter-index="0"] h2,
    article.book-chapter[data-chapter-index="0"] h3 {
      margin-top: 0.65rem !important;
      margin-bottom: 0.25rem !important;
      padding-bottom: 0.15rem !important;
    }
    article.book-chapter[data-chapter-index="0"] p {
      margin-bottom: 0.45rem !important;
      line-height: 1.4 !important;
    }
    article.book-chapter[data-chapter-index="0"] .callout {
      margin: 0.45rem 0 !important;
    }
  </style>
</head>
<body>
  <main id="book-root">
    ${sectionsHtml.join('\n\n')}
  </main>
</body>
</html>`;

    const combinedPath = KEEP_HTML ? path.resolve(KEEP_HTML) : path.join(tmpDir, 'combined.html');
    fs.writeFileSync(combinedPath, combinedHtml, 'utf8');

    const printPage = await browser.newPage({ viewport: { width: 1200, height: 900 } });
    await printPage.goto(`file://${combinedPath}`, { waitUntil: 'networkidle' });

    const dsEntries = Array.from(downsampleCache.entries()).filter(([, v]) => v !== null);
    const imgReport = await printPage.evaluate(
      ({ altMap, dsEntries }) => {
        const dsMap = new Map(dsEntries);
        const imgs = Array.from(document.querySelectorAll('img'));
        const report = [];
        for (const img of imgs) {
          const src = img.getAttribute('src') || '';
          const figCap = img.closest('figure')?.querySelector('figcaption')?.textContent?.trim() || '';

          let alt = img.getAttribute('alt')?.trim() || '';
          for (const [suffix, mappedAlt] of Object.entries(altMap)) {
            if (src.endsWith(suffix)) {
              alt = mappedAlt;
              break;
            }
          }
          if (!alt && figCap) alt = figCap;
          img.setAttribute('alt', alt);

          let downsampled = false;
          if (dsMap.has(src)) {
            img.setAttribute('src', dsMap.get(src));
            downsampled = true;
          }
          report.push({ src, alt, downsampled });
        }
        return report;
      },
      { altMap: altConfig.images, dsEntries }
    );

    const missingAlt = imgReport.filter((r) => !r.alt).map((r) => r.src);
    console.log(
      `Processed ${imgReport.length} images (${imgReport.filter((r) => r.downsampled).length} downsampled, ${missingAlt.length} missing alt).`
    );
    if (missingAlt.length > 0) {
      throw new Error(
        `Images missing alt text — add entries to ${ALT_MAP_PATH || 'scripts/pdf-alt-text.json'}:\n  ${missingAlt.join('\n  ')}`
      );
    }

    await printPage.evaluate(async () => {
      await Promise.all(
        Array.from(document.images).map((img) =>
          img.complete
            ? Promise.resolve()
            : new Promise((res) => {
                img.onload = res;
                img.onerror = res;
              })
        )
      );
    });

    const footerLeft = META_OVERRIDES.licenseShort
      ? `${escapeHtml(docTitle)} &middot; ${escapeHtml(META_OVERRIDES.licenseShort)}`
      : escapeHtml(docTitle);

    const cdp = await printPage.context().newCDPSession(printPage);
    const { data } = await cdp.send('Page.printToPDF', {
      printBackground: true,
      preferCSSPageSize: true,
      displayHeaderFooter: true,
      headerTemplate: '<div></div>',
      footerTemplate: `
        <div style="width:100%; font-size:8px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; color:#6b7280; padding:0 16mm; display:flex; justify-content:space-between; align-items:center;">
          <span>${footerLeft}</span>
          <span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span>
        </div>`,
      generateTaggedPDF: true,
      generateDocumentOutline: true,
    });

    fs.mkdirSync(path.dirname(OUT_PDF), { recursive: true });
    fs.writeFileSync(OUT_PDF, Buffer.from(data, 'base64'));
    console.log(`Wrote tagged PDF: ${OUT_PDF} (${(fs.statSync(OUT_PDF).size / 1e6).toFixed(2)} MB)`);

    if (hasExiftool) {
      const exifArgs = ['-overwrite_original', `-Title=${docTitle}`];
      if (docAuthor) {
        exifArgs.push(`-Author=${docAuthor}`, `-Creator=${docAuthor}`);
      }
      if (META_OVERRIDES.subject) exifArgs.push(`-Subject=${META_OVERRIDES.subject}`);
      if (META_OVERRIDES.keywords) exifArgs.push(`-Keywords=${META_OVERRIDES.keywords}`);
      if (META_OVERRIDES.license) exifArgs.push(`-Rights=${META_OVERRIDES.license}`);
      if (META_OVERRIDES.licenseUrl) {
        exifArgs.push(
          `-XMP-cc:License=${META_OVERRIDES.licenseUrl}`,
          '-XMP-xmpRights:Marked=True',
          `-XMP-xmpRights:WebStatement=${META_OVERRIDES.licenseUrl}`
        );
      }
      exifArgs.push(OUT_PDF);
      execFileSync('exiftool', exifArgs, { stdio: 'inherit' });
    } else if (!SKIP_EXIFTOOL) {
      console.warn('WARNING: exiftool not found; PDF metadata/licence XMP fields were not updated.');
    }

    console.log(`Done: ${OUT_PDF} (${(fs.statSync(OUT_PDF).size / 1e6).toFixed(2)} MB)`);
  } finally {
    await browser.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
