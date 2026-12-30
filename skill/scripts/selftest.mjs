// Runs a workflow script with pretend helpers, for selftest.py. No model is called.
// usage: node selftest.mjs WORKFLOW.js ARGS.json OUT.json [scenario,scenario,...]
//   kill:REGEX[:TIMES]  helpers whose label matches give no answer (the first TIMES times)     no-helper | silent-helper  the light helper type is unknown | never answers
//   left:K              only the first K drafts of a round pass the quick check                 stand:K                    only K ideas stand after the second check
//   repeat              the chooser names draft 3 a repeat of draft 1
//        node selftest.mjs --as-helper      one pretend helper of workflow.mjs: the request on stdin, the answer on stdout; FAKE_MOOD says how it misbehaves
import fs from 'fs'
const helping = process.argv[2] === '--as-helper'
const [,, file, argsFile, outFile, scenario = ''] = helping ? [] : process.argv
const job = helping ? (() => { try { return JSON.parse(fs.readFileSync(process.env.IDEA_SCHEMA_FILE.replace(/[^/]*$/, 'job.json'), 'utf8')) } catch { return { args: {} } } })() : null
const source = helping ? '' : fs.readFileSync(file, 'utf8')
const args = helping ? job.args : JSON.parse(fs.readFileSync(argsFile, 'utf8'))
const logs = [], calls = [], progress = [], killed = {}
const wants = Object.fromEntries(scenario.split(',').filter(Boolean).map(s => [s.split(':')[0], s.split(':').slice(1)]))
const problem = m => logs.push('!! ' + m)

