export const meta = {
  name: 'idea-generate',
  description: 'IDEAgent loop: write first drafts one after another, each judged by separate isolated agents',
  phases: [{ title: 'Generate', detail: 'per draft: one writer, one summariser, four judges, one check against the earlier drafts' }],
}
// args: { ...common, efforts?: { ideator: "high", ... } to set one stage by hand, rules?: "..." }
// The number of drafts comes from build.py. After a stop, launch this again as a NEW run with the same
// args: answers on disk are reused.
const A = typeof args === 'string' ? JSON.parse(args) : args
const RUN = A.run
const RULES_NOTE = `Skip the project's shared notes: the session that started you has read them, and the rules that bind every agent are these: ${A.rules || 'no commits, no pushes, no GPU work, leave running services alone, change and download nothing outside the run folder'}. Start every script of your own with "bash '${A.run}/kit/limited.sh'" in front of its command: it stops the script at 4 GB of memory or 10 minutes. If a test does not fit into that, make it smaller or say that it could not be done.`
// Effort: A.effort is this run's level. "most" is a step's ceiling, because simple steps gain nothing from more.
const LADDER = ['low', 'medium', 'high', 'xhigh', 'max']
const level = (most = 'max') => LADDER[Math.min(LADDER.indexOf(A.effort || 'high'), LADDER.indexOf(most))]
// A.bulk: a cheaper model for searching and simple judging, when the session itself runs on a dearer one.
const BULK = A.bulk ? { model: A.bulk } : {}
// Closed calls run on a light helper type that has only Read and Write. A session that does not know it uses the ordinary type.
let helper = A.helper ? { agentType: A.helper } : {}, silent = 0
async function light(prompt, opts) {
  if (helper.agentType) {
    try {
      const got = await agent(prompt, { ...opts, ...helper })
      if (got != null) return got
      log(`${opts.label}: no answer from the light helper; asking the ordinary one`)
      if (++silent >= 2) helper = {}  // it does not work here, so stop trying
    } catch (e) {
      log(`helper type ${A.helper} did not start (${String((e && e.message) || e).slice(0, 160)}); using the ordinary one`)
      helper = {}
    }
  }
  return agent(prompt, opts)
}
const EFFORT = { ideator: level(), critic: level('high'), rubric: level('high'), judge: level('high'), soundness: level('medium'), signature: 'low', ...(A.efforts || {}) }
const pad = r => String(r).padStart(3, '0')
const STEP = { type: 'object', required: ['status', 'of', 'n', 'stages', 'drafts', 'note'], properties: {
  status: { type: 'string', enum: ['PENDING', 'COMPLETE', 'BAD', 'ERROR'] },
  of: { type: 'integer', description: 'the value of "of" in the printed JSON' },
  n: { type: 'integer', description: 'the value of "n" in the printed JSON' },
  stages: { type: 'array', items: { type: 'string' }, description: 'the "stages" list, in the printed order' },
  drafts: { type: 'integer' }, note: { type: 'string', description: 'the "note" value, or empty' } } }

const stepPrompt = r => `Run exactly this one command with Bash, once, and copy the single JSON line it prints into your structured answer. Do nothing else: no other commands, no notes, no web, no commits.

python3 '${RUN}/kit/step.py' '${RUN}' ${r}`
const answerPrompt = (r, k) => `Answer ONE model call of an idea-generation tool.

1. Read this file in full with the Read tool: ${RUN}/gen/asks/r${pad(r)}-${k}.md
   It holds a system message and a user message, and it names the file to write your answer to.
2. Answer as the model those messages address, from your own knowledge and judgment.
3. Write only the answer to the path the file names, with the Write tool.

This is a closed call. Open no other file and do not search the web. ${RULES_NOTE} If the file asks for JSON, write exactly one valid JSON object with every required key and no code fence.

Then reply with the single word: done`

log(`run folder: ${A.run}`)  // status.py looks for this line when a result was never saved
phase('Generate')
let errors = 0, drafts = 0, refused = 0, total = 0
// three rounds per draft, about seven if every draft needs a repair
for (let r = 1; r <= (total || 10) * 10 + 20; r++) {
  const s = await agent(stepPrompt(r), { label: `step ${r}`, phase: 'Generate', schema: STEP, effort: 'low', model: 'haiku' })
  if (!s || s.status === 'ERROR') {
    log(`step ${r} failed: ${s ? s.note.slice(0, 300) : 'no reply'}`)
    if (++errors >= 3) return { ended: 'FAILED', round: r, drafts, note: s ? s.note : 'no reply' }
    continue
  }
  total = s.of
  if (s.drafts > drafts) { drafts = s.drafts; log(`${drafts} written so far, of ${total} plus any repairs`) }
  if (s.status === 'COMPLETE') return { ended: 'COMPLETE', round: r, drafts: s.drafts }
  refused = s.status === 'BAD' ? refused + 1 : 0
  if (refused) log(`round ${r}: asking ${s.n} call(s) again`)
  if (refused >= 5) return { ended: 'FAILED', round: r, drafts, note: `the same call was refused five times; see ${RUN}/gen/calls/*.rejected` }
  await parallel(Array.from({ length: s.n }, (_, k) => () => {
    const stage = s.stages[k] || 'call'
    return light(answerPrompt(r, k), { label: `draft ${drafts + 1}: ${stage}`, phase: 'Generate', effort: EFFORT[stage] || level('high'), ...(stage === 'ideator' ? {} : BULK) })
  }))
}
return { ended: 'ROUND LIMIT', drafts }
