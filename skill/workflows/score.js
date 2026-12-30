export const meta = {
  name: 'idea-score',
  description: 'Three independent scorers rate the unlabelled ideas, after both checks and the short test',
  phases: [{ title: 'Score', detail: 'three scorers, three reading orders, no labels' }],
}
// args: { ...common, ids: ["P01", ...], rules?: "..." }
const A = typeof args === 'string' ? JSON.parse(args) : args
const RUN = A.run
const RULES_NOTE = `Skip the project's shared notes: the session that started you has read them, and the rules that bind every agent are these: ${A.rules || 'no commits, no pushes, no GPU work, leave running services alone, change and download nothing outside the run folder'}. Start every script of your own with "bash '${A.run}/kit/limited.sh'" in front of its command: it stops the script at 4 GB of memory or 10 minutes. If a test does not fit into that, make it smaller or say that it could not be done.`
// Effort: A.effort is this run's level. "most" is a step's ceiling, because simple steps gain nothing from more.
const LADDER = ['low', 'medium', 'high', 'xhigh', 'max']
const level = (most = 'max') => LADDER[Math.min(LADDER.indexOf(A.effort || 'high'), LADDER.indexOf(most))]
// A.bulk: a cheaper model for searching and simple judging, when the session itself runs on a dearer one.
const BULK = A.bulk ? { model: A.bulk } : {}
const ALL = A.ids
const half = Math.floor(ALL.length / 2)
const ORDERS = [ALL, [...ALL].reverse(), ALL.slice(half).concat(ALL.slice(0, half))]
const CRIT = ['sharpness', 'depth', 'grounding', 'generality', 'novelty', 'significance', 'rigour', 'either_way']
const S = (description) => ({ type: 'string', description })
const I = (description) => ({ type: 'integer', description })
const RULES = `Follow the evidence rules in the brief exactly: paper IDs only from tool results or the texts you are given, no person's name in any query (paper authors included; a theory or paper title that contains a name is fine), nothing internal in any query, no paid API. ${RULES_NOTE}`

const SCORES = { type: 'object', required: ['scores', 'ranking', 'why_top_three', 'combine'], properties: {
  scores: { type: 'array', description: 'every idea', items: { type: 'object',
    required: ['id', 'gate', 'screen', 'scored', ...CRIT, 'reasons', 'viability', 'biggest_weakness', 'pilot_odds', 'interest_fit'],
    properties: {
      id: S('P01, P02, ...'), gate: S('each line of the topic gate: pass or fail, with a few words'), screen: S('R1 to R4: pass or fail, with a few words'), scored: { type: 'boolean' },
      ...Object.fromEntries(CRIT.map(c => [c, I('0 to 3')])),
      reasons: S('one short line per criterion, pointing at what in the text earns the score'),
      viability: S('V1 to V6 with a few words each'),
      biggest_weakness: S('one sentence'),
      pilot_odds: I('percent: your estimate that the written pilot does not stop the project'),
      interest_fit: I('1 to 5: how directly the idea speaks to the interests named in the brief. Not part of the total'),
    } } },
  ranking: { type: 'array', items: { type: 'string' }, description: 'every id, best first, by the quality of the question and design; no ties' },
  why_top_three: S('two or three sentences'),
  combine: S('which ideas ask nearly the same thing or could share one paper or one codebase, and which should not be mixed'),
} }
const scorePrompt = (order) => `You are an independent scorer of research ideas. You wrote none of them. Do not let the writing style sway you.
Read these two files first, in full: ${RUN}/judge-brief.md (the job, the topic gate, what is known, resources, evidence rules) and ${RUN}/kit/rubric.md.
Every idea has been checked twice for prior work and loopholes, has been repaired, and has had one short test of about the same size. The texts report the searches and the test as plain facts. Then read every idea in full, in this order: ${order.map(p => `${RUN}/final/${p}.md`).join(', ')}.
Open no other file in this folder: some say who wrote which idea or what the checkers thought, and would spoil your independence. ${RULES} You may open a cited paper when a score turns on it (${A.search ? `python3 '${RUN}/kit/search.py' --open ID` : 'load WebFetch, or the alphaXiv tool answer_pdf_queries, with ToolSearch'}), but you need not re-check everything.

(1) The topic gate, then the research screen R1 to R4. An idea that fails any line gets scored=false and 0 on every criterion.
(2) The eight criteria, 0 to 3, by the written level requirements. Be strict: a level is earned only if the text states what that level requires. Novelty is 1 where earlier work covers most of the question; 3 is possible, because two separate checkers have searched, but only where nothing listed answers even part of it. A result that is nearly forced costs points on sharpness and on being informative either way. A short test that went against the idea counts against the grounding of its hypothesis; one that could not be run counts neither way.
(3) Viability, recorded and not added to the score.
(4) Your estimate that the written pilot does not stop the project.
(5) One forced ranking of all of them, no ties, by scientific quality.
Scores on earlier lists bunched together, so use the full range and let the ranking show real differences. When you have scored them all, compare the ones you read first with the ones you read last on the same criterion and correct any drift.`

log(`run folder: ${A.run}`)  // status.py looks for this line when a result was never saved
phase('Score')
const scorers = []
for (let go = 0; go < 2 && scorers.length < 3; go++) {  // a scorer that gives no answer is replaced once
  const todo = [0, 1, 2].filter(i => !scorers.some(s => s.scorer === i + 1))
  if (go) log(`scoring again, because no answer came back: ${todo.map(i => i + 1).join(', ')}`)
  scorers.push(...(await parallel(todo.map(i => () =>
    agent(scorePrompt(ORDERS[i]), { label: `scorer ${i + 1}`, phase: 'Score', effort: level(), schema: SCORES }).then(r => r && { scorer: i + 1, ...r })))).filter(Boolean))
}
scorers.sort((a, b) => a.scorer - b.scorer)
if (!scorers.length) return { ended: 'FAILED', note: 'no scorer answered' }
if (scorers.length < 3) log(`only ${scorers.length} of 3 scorers answered`)
const mean = a => a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0
const table = ALL.map(id => {
  const rows = scorers.map(s => s.scores.find(x => x.id === id)).filter(Boolean)
  const totals = rows.map(r => r.scored ? CRIT.reduce((a, c) => a + r[c], 0) : 0)
  return { id, totals, mean: mean(totals), rank: mean(scorers.map(s => s.ranking.indexOf(id) + 1).filter(n => n > 0)), pilot: rows.map(r => r.pilot_odds), fit: rows.map(r => r.interest_fit) }
}).sort((a, b) => b.mean - a.mean || a.rank - b.rank)
log(table.map(t => `${t.id} ${t.mean.toFixed(1)}`).join(' | '))
const unscored = table.filter(t => !t.totals.length).map(t => t.id)
if (unscored.length) log(`NO SCORE for ${unscored.join(', ')}: no scorer covered them`)

return { table, scorers }
