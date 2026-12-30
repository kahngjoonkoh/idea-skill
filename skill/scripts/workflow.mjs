#!/usr/bin/env node
// Runs the skill's workflows outside Claude Code, where there is no Workflow tool: every agent() call becomes one fresh helper of
// the agent program that the session runs in (see HELPERS below), or of the user's own command.
//
// usage: node workflow.mjs start CALL.json             CALL.json holds {"scriptPath": "RUN/kit/quick.js", "args": {...}}; the common args of the run are added.
//                                                      It goes on in the background and prints how to wait. The same call again joins or continues it.
//        node workflow.mjs wait JOB [--seconds 100]    waits at most that long, then says how far it is (exit code 3) or where the result lies (0)
//        node workflow.mjs stop JOB                    ends it and its helpers
//        node workflow.mjs check                       asks one helper one small thing, to see whether helpers work here at all
//
// JOB is a folder in RUN/work: log.txt, one file per answer, and NAME.output, which has the form of a Workflow result, so save.py takes it as it is.
import fs from 'fs'
import os from 'os'
import path from 'path'
import { createHash } from 'crypto'
import { spawn, spawnSync } from 'child_process'
import { fileURLToPath } from 'url'

const SELF = fileURLToPath(import.meta.url), HERE = path.dirname(SELF)
const quoted = s => `'${String(s).replace(/'/g, `'\\''`)}'`
const readJson = f => { try { return JSON.parse(fs.readFileSync(f, 'utf8')) } catch { return null } }
const writeWhole = (f, text) => { fs.writeFileSync(f + '.part', text); fs.renameSync(f + '.part', f) }  // nobody ever sees half a file
const die = m => { console.error(m); process.exit(1) }
const sleep = ms => new Promise(r => setTimeout(r, ms))
const lines = text => text.split('\n').filter(l => l.startsWith('{')).map(l => { try { return JSON.parse(l) } catch { return {} } })

// ------------------------------------------------------------------ the agent programs

// argv: the command; the request always comes on stdin, because a long one does not fit into an argument. o: { light, model, effort }.
// env: more environment variables, if it needs any. read: what it printed -> { text, tokens, error }. tokens leaves out what came from a cache, where the program says so.
// home: folders the program itself has to write to when the sandbox below is on; fixed: what in them stays as it is, so that no web page can talk a helper into changing
// what the next session loads. boxed: it brings a sandbox of its own.
// harness.py knows the same names, in PROGRAMS.
const HELPERS = {
  pi: {
    argv: o => ['pi', '-p', '--mode', 'json', '--no-session', '--no-mcp', '--no-skills', '--no-context-files', '--tools', o.light ? 'read,write' : 'read,bash,write', '--thinking', o.effort, ...(o.model ? ['--model', o.model] : [])],
    read: out => {
      const said = lines(out).filter(e => e.type === 'message_end' && e.message?.role === 'assistant').map(e => e.message), last = said.at(-1)
      return { text: (last?.content || []).filter(b => b.type === 'text').map(b => b.text).join('\n'), tokens: said.reduce((n, m) => n + (m.usage?.input || 0) + (m.usage?.output || 0) + (m.usage?.cacheWrite || 0), 0), error: last?.stopReason === 'error' ? last.errorMessage || 'the model gave an error' : '' }
    },
    home: () => [process.env.PI_CODING_AGENT_DIR || '~/.pi/agent'],
    fixed: ['settings.json', 'models.json', 'mcp.json', 'AGENTS.md', 'SYSTEM.md', 'extensions', 'skills', 'prompts', 'packages', 'npm', 'git', 'bin'],
  },
  opencode: {
    // its web search first asks which service to use, and nobody is there to answer
    env: o => ({ OPENCODE_CONFIG_CONTENT: JSON.stringify({ permissions: ['websearch', 'question', ...(o.light ? ['shell', 'subagent', 'skill', 'webfetch'] : [])].map(action => ({ action, resource: '*', effect: 'deny' })) }) }),
    argv: o => ['opencode', 'run', '--standalone', '--archived', '--format', 'json', '--auto', ...(o.model ? ['--model', o.model] : [])],
    read: out => {
      const events = lines(out), text = events.filter(e => e.type === 'text').map(e => e.part), last = text.at(-1)?.messageID
      const used = events.filter(e => e.type === 'step_finish').map(e => e.part?.tokens || {})
      const wrong = events.find(e => e.type === 'error')
      return { text: text.filter(p => p.messageID === last).map(p => p.text).join('\n'), tokens: used.reduce((n, t) => n + (t.input || 0) + (t.output || 0) + (t.reasoning || 0) + (t.cache?.write || 0), 0), error: wrong ? JSON.stringify(wrong.error || wrong).slice(0, 300) : '' }
    },
    home: () => ['~/.local/share/opencode', '~/.local/state/opencode', '~/.cache/opencode'],
  },
  codex: {  // from its documentation of December 2026
    argv: o => ['codex', 'exec', '--json', '--ephemeral', '--skip-git-repo-check', '--sandbox', 'workspace-write', '-c', 'sandbox_workspace_write.network_access=true', '-c', `model_reasoning_effort="${o.effort}"`, ...(o.model ? ['--model', o.model] : []), '-'],
    read: out => {
      const events = lines(out), used = events.filter(e => e.type === 'turn.completed').map(e => e.usage || {}), wrong = events.find(e => e.type === 'turn.failed' || e.type === 'error')
      const text = events.filter(e => e.type === 'item.completed' && e.item?.type === 'agent_message').at(-1)?.item.text || ''
      return { text, tokens: used.reduce((n, u) => n + (u.input_tokens || 0) - (u.cached_input_tokens || 0) + (u.output_tokens || 0), 0), error: !text && wrong ? JSON.stringify(wrong).slice(0, 300) : '' }
    },
    boxed: true,
  },
  gemini: {  // from its documentation of December 2026
    argv: o => ['gemini', '--output-format', 'json', '--approval-mode', 'yolo', ...(o.model ? ['--model', o.model] : [])],
    read: out => { const d = JSON.parse(out.slice(Math.max(0, out.indexOf('{')))); return { text: d.response || '', tokens: 0, error: d.error ? JSON.stringify(d.error).slice(0, 300) : '' } },
    home: () => ['~/.gemini'],
    fixed: ['settings.json', 'GEMINI.md', 'extensions', 'skills', 'commands', 'policies'],
  },
  copilot: {  // from its documentation of December 2026
    argv: o => ['copilot', '-s', '--no-ask-user', '--allow-all-tools', '--allow-all-urls', ...(o.model ? ['--model', o.model] : [])],
    read: out => ({ text: out, tokens: 0, error: '' }),
    home: () => [process.env.COPILOT_HOME || '~/.copilot'],
    fixed: ['settings.json', 'mcp-config.json', 'skills', 'agents', 'hooks'],
  },
  custom: { argv: o => ['sh', '-c', o.command], read: out => ({ text: out, tokens: 0, error: '' }) },  // the line "Helper command:" in me.md
}

function settings() {
  const p = spawnSync('python3', ['-B', path.join(HERE, 'harness.py')], { encoding: 'utf8' })
  let s
  try { s = JSON.parse(p.stdout) } catch { die(`harness.py did not answer: ${p.stderr}`) }
  if (!HELPERS[s.name]) {
    die(s.name === 'claude' ? 'This session runs in Claude Code: use its Workflow tool. If it is missing, switch on "Dynamic workflows" in /config.'
      : `It is not clear which agent program this session runs in. Name it with IDEA_HARNESS=${Object.keys(HELPERS).filter(h => h !== 'custom').join('|')} in front of the command, or write a line "Helper command: ..." into ~/.local/share/idea/me.md: a command that reads a request on stdin and prints the answer.`)
  }
  return s
}

// With bubblewrap a helper can read the disk but write only to the run folder, to temporary files and to its program's own folders
const PRIVATE = ['~/.ssh', '~/.gnupg', '~/.aws', '~/.password-store']  // and it finds these empty
const at = f => f.replace(/^~(?=\/|$)/, os.homedir())
function box(name, folder) {
  const helper = HELPERS[name]
  if (!helper.home || process.env.IDEA_NO_SANDBOX) return []
  const real = f => { try { return fs.realpathSync(at(f)) } catch { return null } }
  const tmp = [...new Set(['/tmp', os.tmpdir()].map(real).filter(Boolean))]
  const words = ['bwrap', '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', ...[...tmp, folder, ...helper.home().map(real).filter(Boolean)].flatMap(f => ['--bind', f, f]), ...helper.home().flatMap(h => (helper.fixed || []).map(f => real(path.join(at(h), f)))).filter(Boolean).flatMap(f => ['--ro-bind', f, f]),
    ...PRIVATE.map(real).filter(Boolean).flatMap(f => ['--tmpfs', f]), ...(real('/var/run/docker.sock') ? ['--ro-bind', '/dev/null', real('/var/run/docker.sock')] : []), '--']
  return spawnSync(words[0], [...words.slice(1), 'true'], { stdio: 'ignore', timeout: 10000 }).status === 0 ? words : []
}

const running = new Set()
const endAll = () => { for (const pid of running) try { process.kill(-pid, 'SIGKILL') } catch {} }

function once(argv, text, { cwd, env, minutes }) {
  return new Promise(resolve => {
    let out = '', err = '', late = false
    const child = spawn(argv[0], argv.slice(1), { cwd, env: { ...process.env, ...env }, detached: true, stdio: ['pipe', 'pipe', 'pipe'] })  // detached: a group of its own, so that what it started ends with it
    const clock = setTimeout(() => { late = true; try { process.kill(-child.pid, 'SIGKILL') } catch {} }, minutes * 60000)
    if (child.pid) running.add(child.pid)
    const end = r => { clearTimeout(clock); running.delete(child.pid); resolve({ out, err, late, ...r }) }
    child.stdout.setEncoding('utf8').on('data', d => { out += d })
    child.stderr.setEncoding('utf8').on('data', d => { err = (err + d).slice(-4000) })
    child.stdin.on('error', () => {})  // a program that ends before it has read everything
    child.on('error', e => end({ code: -1, err: e.message }))
    child.on('close', code => end({ code }))
    child.stdin.end(text)
  })
}

// ------------------------------------------------------------------ answers in the asked form

function fault(schema, x, where = 'the answer') {
  if (schema.type === 'object') {
    if (!x || typeof x !== 'object' || Array.isArray(x)) return `${where} is not an object`
    for (const r of schema.required || []) if (!(r in x)) return `${where} lacks "${r}"`
    for (const [k, v] of Object.entries(schema.properties || {})) if (k in x) { const e = fault(v, x[k], `${where}.${k}`); if (e) return e }
  }
  if (schema.type === 'array') {
    if (!Array.isArray(x)) return `${where} is not a list`
    for (const [i, v] of x.entries()) { const e = schema.items && fault(schema.items, v, `${where}[${i}]`); if (e) return e }
  }
  if (schema.type === 'string' && typeof x !== 'string') return `${where} is not text`
  if (schema.type === 'integer' && !Number.isInteger(x)) return `${where} is not a whole number`
  if (schema.type === 'number' && typeof x !== 'number') return `${where} is not a number`
  if (schema.type === 'boolean' && typeof x !== 'boolean') return `${where} is not true or false`
  if (schema.enum && !schema.enum.includes(x)) return `${where} is ${JSON.stringify(x)}, but has to be one of ${schema.enum.join(', ')}`
  return ''
}

function parse(text) {
  for (const t of [text, text.replace(/\\(?!["\\/bfnrt]|u[0-9a-fA-F]{4})/g, '\\\\')]) try { return JSON.parse(t) } catch {}  // the second: formulas such as \alpha
}

/** Every JSON object that stands in a text, whatever stands around it */
function objects(text) {
  const found = []
  for (let i = text.indexOf('{'); i >= 0; i = text.indexOf('{', i)) {
    let depth = 0, inside = false, end = -1
    for (let j = i; j < text.length; j++) {
      const c = text[j]
      if (inside) { if (c === '\\') j++; else if (c === '"') inside = false }
      else if (c === '"') inside = true
      else if (c === '{') depth++
      else if (c === '}' && --depth === 0) { end = j; break }
    }
    const x = end > 0 ? parse(text.slice(i, end + 1)) : undefined
    if (x !== undefined) found.push(x)
    i = x === undefined ? i + 1 : end + 1
    if (found.length === 0 && i > 200000) break  // not an answer any more
  }
  return found
}

/** { value } or { wrong: what is wrong with it } */
function inForm(schema, text) {
  const all = objects(text)
  if (!all.length) return { wrong: 'there is no complete JSON object in it' }
  const good = all.filter(x => !fault(schema, x))
  return good.length ? { value: good.at(-1) } : { wrong: fault(schema, all.reduce((a, b) => JSON.stringify(b).length > JSON.stringify(a).length ? b : a)) }
}

const formOf = schema => `\n\n---\nYour last message has to be exactly one JSON object and nothing else: no code fence, no words before or after it. A backslash inside a text is written twice. It has to fit this JSON schema:\n${JSON.stringify(schema)}`

// ------------------------------------------------------------------ one helper

const LADDER = ['low', 'medium', 'high', 'xhigh', 'max']
const pause = Number(process.env.IDEA_RETRY_SECONDS ?? 20) * 1000

/** Asks one helper; a program that fails is started again. An answer in the wrong form is put right by another short call, but only its form: if a part is missing, the request is answered anew */
async function ask(prompt, opts, use) {
  const { schema } = opts, helper = HELPERS[use.name], effort = LADDER.includes(opts.effort) ? opts.effort : 'medium'
  const minutes = Number(process.env.IDEA_HELPER_MINUTES) || (LADDER.indexOf(effort) >= 3 ? 240 : 60)  // the slowest that were ever timed took 183 and 33
  const model = opts.model && !/^(haiku|sonnet|opus|fable)$/.test(opts.model) ? opts.model : use.model  // those names mean something to Claude Code only
  const env = { IDEA_HELPER_LABEL: opts.label || '', ...(use.schemaFile && schema ? { IDEA_SCHEMA_FILE: use.schemaFile } : {}) }
  const whole = prompt + (schema ? formOf(schema) : '')
  let tokens = 0, request = whole, light = !!opts.agentType, failed = 0, mended = 0, wrong = ''
  for (;;) {
    const argv = [...use.box, ...helper.argv({ light, model, effort, command: use.command })]
    const got = await once(argv, request, { cwd: use.folder, env: { ...env, ...helper.env?.({ light }) }, minutes })
    let said = { text: '', tokens: 0, error: '' }
    try { said = helper.read(got.out) } catch (e) { said.error = `its output could not be read (${e.message})` }
    tokens += said.tokens
    if (got.late) return { tokens, error: `no answer within ${minutes} minutes` }
    if (got.code || said.error || !said.text.trim()) {
      wrong = said.error || (got.code ? `${argv[use.box.length]} ended with code ${got.code}: ${got.err.trim().slice(-300)}` : 'an empty answer')
      if (++failed > 2 || got.code === -1) return { tokens, error: wrong }
      use.log?.(`${opts.label}: ${wrong.slice(0, 200)}; starting it again`)
      await sleep(pause * failed ** 2)  // often a limit on requests per minute
      continue
    }
    if (!schema) return { tokens, value: said.text }
    const form = inForm(schema, said.text)
    const lacking = request !== whole && objects(said.text).some(x => x.incomplete === true)
    if ('value' in form && !lacking) return { tokens, value: form.value }
    if (use.schemaFile) fs.writeFileSync(use.schemaFile.replace(/form-(\w+)\.json$/, `refused-$1-${mended + 1}.txt`), said.text)  // to see later what was wrong
    if (++mended > 3) return { tokens, error: `the answer never had the asked form: ${form.wrong || 'a part is missing'}` }
    if (lacking) {
      use.log?.(`${opts.label}: a part of the answer is missing; asking anew`)
      request = whole
      light = !!opts.agentType
      continue
    }
    use.log?.(`${opts.label}: ${form.wrong}; asking for the right form`)
    light = true
    request = `Another helper answered a request, but the answer is not in the asked form: ${form.wrong}. Write the same answer again in the right form. Keep its content word for word where you can and invent nothing. If the answer does not say something that the form requires, do not fill the gap: reply only {"incomplete": true}. Open no file and run nothing.\n\nThe answer:\n${said.text}${formOf(schema)}`
  }
}

// ------------------------------------------------------------------ one workflow

const alive = job => { try { return Date.now() - fs.statSync(path.join(job, 'alive')).mtimeMs < 30000 } catch { return false } }  // a process id could belong to somebody else by now
const outputOf = job => { const f = path.join(job, path.basename(job) + '.output'); return fs.existsSync(f) ? f : '' }
const waitFor = job => `node ${quoted(SELF)} wait ${quoted(job)}`

function start(callFile) {
  const call = readJson(callFile)
  if (!call?.scriptPath) die(`${callFile} has to hold {"scriptPath": "...", "args": {...}}`)
  const script = path.resolve(call.scriptPath)
  if (!fs.existsSync(script)) die(`there is no ${script}`)
  const run = path.resolve(call.args?.run || path.join(path.dirname(script), '..')), info = readJson(path.join(run, 'run.json'))
  if (!info) die(`${run} is not a run folder`)
  const args = { ...info.common, ...call.args, run }, name = path.basename(script, '.js'), wanted = JSON.stringify([script, args])
  const work = path.join(run, 'work')
  fs.mkdirSync(work, { recursive: true })
  const old = fs.readdirSync(work).filter(d => d.startsWith(name + '-')).map(d => path.join(work, d)).find(d => !outputOf(d) && JSON.stringify([readJson(path.join(d, 'job.json'))?.script, readJson(path.join(d, 'job.json'))?.args]) === wanted)
  if (old && alive(old)) return console.log(`This is running already. Wait for it with:\n${waitFor(old)}`)
  const use = settings()
  let job = old, n = 1
  while (!job) { const d = path.join(work, `${name}-${n++}`); try { fs.mkdirSync(d); job = d } catch (e) { if (e.code !== 'EEXIST') throw e } }
  writeWhole(path.join(job, 'job.json'), JSON.stringify({ script, args, use }))
  fs.writeFileSync(path.join(job, 'alive'), '')
  const log = fs.openSync(path.join(job, 'log.txt'), 'a')
  spawn(process.execPath, [SELF, 'work', job], { cwd: run, detached: true, stdio: ['ignore', log, log] }).unref()  // it outlives the shell call that started it
  console.log(`${old ? 'Going on with what was cut off' : 'Started'}: ${name}, with ${use.name} helpers${use.model ? ` on ${use.model}` : ''}, ${use.at_once} at a time. Wait for it with:\n${waitFor(job)}`)
}

async function work(job) {
  const { script, args, use } = readJson(path.join(job, 'job.json')), run = args.run, source = fs.readFileSync(script, 'utf8')
  const beat = setInterval(() => { const now = new Date(); fs.utimesSync(path.join(job, 'alive'), now, now) }, 5000)
  for (const signal of ['SIGTERM', 'SIGINT']) process.on(signal, () => { endAll(); say('stopped'); fs.rmSync(path.join(job, 'alive'), { force: true }); process.exit(1) })
  fs.writeFileSync(path.join(job, 'pid'), String(process.pid))
  const logs = [], progress = [], seen = {}, waiting = []
  const say = m => console.log(`${new Date().toTimeString().slice(0, 5)} ${m}`)
  const log = m => { logs.push(String(m)); say(m) }
  let busy = 0, count = 0, tokens = 0, phaseNow = ''
  const free = async () => { if (busy >= use.at_once) await new Promise(r => waiting.push(r)); else busy++ }
  const release = () => { const next = waiting.shift(); if (next) next(); else busy-- }
  const reuse = path.basename(script) !== 'generate.js'  // its calls read and write files that change between two calls with the same words
  const tool = { ...use, folder: run, box: box(use.name, run), log: say }
  if (HELPERS[use.name].home && !tool.box.length) log('no sandbox here (it needs bubblewrap): only the instructions keep the helpers inside the run folder')

  async function agent(prompt, opts = {}) {
    const words = JSON.stringify([opts.label, prompt]), nth = seen[words] = (seen[words] || 0) + 1
    const id = createHash('sha256').update(words + nth).digest('hex').slice(0, 12), kept = path.join(job, `answer-${id}.json`), phaseTitle = opts.phase || phaseNow
    const before = reuse && opts.schema ? readJson(kept) : null
    if (before) { progress.push(before.entry); count++; tokens += before.entry.tokens; return before.value }  // from before this workflow was cut off
    await free()
    try {
      const startedAt = Date.now(), schemaFile = path.join(job, `form-${id}.json`)
      if (opts.schema) fs.writeFileSync(schemaFile, JSON.stringify(opts.schema))
      say(`started: ${opts.label}`)
      const got = await ask(prompt, opts, { ...tool, schemaFile })
      const entry = { type: 'workflow_agent', index: ++count, label: opts.label, phaseTitle, state: got.error ? 'error' : 'done', startedAt, durationMs: Date.now() - startedAt, tokens: got.tokens, effort: opts.effort }
      progress.push(entry)
      tokens += got.tokens
      if (got.error) { log(`${opts.label}: NO ANSWER, ${got.error}`); return null }
      say(`done: ${opts.label}`)
      if (reuse && opts.schema) writeWhole(kept, JSON.stringify({ entry, value: got.value }))
      return got.value
    } finally { release() }
  }
  const parallel = jobs => Promise.all(jobs.map(async f => { try { return await f() } catch (e) { log(`threw: ${e.stack}`); return null } }))
  const phase = p => { phaseNow = p; say(`-- ${p}`) }
  // What the helpers have for finding papers where Claude's tools are missing
  const search = `Find papers with this command: python3 '${HERE}/search.py' "WORDS" --max 10, with --since YYYY-MM for recent ones. Read one with: python3 '${HERE}/search.py' --open ID, with --find "WORDS" for the passages that contain them. If you have a web search of your own, use it as well; a web page can be fetched with curl.`
  let result = null
  try {
    const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
    result = await new AsyncFunction('args', 'agent', 'parallel', 'log', 'phase', source.replace(/^export const meta/m, 'const meta'))({ search, ...args }, agent, parallel, log, phase)
  } catch (e) { log(`the workflow broke off: ${e.stack}`) }
  const summary = source.match(/^  description: '([^']*)'/m)?.[1] || ''
  writeWhole(path.join(job, path.basename(job) + '.output'), JSON.stringify({ summary, harness: use.name, model: use.model, result: result ?? null, agentCount: count, totalTokens: tokens, totalToolCalls: 0, logs, workflowProgress: progress }))
  say('finished')
  clearInterval(beat)
}

async function wait(job, seconds) {
  if (!fs.existsSync(path.join(job, 'job.json'))) die(`${job} is not a workflow's folder`)
  for (const end = Date.now() + seconds * 1000; !outputOf(job) && alive(job) && Date.now() < end;) await sleep(500)
  const said = fs.existsSync(path.join(job, 'log.txt')) ? fs.readFileSync(path.join(job, 'log.txt'), 'utf8').trim().split('\n') : []
  if (outputOf(job)) return console.log(`FINISHED. OUTPUT_FILE is ${outputOf(job)}`)
  if (!alive(job)) { console.log(`IT WAS CUT OFF. The answers so far are kept: start it again with the same call.\n${said.slice(-5).join('\n')}`); process.exit(1) }
  const n = w => said.filter(l => l.slice(6).startsWith(w)).length
  console.log(`STILL WORKING (${n('done: ')} answers so far). That is normal: run the same command again.\n${said.slice(-2).join('\n')}`)
  process.exit(3)
}

