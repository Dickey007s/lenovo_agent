const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const root = path.resolve(__dirname, '../docs/deliverables/copilot-20261019');
const cli = 'C:/Users/73811/.codex/skills/answer-me-with-html/scripts/am.mjs';
const mapPath = path.resolve(__dirname, '../outputs/copilot-delivery-20261019/render-paths.json');
fs.mkdirSync(path.dirname(mapPath), { recursive: true });
const map = fs.existsSync(mapPath) ? JSON.parse(fs.readFileSync(mapPath, 'utf8')) : {};
const selected = process.argv.slice(2);
for (const name of fs.readdirSync(root).filter(n => /^\d\d-.*\.md$/.test(n) && (!selected.length || selected.includes(n)))) {
  const args = [cli, 'render', path.join(root, name), '--no-open', '--theme', 'shadcn', '--mode', 'light'];
  const out = path.join(root, name === '00-index.md' ? 'index.html' : name.replace(/\.md$/, '.html'));
  if (map[name] && fs.existsSync(map[name])) args.push('--replace', map[name]);
  const result = execFileSync(process.execPath, args, { encoding: 'utf8' });
  console.log(result);
  const generated = result.match(/✓ (.+\.html)/)?.[1];
  if (!generated) throw new Error(`No rendered output for ${name}`);
  fs.copyFileSync(generated.trim(), out);
  map[name] = generated.trim();
  fs.writeFileSync(mapPath, JSON.stringify(map, null, 2));
}
