#!/usr/bin/env node
// Compare two JSON content snapshots produced by extract-content.mjs.
// Emits a report of LOSS (in before, missing from after) and ADD (in after,
// missing from before) for each structured category, plus a prose-sentence
// diff that flags dropped sentences.
//
// Usage:
//   node scripts/diff-content.mjs <before.json> <after.json>
// Exits 1 if LOSS is non-empty for any structured category (citations,
// citeRefs, codeBlocks, inlineCode, flowNodes). ADDs are reported but do not
// fail — they need human/agent provenance review.

import { readFileSync } from 'node:fs';
import { argv, stdout, stderr, exit } from 'node:process';

if (argv.length < 4) {
  stderr.write('usage: diff-content.mjs <before.json> <after.json>\n');
  exit(2);
}

const before = JSON.parse(readFileSync(argv[2], 'utf8'));
const after = JSON.parse(readFileSync(argv[3], 'utf8'));

function key(o) {
  return JSON.stringify(o);
}

function diffSet(beforeArr, afterArr) {
  const bSet = new Map();
  for (const b of beforeArr) bSet.set(key(b), b);
  const aSet = new Map();
  for (const a of afterArr) aSet.set(key(a), a);

  const loss = [];
  const add = [];
  for (const [k, v] of bSet) {
    if (!aSet.has(k)) loss.push(v);
  }
  for (const [k, v] of aSet) {
    if (!bSet.has(k)) add.push(v);
  }
  return { loss, add };
}

// Normalize citations for looser comparison — file-only citations should
// treat their file-name as the atomic unit; ignore the `file` (source file
// path in our repo) field since we expect cross-file moves during restructure.
function normalizeCitation(c) {
  return {
    kind: c.kind,
    repo: c.repo,
    sourceFile: c.sourceFile,
    line: c.line != null ? String(c.line) : null,
    note: c.note || undefined,
    noRepo: c.noRepo || undefined,
  };
}

function normalizeCiteRef(r) {
  return {
    repo: r.repo,
    sourceFile: r.sourceFile,
    line: r.line != null ? String(r.line) : null,
  };
}

function normalizeCode(c) {
  return { content: c.content };
}

function normalizeFlow(n) {
  return { label: n.label, tone: n.tone, repo: n.repo, sub: n.sub };
}

const report = {};

{
  const beforeN = before.citations.map(normalizeCitation);
  const afterN = after.citations.map(normalizeCitation);
  report.citations = diffSet(beforeN, afterN);
}
{
  const beforeN = before.citeRefs.map(normalizeCiteRef);
  const afterN = after.citeRefs.map(normalizeCiteRef);
  report.citeRefs = diffSet(beforeN, afterN);
}
{
  const beforeN = before.codeBlocks.map(normalizeCode);
  const afterN = after.codeBlocks.map(normalizeCode);
  report.codeBlocks = diffSet(beforeN, afterN);
}
{
  const beforeN = before.inlineCode.map(normalizeCode);
  const afterN = after.inlineCode.map(normalizeCode);
  report.inlineCode = diffSet(beforeN, afterN);
}
{
  const beforeN = before.flowNodes.map(normalizeFlow);
  const afterN = after.flowNodes.map(normalizeFlow);
  report.flowNodes = diffSet(beforeN, afterN);
}

// Prose sentence diff: split into sentences, report which are gone.
function toSentences(prose) {
  return prose
    .split(/(?<=[.!?])\s+(?=[A-Z])/)
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}
const beforeSents = toSentences(before.prose);
const afterSents = toSentences(after.prose);
const afterSet = new Set(afterSents);
const missingSents = beforeSents.filter((s) => !afterSet.has(s));
report.prose = {
  beforeCount: beforeSents.length,
  afterCount: afterSents.length,
  missing: missingSents,
};

// Counts for human summary
const summary = {
  citations: {
    loss: report.citations.loss.length,
    add: report.citations.add.length,
  },
  citeRefs: {
    loss: report.citeRefs.loss.length,
    add: report.citeRefs.add.length,
  },
  codeBlocks: {
    loss: report.codeBlocks.loss.length,
    add: report.codeBlocks.add.length,
  },
  inlineCode: {
    loss: report.inlineCode.loss.length,
    add: report.inlineCode.add.length,
  },
  flowNodes: {
    loss: report.flowNodes.loss.length,
    add: report.flowNodes.add.length,
  },
  prose: {
    before: report.prose.beforeCount,
    after: report.prose.afterCount,
    missingSentences: report.prose.missing.length,
  },
};

const totalLoss =
  summary.citations.loss +
  summary.citeRefs.loss +
  summary.codeBlocks.loss +
  summary.inlineCode.loss +
  summary.flowNodes.loss;

stdout.write(JSON.stringify({ summary, report }, null, 2) + '\n');

if (totalLoss > 0) {
  stderr.write(`LOSS DETECTED in ${totalLoss} structured item(s)\n`);
  exit(1);
}
exit(0);