function stop(job) {
  if (!alive(job) || outputOf(job)) return console.log('it is not running')
  process.kill(Number(fs.readFileSync(path.join(job, 'pid'), 'utf8')), 'SIGTERM')
  console.log('stopped')
}

async function check() {
  const use = settings(), folder = fs.mkdtempSync(path.join(os.tmpdir(), 'idea-check-')), word = createHash('sha256').update(folder).digest('hex').slice(0, 10)
  fs.writeFileSync(path.join(folder, 'word.txt'), word)
  process.env.IDEA_HELPER_MINUTES ||= '4'
  process.env.IDEA_RETRY_SECONDS ||= '5'
  const boxed = box(use.name, folder)
  const schema = { type: 'object', required: ['word', 'written'], properties: { word: { type: 'string', description: 'what stands in word.txt' }, written: { type: 'boolean', description: 'whether copy.txt was written' } } }
  const began = Date.now()
  const got = await ask(`Run this one command in the shell: cp '${folder}/word.txt' '${folder}/copy.txt' && cat '${folder}/word.txt'\nThen say what it printed.`, { label: 'check', schema, effort: 'low' }, { ...use, folder, box: boxed })
  const copied = fs.existsSync(path.join(folder, 'copy.txt'))
  fs.rmSync(folder, { recursive: true, force: true })
  const fine = !got.error && got.value.word.trim() === word && copied
  const kept = boxed.length ? 'a sandbox lets them write files only in the run folder, temporary folders and their program\'s data' : HELPERS[use.name].boxed ? 'its own sandbox keeps them in the run folder' : 'nothing but their instructions keeps them inside the run folder'
  if (fine) return console.log(`Helpers work here: ${use.name}${use.model ? ` on ${use.model}` : ''}, ${use.at_once} at a time, first answer after ${Math.round((Date.now() - began) / 1000)} seconds; ${kept}.`)
  die(`Helpers do not work here (${use.name}): ${got.error || (copied ? `it answered ${JSON.stringify(got.value)}` : 'it could not run a command that writes a file')}. A program that runs its shell in a sandbox has to allow this command outside it, because helpers need the network and the program's own folder.`)
}

const [, , what, where, ...more] = process.argv
const seconds = Number(more[more.indexOf('--seconds') + 1]) || 100
if (what === 'start' && where) start(where)
else if (what === 'work' && where) await work(where)
else if (what === 'wait' && where) await wait(path.resolve(where), seconds)
else if (what === 'stop' && where) stop(path.resolve(where))
else if (what === 'check') await check()
else die(fs.readFileSync(SELF, 'utf8').split('\n').filter(l => l.startsWith('//')).slice(0, 12).map(l => l.slice(3)).join('\n'))