// What the real tool refuses
const meta = source.match(/^export const meta = (\{[\s\S]*?\n\})/)
if (!meta) problem('the script does not start with export const meta')
else if (/\$\{|\.\.\.|\(\)/.test(meta[1])) problem('meta is not a plain literal')
if (/Date\.now|Math\.random|new Date\(\)/.test(source)) problem('the script reads the clock or rolls dice')
function sound(s, at = '$') {  // every required name exists
  if (!s || typeof s !== 'object') return
  for (const r of s.required || []) if (!(r in (s.properties || {}))) problem(`schema ${at}: ${r} is required but not described`)
  for (const [k, v] of Object.entries(s.properties || {})) sound(v, `${at}.${k}`)
  if (s.items) sound(s.items, at + '[]')
}
const bare = s => Array.isArray(s) ? s.map(bare) : s && typeof s === 'object' ? Object.fromEntries(Object.entries(s).filter(([k, v]) => !(k === 'description' && typeof v === 'string')).map(([k, v]) => [k, bare(v)])) : s
function bad(schema, x, at = '$') {
  if (schema.type === 'object') { if (!x || typeof x !== 'object') return `${at} not an object`; for (const r of schema.required || []) if (!(r in x)) return `${at}.${r} missing`; for (const [k, v] of Object.entries(schema.properties || {})) if (k in x) { const e = bad(v, x[k], `${at}.${k}`); if (e) return e } }
  if (schema.type === 'array') { if (!Array.isArray(x)) return `${at} not a list`; for (const [i, v] of x.entries()) { const e = schema.items && bad(schema.items, v, `${at}[${i}]`); if (e) return e } }
  if (schema.type === 'string' && typeof x !== 'string') return `${at} not text`
  if (schema.type === 'integer' && !Number.isInteger(x)) return `${at} not a whole number`
  if (schema.type === 'boolean' && typeof x !== 'boolean') return `${at} not true or false`
  if (schema.enum && !schema.enum.includes(x)) return `${at} ${x} not allowed`
  return ''
}
function fake(schema, hint = 'x', n = 2) {
  if (schema.enum) return schema.enum[0]
  if (schema.type === 'object') return Object.fromEntries(Object.entries(schema.properties).map(([k, v]) => [k, fake(v, k, n)]))
  if (schema.type === 'array') return Array.from({ length: n }, (_, i) => fake(schema.items, hint + (i + 1), n))
  if (schema.type === 'integer') return 1
  if (schema.type === 'boolean') return true
  return `(${hint})`
}
const CYCLE = ['SURVIVES', 'NARROWED', 'NARROWED', 'REFUTED', 'SURVIVES', 'NARROWED', 'MERGED', 'NARROWED', 'NARROWED', 'SURVIVES', 'NARROWED', 'NARROWED']
const START = args.start || 0
let titles = 0

function answer(L, prompt, opts) {
  const item = k => fake(opts.schema.properties[k].items)
  // quick.js
  if (L === 'directions') return { areas: ['area one', 'area two', 'area three'], directions: Array.from({ length: args.fresh || 2 * args.keep }, (_, i) => ({ area: ['area one', 'area two'][i % 2], direction: `direction ${START + i + 1}`, papers: ['2401.00001'] })) }
  if (/^(plain )?writer \d/.test(L)) return { ...fake(opts.schema), title: `Card ${++titles}` }
  if (/^check \d/.test(L)) return { results: L.slice(6).split('+').map(Number).map(n => {
    const place = n - START, passes = wants.left ? place <= Number(wants.left[0]) : place % 5 !== 2 || (args.fresh + args.plain) < 5
    const v = item('results'), verdict = !passes ? 'REFUTED' : place % 2 ? 'NARROWED' : 'SURVIVES'
    return { ...v, card: n, verdict, in_one_sentence: `one sentence of draft ${n}`, answered_by: passes ? '' : 'Some paper, 2401.00001: "passage"', final: { ...v.final, title: `Title of draft ${n}`, question: `Question of draft ${n}, unlike D02 and the original draft` } }
  }) }
  if (L === 'choose') {
    const ids = [...prompt.matchAll(/^IDEA (\d+):/gm)].map(m => Number(m[1]))
    return { order: [...ids].reverse().map(card => ({ card, why: `why ${card}`, holds_it_back: `what holds ${card} back` })), repeats: wants.repeat && ids.includes(START + 1) && ids.includes(START + 3) ? [{ card: START + 3, same_as: START + 1 }] : [] }
  }
  // the long pipeline
  if (L.startsWith('check:')) return { verdicts: prompt.match(/REFUTE each of these research ideas: ([D0-9, ]+)/)[1].trim().split(', ').map(id => { const v = item('verdicts'), verdict = CYCLE[(Number(id.slice(1)) - 1) % 12]; return { ...v, id, verdict, merged_into: verdict === 'MERGED' ? 'D01' : '', answered_by: verdict === 'REFUTED' ? 'Some paper, 2401.00001: "passage"' : '', in_one_sentence: `one sentence of ${id}`, final: { ...v.final, title: `Title of ${id}`, question: `Question of ${id}, compared with D02 and the original draft` } } }) }
  if (L === 'pick') return { picked: Array.from({ length: args.keep }, (_, i) => ({ card: i * 2 + 1, why: 'good' })), repeats: 'none', empty_areas: 'area three' }
  if (L.startsWith('write out')) return { title: L.slice(11), text: `Full text of ${L.slice(11)}. ` + 'word '.repeat(1200) }
  if (L.startsWith('plain prompt')) return { title: L, text: `Text of ${L}. ` + 'word '.repeat(1200) }
  // both
  if (L.startsWith('recheck:')) return { results: L.slice(8).split('+').map(id => { const v = item('results'), k = Number(id.slice(1)), falls = wants.stand ? k > Number(wants.stand[0]) : k === 5; return { ...v, id, stands: falls ? 'falls' : k % 2 ? 'stands after changes' : 'stands', falls_because: falls ? 'paper Z, "passage"' : '', novelty_verdict: falls ? 'answered' : 'still open', amended: k % 2 ? [{ part: 'predictions', text: `Amended prediction (${id}), unlike P01` }] : [], bottom_line: `bottom line ${id}` } }) }
  if (L.startsWith('scorer')) { const ids = [...new Set(prompt.match(/final\/(P\d\d)/g).map(s => s.slice(6)))]; return { ...fake(opts.schema), scores: ids.map(id => { const k = Number(id.slice(1)), s = Math.min(3, 1 + (k % 3)); return { ...item('scores'), id, scored: true, sharpness: s, depth: s, grounding: 2, generality: 2, novelty: s, significance: s, rigour: 2, either_way: 3, pilot_odds: Math.min(95, 30 + 5 * k), interest_fit: 1 + (k % 5) } }), ranking: [...ids].sort() } }
  return opts.schema ? fake(opts.schema) : 'done'
}
if (helping) {
  const prompt = fs.readFileSync(0, 'utf8'), L = process.env.IDEA_HELPER_LABEL, mood = process.env.FAKE_MOOD || '', form = process.env.IDEA_SCHEMA_FILE
  const first = () => { const f = `scratch-${mood}-${L.replace(/\W/g, '-')}`; const is = !fs.existsSync(f); fs.writeFileSync(f, ''); return is }
  if (!form) { console.log('{"word": "none", "written": false}'); process.exit() }
  if (mood === 'crash' || mood === 'crash-once' && first()) { console.error('out of order'); process.exit(9) }
  if (mood === 'hang-last' && L === 'scorer 3') await new Promise(r => setTimeout(r, 60000))
  const good = `scratch-good-${L.replace(/\W/g, '-')}`, mending = prompt.startsWith('Another helper answered')
  if (mending && mood === 'gap-once') { console.log('{"incomplete": true}'); process.exit() }
  if (mood === 'gap-once' && first()) { console.log('{"scores": "none"}'); process.exit() }
  const x = mending ? JSON.parse(fs.readFileSync(good, 'utf8')) : answer(L, prompt, { schema: JSON.parse(fs.readFileSync(form, 'utf8')) })
  if (mood === 'form-once' && !mending) { fs.writeFileSync(good, JSON.stringify(x)); console.log('Here it is: {"scores": []}'); process.exit() }
  const text = JSON.stringify(x)
  console.log(mood === 'chatty' ? `See [1] and {this}:\n\`\`\`json\n${text}\n\`\`\`\nI hope that helps {you}.` : mood === 'formula' ? text.replace('"(', '"\\alpha and \\sum (') : text)
  process.exit()
}
async function agent(prompt, opts = {}) {
  const L = opts.label || '', at = calls.length
  calls.push(L)
  if (opts.schema) sound(opts.schema)
  // From 16 February 2027 Claude Code gives no answer in auto mode for a form of more than 4,096 characters, descriptions not counted
  const form = opts.schema ? JSON.stringify(bare(opts.schema)).length : 0
  if (form > 4096) problem(`the answer form of ${L} has ${form} characters`)
  if (/undefined|\[object|NaN|@@/.test(prompt)) problem(`odd text in the prompt of ${L}: ${prompt.match(/.{0,40}(undefined|\[object|NaN|@@).{0,40}/s)?.[0]}`)
  if ('silent-helper' in wants && opts.agentType) return null
  if ('no-helper' in wants && opts.agentType) throw new Error(`agent type '${opts.agentType}' not found`)
  const done = { type: 'workflow_agent', index: at + 1, label: L, phaseTitle: opts.phase, state: 'done', startedAt: 1.79e12 + at * 1000, durationMs: 60000 * (1 + at % 7), tokens: 10000 + at, toolCalls: 3, effort: opts.effort }
  if (wants.kill && new RegExp(wants.kill[0]).test(L) && (killed[L] = (killed[L] || 0) + 1) <= Number(wants.kill[1] || 99)) { progress.push({ ...done, state: 'error' }); return null }
  progress.push(done)
  const x = answer(L, prompt, opts)
  if (opts.schema) { const e = bad(opts.schema, x); if (e) problem(`${L}: ${e}`) }
  if (process.env.PROMPTS) fs.appendFileSync(process.env.PROMPTS, `\n######## ${L}\n${prompt}\n`)
  return x
}
const parallel = async fs => Promise.all(fs.map(async f => { try { return await f() } catch (e) { problem('threw: ' + e.stack); return null } }))
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const result = await new AsyncFunction('args', 'agent', 'parallel', 'log', 'phase', source.replace(/^export const meta/m, 'const meta'))(args, agent, parallel, m => logs.push(m), p => logs.push(`-- ${p}`))
fs.writeFileSync(outFile, JSON.stringify({ summary: 'pretend', result, agentCount: calls.length, totalTokens: 10000 * calls.length, totalToolCalls: 3 * calls.length, logs, workflowProgress: progress }))
const count = {}
for (const p of progress) count[p.phaseTitle] = (count[p.phaseTitle] || 0) + 1
console.log(JSON.stringify({ workflow: file.split('/').pop(), helpers: calls.length, count, efforts: [...new Set(progress.map(p => p.effort))], logs }))
