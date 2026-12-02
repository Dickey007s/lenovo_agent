const fs = require('node:fs');
const path = require('node:path');
const cp = require('node:child_process');
const crypto = require('node:crypto');
const root = path.resolve(__dirname, '../..');
const out = path.join(root, 'outputs/migration-20261027');
const stage = path.join(out, 'OfficeAgent-Migration-20261027');
const project = path.join(stage, 'project');
const privateDir = path.join(out, 'private-config');
if (fs.existsSync(stage)) throw new Error('Staging exists; use a new staging path rather than overwriting.');
fs.mkdirSync(project, { recursive: true });
fs.mkdirSync(privateDir, { recursive: true });
const included = new Set();
const excluded = /(^|\/)(node_modules|\.git|\.venv|__pycache__|\.runtime|\.next[^/]*|\.pytest_cache|\.ruff_cache|private-keys)(\/|$)|(^|\/)~\$|(^|\/)\.env(?!\.example$|\.local\.example$)|\.pyc$/;
function copy(rel) {
  rel = rel.replaceAll('\\', '/');
  if (excluded.test(rel) || included.has(rel)) return;
  const src = path.resolve(root, rel);
  if (!src.startsWith(root + path.sep)) throw new Error('Outside source root');
  if (!fs.existsSync(src) || !fs.statSync(src).isFile() || fs.lstatSync(src).isSymbolicLink()) return;
  const dest = path.join(project, rel);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.copyFileSync(src, dest);
  included.add(rel);
}
function tree(rel, filter = () => true) {
  if (!fs.existsSync(path.join(root, rel))) return;
  for (const entry of fs.readdirSync(path.join(root, rel), { withFileTypes: true })) {
    const name = `${rel}/${entry.name}`;
    if (excluded.test(name) || !filter(name) || entry.isSymbolicLink()) continue;
    if (entry.isDirectory()) tree(name, filter); else copy(name);
  }
}
const tracked = cp.execFileSync('git', ['ls-files', '-z'], { cwd: root, encoding: 'utf8', maxBuffer: 8e6 }).split('\0').filter(Boolean);
tracked.forEach(copy);
tree('scripts');
tree('docs/presentations/copilot-unified-20261026');
tree('docs/showcase');
tree('docs/tutorials/system-walkthrough-20261026', p => !/\/(audio|segments)(\/|$)|concat|\.metadata$/.test(p));
tree('docs/deliverables/copilot-20261019', p => !/\/media\/(narration|raw|segments|quick-edit[^/]*)(\/|$)|\.zip$/.test(p));
for (const dir of fs.readdirSync(path.join(root, 'docs/reports'))) {
  if (/2026102[56]$/.test(dir)) tree(`docs/reports/${dir}`);
}
copy('output/pdf/office-agent-system-guide-20261025.pdf');
copy('garden-gpt-image-2/prompt/demo2-primary-polish-20261026.md');
copy('outputs/system-tutorial-20261026/verification.json');
copy('outputs/system-tutorial-20261026/manifest.json');

