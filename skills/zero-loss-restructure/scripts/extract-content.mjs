#!/usr/bin/env node
// Extract the audit-relevant structured content from one or more .tsx section
// files so the scrutiny pipeline can compare before/after without relying on
// whole-text diffs. Output is deterministic JSON: sorted arrays, stable keys.
//
// Extraction rules:
//   - citations: every CiteInline/Cite invocation, captured as {repo, file, line, context}
//   - citeRefs:  every `ref(...)` call inside citations={[...]} arrays
//   - codeBlocks: the verbatim contents of every <pre><code>{`...`}</code></pre>
//   - inlineCode: every <code>...</code> that contains an identifier-shaped
//                 string (a token the reader might grep for)
//   - flowNodes: every node in every <Flow nodes={[...]} />
//   - prose:    the flowing text nodes from the file, with JSX stripped to
//               whitespace-collapsed plain text so paraphrase detection has
//               something to chew on
//
// Usage: node scripts/extract-content.mjs src/sections/Lede.tsx > out.json

import { readFileSync } from 'node:fs';
import { argv, stdout, stderr, exit } from 'node:process';

if (argv.length < 3) {
  stderr.write('usage: extract-content.mjs <file.tsx> [<file.tsx> ...]\n');
  exit(2);
}

const files = argv.slice(2);
const out = {
  files: files.slice().sort(),
  citations: [],
  citeRefs: [],
  codeBlocks: [],
  inlineCode: [],
  flowNodes: [],
  prose: '',
};

const proseChunks = [];

// CiteInline regex — handles line={N}, line="N-M", and bare (no line) forms.
// Also captures the `noRepo` marker so we can distinguish display variants.
// Use a negative-lookahead approach: match until we see `/>` (the self-close),
// not just any `/`. Previous form `[^/>]` wrongly rejected attribute values
// containing a slash, e.g. file="routes/config.ts".
const reCiteInline = /<CiteInline\s+((?:(?!\/>).)+?)\/>/gs;
// Cite spreads — <Cite {...ref(...)} note="..." />
const reCite = /<Cite\s+\{\.\.\.ref\(\s*([^)]+?)\)\}\s*(?:note="([^"]*)")?\s*\/>/gs;
// ref(...) calls — matches the triple-arg form inside citations lists
const reRef = /ref\(\s*"(kiloclaw|openclaw)"\s*,\s*"([^"]+)"\s*(?:,\s*(?:"([^"]+)"|(\d+)))?\s*\)/g;
// Verbatim code blocks — <pre> ... <code>{`...`}</code> ... </pre>
const reCodeBlock = /<pre[^>]*>\s*<code[^>]*>\{`([\s\S]*?)`\}<\/code>\s*<\/pre>/g;
// OptionDetails `flags={`...`}` prop — a code block passed as a prop
const reFlagsProp = /\bflags=\{`([\s\S]*?)`\}/g;
// Inline <code> content — both JSX children and template-literal children
const reInlineCode = /<code[^>]*>([\s\S]*?)<\/code>/g;

// Helpers
function parseAttrs(blob) {
  const attrs = {};
  const re = /(\w+)\s*=\s*(?:"([^"]*)"|\{([^}]*)\})/g;
  let m;
  while ((m = re.exec(blob)) !== null) {
    const val = m[2] !== undefined ? m[2] : m[3];
    attrs[m[1]] = val === undefined ? '' : val.trim();
  }
  // Treat presence-only attrs (like `noRepo`) as true
  const wordRe = /(?<!=\s*)\b(\w+)(?=\s|\/>|$)/g;
  let mw;
  while ((mw = wordRe.exec(blob)) !== null) {
    const name = mw[1];
    if (name in attrs) continue;
    if (['span', 'noRepo'].includes(name)) attrs[name] = 'true';
  }
  return attrs;
}

