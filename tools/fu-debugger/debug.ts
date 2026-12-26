// fu-debugger: a debugging agent on the Claude Agent SDK.  A program proves the bug, a model hunts it, and the program
// proves the fix.  The model's own word never decides the verdict.
//
//   node debug.ts CASE.json [--model haiku|sonnet|opus] [--effort low|medium|high] [--ttl 5m|1h] [--budget USD]
//                           [--turns N] [--minutes N] [--repo DIR] [--check-only] [--one-box]
//
// --one-box leaves out the program's own box around the CLI and keeps only the SDK's sandbox, for machines that refuse
// a sandbox inside a sandbox (Ubuntu with AppArmor).  Run "ONE_BOX=1 sh test.sh" there first.
//
// CASE.json: { "name", "repo", "ref", "overlay": {"ref", "paths": []}, "symptom", "build", "check", "protect": [] }
//   build and check are shell commands run in a copy of the tree; check exits 0 only when the bug is gone.
//   judge is a command the model never sees; it adds stricter tests to the clean copy before the last build.
//   overlay takes files (a test that shows the bug) from another ref, so a fixed bug can be replayed.
// Exit: 0 fixed, 1 not fixed, 2 usage or setup error, 3 the bug does not reproduce (no money spent).
import { query, type EffortLevel } from '@anthropic-ai/claude-agent-sdk';
import { execFileSync, spawn, spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { createServer } from 'node:http';
import { Readable } from 'node:stream';
import { mkdirSync, openSync, readFileSync, realpathSync, writeFileSync, rmSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join, resolve, sep } from 'node:path';
import { parseArgs } from 'node:util';

const MODEL: Record<string, string> = { haiku: 'claude-haiku-5-5', sonnet: 'claude-sonnet-5-6', opus: 'claude-opus-5-6' };
const stop = (code: number, why: string): never => { console.error(why); process.exit(code); };

const { values: opt, positionals } = parseArgs({ allowPositionals: true, options: {
  model: { type: 'string', default: 'haiku' }, effort: { type: 'string', default: 'low' }, ttl: { type: 'string', default: '1h' },
  budget: { type: 'string', default: '0.50' }, turns: { type: 'string', default: '60' }, minutes: { type: 'string', default: '60' },
  repo: { type: 'string' }, 'one-box': { type: 'boolean', default: false }, 'check-only': { type: 'boolean', default: false } } });
if (positionals.length !== 1) stop(2, 'usage: node debug.ts CASE.json [options]; see the head of the file');
if (!MODEL[opt.model!]) stop(2, `--model is one of ${Object.keys(MODEL).join(', ')}`);
const spec = JSON.parse(readFileSync(positionals[0], 'utf8'));
const repo = resolve(opt.repo ?? resolve(dirname(positionals[0]), spec.repo ?? '.'));
const protect: string[] = spec.protect ?? ['src/test', 'test'];

const STATE = resolve(process.env.FU_DEBUGGER_STATE ?? join(homedir(), '.local/state/fu-debugger'));
const run = join(STATE, 'runs', `${new Date().toISOString().replace(/[:.]/g, '-')}-${spec.name}-${opt.model}-${opt.effort}`);
mkdirSync(run, { recursive: true, mode: 0o700 });

// ---- the trees ----
// The model gets a copy without history: the fix of a replayed bug is not in it.  The program's git directory lies
// outside the copy, so the model cannot move the base of the diff.
const git = (tree: string, ...args: string[]) => execFileSync('git', ['--git-dir', `${tree}.git`, '--work-tree', tree,
  '-c', 'core.hooksPath=/dev/null', '-c', 'commit.gpgsign=false', '-c', 'user.name=fu-debugger', '-c', 'user.email=fu-debugger@localhost', ...args],
  { cwd: tree, encoding: 'utf8', maxBuffer: 64e6 });

function copy(name: string): string {
  const tree = join(run, name);
  mkdirSync(tree);
  const tar = (ref: string, paths: string[]) => execFileSync('tar', ['-x', '-C', tree],
    { input: execFileSync('git', ['-C', repo, 'archive', ref, ...(paths.length ? ['--', ...paths] : [])], { maxBuffer: 1e9 }) });
  tar(spec.ref ?? 'HEAD', []);
  if (spec.overlay) tar(spec.overlay.ref, spec.overlay.paths);
  execFileSync('git', ['init', '-q', '--bare', `${tree}.git`]);
  git(tree, 'add', '-A');
  git(tree, 'commit', '-qm', 'case');
  return tree;
}

// ---- the box for the program's own commands ----
// build and check run code that the model may have written, so they get no network, no home and no environment.
function box(tree: string, command: string, log: string): number {
  mkdirSync(join(tree, '.home'), { recursive: true });
  const r = spawnSync('bwrap', ['--ro-bind', '/', '/', '--tmpfs', homedir(), '--tmpfs', '/tmp', '--tmpfs', '/run', '--bind', tree, tree,
    '--dev', '/dev', '--proc', '/proc', '--unshare-pid', '--unshare-net', '--die-with-parent', '--chdir', tree,
    '--clearenv', '--setenv', 'PATH', process.env.PATH!, '--setenv', 'HOME', join(tree, '.home'), '--setenv', 'LANG', 'C.UTF-8',
    'sh', '-c', command], { encoding: 'utf8', maxBuffer: 64e6, timeout: 30 * 60_000, killSignal: 'SIGKILL' });
  if (r.error && (r.error as NodeJS.ErrnoException).code === 'ENOENT') stop(2, 'bwrap is missing: install bubblewrap and socat');
  writeFileSync(join(run, log), `$ ${command}\n${r.stdout ?? ''}${r.stderr ?? ''}\nexit ${r.status ?? r.signal}\n`);
  return r.status ?? 128;
}

// ---- step 1: the bug must show before any money is spent ----
const work = copy('work');
if (spec.build && box(work, spec.build, 'build-before.log') !== 0) stop(2, `the build fails, see ${run}/build-before.log`);
if (box(work, spec.check, 'check-before.log') === 0) stop(3, `not reproduced: the check passes on the unchanged tree (${run})`);
const before = readFileSync(join(run, 'check-before.log'), 'utf8');
console.log(`reproduced; run directory ${run}`);
if (opt['check-only']) process.exit(0);
if (!process.env.ANTHROPIC_API_KEY) stop(2, 'set ANTHROPIC_API_KEY');

// ---- step 2: the model ----
const SYSTEM = `You debug FreeUnit, an application server written in C (main process, controller, router with event threads, application processes). You work in a throwaway copy of the source without history; you have no network.
Method: reproduce first; read the failing output; form one hypothesis; test it with the smallest experiment (a print, gdb, a sanitizer build); only then edit. Fix the cause in the source, not the test. Keep the change as small as it can be. Remove your instrumentation before you finish.
Never claim a command that you did not run. If you cannot find the cause, say so: that is a good answer.`;
const PROMPT = `Symptom:\n${spec.symptom}\n\nBuild: ${spec.build ?? '(none)'}\nCheck (exit 0 means the bug is gone): ${spec.check}\n\nThe tree is built already. The last lines of the failing check:\n<output>\n${before.slice(-3000)}\n</output>\nFind the cause, fix it in the source and run the check. Changes under ${protect.join(', ')} are thrown away.`;
const SCHEMA = { type: 'object', additionalProperties: false, required: ['found', 'file', 'cause', 'evidence', 'confidence', 'missing'], properties: {
  found: { type: 'boolean' }, file: { type: 'string', description: 'file:line of the cause' }, cause: { type: 'string' },
  evidence: { type: 'string', description: 'commands you ran and what they showed' }, confidence: { type: 'integer' },
  missing: { type: 'array', items: { type: 'string' }, description: 'programs or libraries you wanted and did not have' } } };

const inside = (path: unknown) => {
  if (typeof path !== 'string') return false;
  let real = resolve(work, path);
  try { real = realpathSync(real); } catch { /* a new file */ }
  return real.startsWith(realpathSync(work) + sep);
};
// The key never enters the box.  The CLI talks to this door with a one-run token; the door puts the real key on.
const KEY = process.env.ANTHROPIC_API_KEY!, UPSTREAM = process.env.ANTHROPIC_BASE_URL ?? 'https://api.anthropic.com';
const TOKEN = `sk-ant-run-${randomUUID()}`;
const door = createServer(async (req, res) => {
  try {
    if (req.headers['x-api-key'] !== TOKEN || !req.url?.startsWith('/v1/')) { res.writeHead(403).end(); return; }
    const headers = new Headers();
    for (const [name, value] of Object.entries(req.headers))
      if (value !== undefined && !['host', 'connection', 'content-length', 'accept-encoding', 'x-api-key'].includes(name)) headers.set(name, String(value));
    headers.set('x-api-key', KEY);
    const body: Buffer[] = [];
    for await (const chunk of req) body.push(chunk);
    const up = await fetch(UPSTREAM + req.url, { method: req.method, headers, body: body.length ? Buffer.concat(body) : undefined });
    const out = Object.fromEntries([...up.headers].filter(([n]) => !['content-encoding', 'content-length', 'transfer-encoding', 'connection'].includes(n)));
    res.writeHead(up.status, out);
    if (up.body) Readable.fromWeb(up.body as any).on('error', () => res.destroy()).pipe(res); else res.end();
  } catch { res.destroy(); }
});
await new Promise<void>((ok) => door.listen(0, '127.0.0.1', ok));
const DOOR = `http://127.0.0.1:${(door.address() as { port: number }).port}`;

// The SDK's sandbox follows the settings of the machine, and those can widen it.  So the whole CLI runs in a box of the
// program's own as well: it can write its copy and its transcripts, and of the home it sees nothing else.
const CONFIG = join(STATE, 'claude');
mkdirSync(CONFIG, { recursive: true, mode: 0o700 });
const HERE = import.meta.dirname;
// The model must not read the answer: the source repository with its history, the cases, the judge command.  Sockets of
// the machine's daemons live in /run; a unix socket needs no network, so /run stays out too.
const CASES = join(HERE, 'cases'), CASE = realpathSync(positionals[0]);
const answers = [...new Set([repo, resolve(repo, execFileSync('git', ['-C', repo, 'rev-parse', '--git-common-dir'], { encoding: 'utf8' }).trim())]
  .map((p) => realpathSync(p)))];
const jail = ['--ro-bind', '/', '/', '--tmpfs', homedir(), '--tmpfs', '/tmp', '--tmpfs', '/var/tmp', '--tmpfs', '/run',
  ...answers.flatMap((p) => ['--tmpfs', p]), '--tmpfs', STATE, '--ro-bind', HERE, HERE, '--tmpfs', CASES,
  '--ro-bind', '/dev/null', CASE, '--bind', work, work, '--bind', CONFIG, CONFIG, '--dev', '/dev', '--proc', '/proc',
  '--unshare-pid', '--die-with-parent', '--chdir', work];
if (!opt['one-box'] && spawnSync('bwrap', [...jail, 'bwrap', '--ro-bind', '/', '/', '--unshare-user', '--unshare-net', 'true']).status !== 0)
  stop(2, 'this machine refuses a sandbox inside a sandbox; --one-box keeps only the SDK sandbox, less protection');
const abort = new AbortController(), timer = setTimeout(() => abort.abort(), Number(opt.minutes) * 60_000);
const denied: string[] = [];
// The software the model really started, for a list that a person can approve.  Read from its commands: the first word
// of each part.  A script that starts other programs hides them.
const programs = new Set<string>();
const SHELL = new Set(['cd', 'echo', 'for', 'do', 'done', 'if', 'then', 'else', 'fi', 'while', 'case', 'esac', 'export', 'set', 'true', 'false', 'test']);
const note = (command: string) => {
  for (const part of command.split(/\|\||&&|[|;\n]/)) {
    const word = part.trim().replace(/^(\w+=\S*\s+)+/, '').split(/\s+/)[0];
    if (/^[\w./+-]+$/.test(word) && !SHELL.has(word)) programs.add(word);
  }
};
let result: any, broke = '';
const began = Date.now();
// The CLI and the model's shell get these variables and no others: the caller's shell may hold tokens.  It also
// keeps CLAUDE_CODE_ENTRYPOINT out, with which the requests would go out as those of Claude Code.
const outer = Object.fromEntries(['PATH', 'HOME', 'USER', 'LANG', 'LC_ALL', 'TERM'].flatMap((n) => (process.env[n] ? [[n, process.env[n]]] : [])));
try {
  for await (const m of query({ prompt: PROMPT, options: {
    model: MODEL[opt.model!], effort: opt.effort as EffortLevel, systemPrompt: SYSTEM, cwd: work, settingSources: [], strictMcpConfig: true,
    tools: ['Bash', 'Read', 'Grep', 'Glob', 'Edit', 'Write'], maxTurns: Number(opt.turns), maxBudgetUsd: Number(opt.budget),
    outputFormat: { type: 'json_schema', schema: SCHEMA }, abortController: abort, permissionMode: 'default',
    settingsDelivery: 'initialize',
    spawnClaudeCodeProcess: ({ command, args, env, signal }) =>
      spawn(opt['one-box'] ? command : 'bwrap', opt['one-box'] ? args : [...jail, command, ...args],
        { cwd: work, env, signal, stdio: ['pipe', 'pipe', openSync(join(run, 'cli.log'), 'a')] }),
    // Reads inside cwd never ask, most sandboxed commands neither.  Everything that asks lands here.
    canUseTool: async (tool, input) => {
      // Some shell commands ask all the same (sed -i).  With allowUnsandboxedCommands off the box holds them.
      if (tool === 'Bash' && !input.dangerouslyDisableSandbox) return { behavior: 'allow', updatedInput: input };
      if ((tool === 'Edit' || tool === 'Write') && inside(input.file_path)) return { behavior: 'allow', updatedInput: input };
      denied.push(`${tool} ${JSON.stringify(input).slice(0, 200)}`);
      return { behavior: 'deny', message: 'Only files of this copy, and only sandboxed commands.' };
    },
    // Weaker nested inside our box: a second /proc cannot be mounted there.  The box holds no key, so /proc shows none.
    sandbox: { enabled: true, failIfUnavailable: true, enableWeakerNestedSandbox: !opt['one-box'], autoAllowBashIfSandboxed: true, allowUnsandboxedCommands: false,
      network: { allowedDomains: [], allowLocalBinding: true, allowAllUnixSockets: true },
      // With one box the temporary files of the machine must be named here; with two they are not in the box at all.
      filesystem: { denyRead: [homedir(), STATE, ...(opt['one-box'] ? ['/tmp', '/var/tmp', '/run', CASES, CASE, ...answers] : [])], allowRead: [work], allowWrite: [work] },
      credentials: { envVars: [{ name: 'ANTHROPIC_API_KEY', mode: 'deny' }] } },
    env: { ...outer, ANTHROPIC_API_KEY: TOKEN, ANTHROPIC_BASE_URL: DOOR, NO_PROXY: '127.0.0.1', no_proxy: '127.0.0.1', CLAUDE_CONFIG_DIR: CONFIG, CLAUDE_CODE_DISABLE_AUTO_MEMORY: '1',
      CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: '1', CLAUDE_CODE_PROMPT_CACHE_TTL: opt.ttl! },
  } })) {
    writeFileSync(join(run, 'messages.jsonl'), JSON.stringify(m) + '\n', { flag: 'a' });
    if (m.type === 'assistant') for (const b of m.message.content) if (b.type === 'tool_use' && b.name === 'Bash') note(String((b.input as { command?: unknown }).command ?? ''));
    if (m.type === 'result') result = m;
  }
} catch (error) { broke = String((error as Error).message ?? error); }  // the tree may hold a fix all the same
clearTimeout(timer);
door.close(); door.closeAllConnections();

// ---- step 3: the program decides ----
// New source files of the model belong to the fix; what the build wrote does not.
const fresh = git(work, 'ls-files', '--others', '-z', '--', '*.c', '*.h', ':(exclude)build', ':(exclude).home').split('\0').filter(Boolean);
if (fresh.length) git(work, 'add', '-N', '--', ...fresh);
const patch = git(work, 'diff', '--binary', 'HEAD', '--', '.', ...protect.map((p) => `:(exclude)${p}`));
writeFileSync(join(run, 'fix.patch'), patch);
let verdict = 'not fixed: no change';
if (patch) {
  const clean = copy('verify');
  writeFileSync(join(run, 'verify.patch'), patch);
  git(clean, 'apply', '--whitespace=nowarn', join(run, 'verify.patch'));
  if (spec.judge && box(clean, spec.judge, 'judge.log') !== 0) verdict = 'error: the judge command fails, see judge.log';
  else if (spec.build && box(clean, spec.build, 'build-after.log') !== 0) verdict = 'not fixed: the patched tree does not build';
  else verdict = box(clean, spec.check, 'check-after.log') === 0 ? 'fixed' : 'not fixed: the check still fails';
  rmSync(clean, { recursive: true, force: true }); rmSync(`${clean}.git`, { recursive: true, force: true });
}

const u = result?.usage ?? {}, c = u.cache_creation ?? {};
const report = {
  case: spec.name, boxes: opt['one-box'] ? 1 : 2, model: MODEL[opt.model!], effort: opt.effort, ttl: opt.ttl, verdict,
  ended: result?.subtype ?? broke, turns: result?.num_turns ?? null, seconds: Math.round((Date.now() - began) / 1000),
  usd: result?.total_cost_usd ?? null,  // null: nobody knows what was billed
  tokens: { input: u.input_tokens, write5m: c.ephemeral_5m_input_tokens, write1h: c.ephemeral_1h_input_tokens,
    read: u.cache_read_input_tokens, output: u.output_tokens },
  answer: result?.structured_output ?? result?.result ?? null, denied, programs: [...programs].sort(),
};
writeFileSync(join(run, 'report.json'), JSON.stringify(report, null, 1));
console.log(JSON.stringify(report, null, 1));
process.exitCode = verdict === 'fixed' ? 0 : verdict.startsWith('error:') ? 2 : 1;