// Relocate links in copied documents only. Source documents are never edited.
const missing = new Set();
let rewriteCount = 0;
function relocate(raw, rel) {
  let value = raw.replaceAll('&amp;', '&');
  if (!value || /^(#|data:|mailto:|javascript:|https?:|thread:|codex:)/i.test(value)) return raw;
  let hash = '';
  const hashIndex = value.indexOf('#');
  if (hashIndex >= 0) { hash = value.slice(hashIndex); value = value.slice(0, hashIndex); }
  try { value = decodeURIComponent(value); } catch {}
  value = value.replace(/^file:\/\//i, '').replace(/^\/([A-Za-z]:)/, '$1');
  let target;
  if (/^[A-Za-z]:[\\/]/.test(value)) target = path.resolve(value);
  else target = path.resolve(root, path.dirname(rel), value.split('?')[0]);
  if (!target.toLowerCase().startsWith((root + path.sep).toLowerCase())) return raw;
  const targetRel = path.relative(root, target).replaceAll('\\', '/');
  if (fs.existsSync(target) && fs.statSync(target).isFile()) {
    // Retain linked report assets, but do not recursively include raw render workspaces.
    if (!excluded.test(targetRel) && !/\/(raw|segments|audio|narration|quick-edit[^/]*)(\/|$)/.test(targetRel)) copy(targetRel);
    if (!included.has(targetRel)) missing.add(`${rel} -> ${targetRel}`);
  } else missing.add(`${rel} -> ${targetRel}`);
  const result = path.relative(path.dirname(path.join(project, rel)), path.join(project, targetRel)).replaceAll('\\', '/') + hash;
  if (result !== raw) rewriteCount++;
  return result;
}
const processed = new Set();
for (const rel of included) {
  if (!rel.startsWith('docs/') || !/\.(html|md)$/.test(rel) || processed.has(rel)) continue;
  processed.add(rel);
  const dest = path.join(project, rel);
  let text = fs.readFileSync(dest, 'utf8');
  if (rel.endsWith('.html')) text = text.replace(/\b(href|src|poster)=(['"])(.*?)\2/g, (_, attr, quote, value) => `${attr}=${quote}${relocate(value, rel)}${quote}`);
  else text = text.replace(/(!?\[[^\]\n]*\])\((<[^>]+>|[^)\n]+)\)/g, (_, label, url) => `${label}(<${relocate(url.replace(/^<|>$/g, ''), rel)}>)`);
  fs.writeFileSync(dest, text);
}

const envText = fs.readFileSync(path.join(root, '.env'), 'utf8');
let migratedEnv = envText;
for (const [key, filename] of [['PERMIT_PRIVATE_KEY_PATH','permit-private.pem'], ['PERMIT_PUBLIC_KEY_PATH','permit-public.pem']]) {
  const match = envText.match(new RegExp(`^${key}=(.*)$`, 'm'));
  const value = match?.[1].trim().replace(/^['"]|['"]$/g, '');
  if (value) {
    const original = path.resolve(root, value);
    if (!fs.existsSync(original)) throw new Error(`Missing referenced project credential file: ${key}`);
    fs.mkdirSync(path.join(privateDir, 'private-keys'), { recursive: true });
    fs.copyFileSync(original, path.join(privateDir, 'private-keys', filename));
    migratedEnv = migratedEnv.replace(new RegExp(`^${key}=.*$`, 'm'), `${key}=private-keys/${filename}`);
  }
}
fs.writeFileSync(path.join(privateDir, '.env'), migratedEnv);
const webEnv = path.join(root, 'apps/web/.env.local');
if (fs.existsSync(webEnv)) {
  fs.mkdirSync(path.join(privateDir, 'apps/web'), { recursive: true });
  fs.copyFileSync(webEnv, path.join(privateDir, 'apps/web/.env.local'));
}
fs.appendFileSync(path.join(project, '.gitignore'), '\n# Private migration configuration\nprivate-keys/\n*PRIVATE-CONFIG*.zip\n');
const secret = envText.match(/^LLM_API_KEY=(.*)$/m)?.[1].trim().replace(/^['"]|['"]$/g, '');
if (!secret) throw new Error('Project API key missing; migration would be incomplete.');
const leaks = [...included].filter(rel => fs.readFileSync(path.join(project, rel)).includes(Buffer.from(secret)));
if (leaks.length) throw new Error(`Private key found in public payload: ${leaks.join(', ')}`);
const base = {
  created_at: new Date().toISOString(),
  branch: cp.execFileSync('git', ['branch','--show-current'], {cwd:root,encoding:'utf8'}).trim(),
  commit: cp.execFileSync('git', ['rev-parse','HEAD'], {cwd:root,encoding:'utf8'}).trim(),
  origin: 'https://github.com/Dickey007s/lenovo_agent.git',
  format: 'working-tree snapshot, no .git history',
  tracked_files: tracked.length, payload_files: included.size,
  runtime_dependencies: 'Python 3.12, uv, Node.js 22, pnpm; installed on target from lockfiles',
  private_config_separate: true, private_zip_encrypted: false,
  runtime_history_migrated: false,
  rewritten_links: rewriteCount,
  historical_missing_or_excluded_link_count: missing.size,
};
fs.writeFileSync(path.join(project, 'MIGRATION-BASE.json'), JSON.stringify(base, null, 2));
fs.writeFileSync(path.join(project, 'MIGRATION-HISTORICAL-LINKS.txt'), [...missing].join('\n'));
fs.copyFileSync(path.join(project, 'scripts/migration/HANDOFF.md'), path.join(stage, 'READ-ME-FIRST.md'));
const manifest = [...included].sort().map(rel => ({path:rel, bytes:fs.statSync(path.join(project,rel)).size,sha256:crypto.createHash('sha256').update(fs.readFileSync(path.join(project,rel))).digest('hex')}));
fs.writeFileSync(path.join(stage, 'FILE-MANIFEST.json'), JSON.stringify(manifest, null, 2));
console.log(JSON.stringify({...base,bytes:manifest.reduce((n,f)=>n+f.bytes,0),stage,private_config_files:fs.readdirSync(privateDir)},null,2));