function stripJsx(src) {
  // Strip JSX opening/closing tags, expression braces with obvious punctuation,
  // imports, comments, and collapse whitespace. Good enough for prose diffing.
  return src
    .replace(/\/\/[^\n]*/g, ' ')
    .replace(/\/\*[\s\S]*?\*\//g, ' ')
    .replace(/<pre[\s\S]*?<\/pre>/g, ' ')
    .replace(/<CiteInline[^/]*\/>/g, ' ')
    .replace(/<Cite[^/]*\/>/g, ' ')
    .replace(/<Flow[\s\S]*?\/>/g, ' ')
    .replace(/import[^;]+;/g, ' ')
    .replace(/export function \w+\(\)\s*\{[\s\S]*?return\s*\(/g, ' ')
    // Strip the trailing component-epilogue: ); } at end-of-function
    .replace(/\)\s*;\s*\}\s*$/g, ' ')
    // Strip any stray trailing "); " left from a returned JSX expression
    .replace(/\)\s*;?\s*\}?\s*$/gm, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/\{`([^`]*)`\}/g, ' ')
    .replace(/\{\/\*[\s\S]*?\*\/\}/g, ' ')
    .replace(/\{"\s*"\}/g, ' ')
    .replace(/[\{\}]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

// Recursive balanced-brace extractor for Flow nodes={[ ... ]}
function extractFlowNodes(src, file) {
  const results = [];
  const marker = '<Flow';
  let i = 0;
  while ((i = src.indexOf(marker, i)) !== -1) {
    // find nodes={
    const nodesIdx = src.indexOf('nodes={', i);
    if (nodesIdx === -1) break;
    // advance to matching `]`
    let depth = 0;
    let start = src.indexOf('[', nodesIdx);
    if (start === -1) break;
    let j = start;
    let inTmpl = false;
    for (; j < src.length; j++) {
      const ch = src[j];
      if (ch === '`') inTmpl = !inTmpl;
      if (inTmpl) continue;
      if (ch === '[') depth++;
      else if (ch === ']') {
        depth--;
        if (depth === 0) break;
      }
    }
    if (depth !== 0) break;
    const nodesBlob = src.slice(start + 1, j);
    // Split on top-level `},` — use brace-depth tracker
    const parts = [];
    let cur = '';
    let d = 0;
    let k = 0;
    while (k < nodesBlob.length) {
      const ch = nodesBlob[k];
      if (ch === '{') d++;
      else if (ch === '}') d--;
      cur += ch;
      if (d === 0 && ch === ',') {
        parts.push(cur.slice(0, -1).trim());
        cur = '';
      }
      k++;
    }
    if (cur.trim()) parts.push(cur.trim());
    for (const p of parts) {
      if (!p || !p.startsWith('{')) continue;
      const labelM = p.match(/label:\s*"([^"]+)"/);
      const toneM = p.match(/tone:\s*"([^"]+)"/);
      const repoM = p.match(/repo:\s*"([^"]+)"/);
      const subStrM = p.match(/sub:\s*"([^"]+)"/);
      const subJsxM = p.match(/sub:\s*<CiteInline\s+((?:(?!\/>).)+?)\/>/s);
      let sub = null;
      if (subStrM) sub = subStrM[1];
      else if (subJsxM) {
        const a = parseAttrs(subJsxM[1]);
        sub = `${a.repo || ''}:${a.file || ''}${a.line ? ':' + a.line : ''}`;
      }
      results.push({
        file,
        label: labelM ? labelM[1] : null,
        tone: toneM ? toneM[1] : null,
        repo: repoM ? repoM[1] : null,
        sub,
      });
    }
    i = j + 1;
  }
  return results;
}

for (const file of files) {
  const src = readFileSync(file, 'utf8');

  let m;
  while ((m = reCiteInline.exec(src)) !== null) {
    const a = parseAttrs(m[1]);
    out.citations.push({
      file,
      kind: 'CiteInline',
      repo: a.repo || null,
      sourceFile: a.file || null,
      line: a.line || null,
      noRepo: a.noRepo === 'true',
    });
  }

  while ((m = reCite.exec(src)) !== null) {
    const inner = m[1];
    const note = m[2] || null;
    // Parse the ref(...) call inside
    const rm = /("kiloclaw"|"openclaw")\s*,\s*"([^"]+)"\s*(?:,\s*(?:"([^"]+)"|(\d+)))?/.exec(
      inner,
    );
    if (rm) {
      out.citations.push({
        file,
        kind: 'Cite',
        repo: rm[1].replace(/"/g, ''),
        sourceFile: rm[2],
        line: rm[3] ?? rm[4] ?? null,
        note,
      });
    }
  }

  // citations={[ ref(...), ref(...) ]} patterns
  // We already capture each ref() via reRef — separate list to make missing/added ref()s obvious.
  while ((m = reRef.exec(src)) !== null) {
    out.citeRefs.push({
      file,
      repo: m[1],
      sourceFile: m[2],
      line: m[3] ?? m[4] ?? null,
    });
  }

  while ((m = reCodeBlock.exec(src)) !== null) {
    out.codeBlocks.push({ file, content: m[1] });
  }

  // Also capture flags={`...`} props passed into OptionDetails — these render
  // as <pre><code> blocks too, just not inline in the JSX tree.
  while ((m = reFlagsProp.exec(src)) !== null) {
    out.codeBlocks.push({ file, content: m[1] });
  }

  while ((m = reInlineCode.exec(src)) !== null) {
    const content = m[1].trim();
    // Only keep identifier-shaped tokens (no spaces, not pure punctuation).
    if (!content || /^\s*$/.test(content)) continue;
    // Skip JSX expressions like `{`...`}` leftovers
    const cleaned = content.replace(/\{`([^`]*)`\}/g, '$1').trim();
    if (!cleaned) continue;
    out.inlineCode.push({ file, content: cleaned });
  }

  out.flowNodes.push(...extractFlowNodes(src, file));

  proseChunks.push(stripJsx(src));
}

out.prose = proseChunks.join(' ').replace(/\s+/g, ' ').trim();

// Stable sort so JSON diff is meaningful
function stableKey(o) {
  return JSON.stringify(o);
}
out.citations.sort((a, b) => stableKey(a).localeCompare(stableKey(b)));
out.citeRefs.sort((a, b) => stableKey(a).localeCompare(stableKey(b)));
out.codeBlocks.sort((a, b) => stableKey(a).localeCompare(stableKey(b)));
out.inlineCode.sort((a, b) => stableKey(a).localeCompare(stableKey(b)));
out.flowNodes.sort((a, b) => stableKey(a).localeCompare(stableKey(b)));

stdout.write(JSON.stringify(out, null, 2) + '\n');
