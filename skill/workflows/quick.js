export const meta = {
  name: 'idea-quick',
  description: 'The first half of an idea run: look around, write twice as many short drafts as are wanted, check each one once, and put the survivors in order',
  phases: [
    { title: 'Look around', detail: 'two to four helpers: what is new or surprising, what is settled or disputed' },
    { title: 'Directions', detail: 'one helper gives every writer a different place to start' },
    { title: 'Write', detail: 'one fresh writer per draft, none sees another draft' },
    { title: 'Check', detail: 'one checker per two or three drafts: the published paper or the fatal flaw' },
    { title: 'Choose', detail: 'one reader puts the survivors in order and names repeats' },
  ],
}
// args: { ...common, topic: "one or two sentences", have?: "what is available", fresh: 8, plain: 2, looks: 2, start: 0, avoid?: "file with ideas that exist already", topUp?: true, rules?: "..." }
// The drafts are numbered from start + 1. A top-up round writes more of them for the same run and reads RUN/field.md instead of searching again.
// The topic may end up in search queries: keep it free of private detail.
// The writer's request is adapted from Table 18 of "El Agente Creativo" (Zhang et al., 2026, arXiv 2612.21016, CC BY 4.0). What was changed: https://github.com/kahngjoonkoh/idea-skill/blob/main/NOTICE
const A = typeof args === 'string' ? JSON.parse(args) : args
const RUN = A.run, START = A.start || 0, PLAIN = A.plain || 0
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
const S = (description) => ({ type: 'string', description })
const SEARCH = `${A.search || 'Load the paper tools with ToolSearch: select:mcp__claude_ai_alphaXiv__discover_papers,mcp__claude_ai_alphaXiv__answer_pdf_queries,mcp__claude_ai_alphaXiv__get_paper_content,WebSearch. If the three alphaXiv tools are not there, try the same names beginning with mcp__alphaxiv__ instead. If those are missing too, or ask for a sign-in, search arxiv.org with WebSearch and open the papers there.'}
Every paper ID and title comes from a tool result in this run, never from memory. Queries describe the subject only: no person's name (authors included), no project or company of ours. If a site refuses automated access, use another source.`

const FOUND = { type: 'object', required: ['papers', 'settled', 'disputed'], properties: {
  papers: { type: 'array', items: { type: 'object', required: ['id', 'title', 'year', 'found', 'leaves_open'], properties: { id: S('arXiv ID, or doi:10.xxxx/yyyy'), title: S('exact title from the tool result'), year: { type: 'integer' }, found: S('what it showed, one sentence'), leaves_open: S('one sentence') } } },
  settled: { type: 'array', items: { type: 'string' }, description: 'results a new idea must not simply rediscover, each with a paper ID' },
  disputed: { type: 'array', items: { type: 'string' }, description: 'findings that seem to contradict each other, or that nobody expected, with paper IDs' } } }
const DIRECTIONS = { type: 'object', required: ['areas', 'directions'], properties: {
  areas: { type: 'array', items: { type: 'string' }, description: 'every area, field or interest the topic names, one entry each' },
  directions: { type: 'array', items: { type: 'object', required: ['area', 'direction'], properties: { area: S('one entry of areas, word for word'), direction: S('one to three sentences: the tension, surprise or gap to start from') } } } } }
const CARD = { type: 'object', required: ['title', 'central_idea', 'why_it_matters', 'why_not_obvious', 'key_prediction'], properties: {
  title: S('a question a newcomer understands'), central_idea: S('the new question and the main claim; at most 90 words'), why_it_matters: S('what follows if it is true; at most 70 words'),
  why_not_obvious: S('the nearest intuition or earlier result, and how this differs; at most 100 words'), key_prediction: S('one observable prediction that tells this idea from the nearest alternative; at most 70 words') } }
const FINAL = { type: 'object', description: 'the idea as it should stand after your check, in plain language for a reader who does not know the field, one to three sentences per part. Do not mention a check, an earlier version or other ideas. If it is refuted, "question" gives the reason and the other parts stay empty',
  required: ['title', 'question', 'why_unknown', 'hypothesis', 'rivals', 'predictions', 'design', 'analysis_plan', 'outcomes', 'pilot', 'cost'], properties: {
    title: S('a question a newcomer understands'), question: S('one plain question'), why_unknown: S('the closest published results and exactly what they leave open'), hypothesis: S('what we expect and the reason'),
    rivals: S('what else could be true: the explanation a sensible reader would expect instead'), predictions: S('what each of the two predicts on a stated measure'), design: S('what is changed, what is held fixed, what is measured, and the main control'),
    analysis_plan: S('the comparison that decides, how many runs, and how the spread between runs is measured'), outcomes: S('what it means if the idea wins, if its rival wins, and if neither does'),
    pilot: S('the cheapest test that could end it, and the result that would end it'), cost: S('time and hardware, worked out roughly') } }
const CHECKED = { type: 'object', required: ['results'], properties: { results: { type: 'array', items: { type: 'object',
  required: ['card', 'verdict', 'in_one_sentence', 'answered_by', 'closest', 'searches', 'simulations', 'obvious_version', 'final', 'what_changed', 'weakest_point'], properties: {
    card: { type: 'integer', description: 'the number of the idea' }, verdict: { type: 'string', enum: ['SURVIVES', 'NARROWED', 'REFUTED'] }, in_one_sentence: S('the idea in one plain sentence, under 30 words'),
    answered_by: S('only if already answered: the paper and the passage; else empty'),
    closest: { type: 'array', items: { type: 'object', required: ['work', 'read', 'what_it_does', 'leaves_open'], properties: { work: S('title and ID or link'), read: S('full text | some pages | abstract | title only'), what_it_does: S('one sentence; do not mention the idea'), leaves_open: S('one sentence') } } },
    searches: S('what you searched for and did not find, as plain facts without your opinion; independent readers will see this'),
    simulations: S('for each number from a small simulation that "final" quotes: the path of its script and its settings; or none'),
    obvious_version: S('what a specialist would try first, and why it does not already settle this: false premise | works and is known | works but is not believed or not noticed'),
    final: FINAL, what_changed: S('what you changed from the original idea and why, in one sentence; or nothing'), weakest_point: S('the one thing most likely to sink it, one sentence') } } } } }
const RANKED = { type: 'object', required: ['order', 'repeats'], properties: {
  order: { type: 'array', description: 'every idea, best first', items: { type: 'object', required: ['card', 'why', 'holds_it_back'], properties: { card: { type: 'integer' }, why: S('one sentence'), holds_it_back: S('one sentence') } } },
  repeats: { type: 'array', description: 'only ideas that ask the same question with the same mechanism as a better one here; else empty', items: { type: 'object', required: ['card', 'same_as'], properties: { card: { type: 'integer', description: 'the weaker one' }, same_as: { type: 'integer', description: 'the better one' } } } } } }

log(`run folder: ${A.run}`)  // status.py looks for this line when a result was never saved
const ended = (note) => ({ ended: 'FAILED', start: START, note })
const AVOID = A.avoid ? `\nRead ${RUN}/${A.avoid} too: ideas that exist already. ` : ''

// 1. What is known. A top-up round has it on disk.
let looks = []
if (!A.topUp) {
  phase('Look around')
  const LOOKS = [
    ['new and surprising', 'Find what has been learned in the last two years, and above all results that surprised people, failed in an instructive way or contradict one another.'],
    ['settled and disputed', 'Find what is settled and must not simply be rediscovered, including in the older field this topic borrows from under other names, and what is still disputed.'],
    ['neighbouring fields', 'Find what other fields know about the same question under other names, and results there that nobody has carried over yet.'],
    ['assumed and untested', 'Find what most work on this topic takes for granted without a test: common measures, usual settings, explanations everybody repeats. Include work that questioned one of them.'],
  ].slice(0, A.looks || 2)
  looks = (await parallel(LOOKS.map(([key, ask]) => () => agent(`Take a quick look at the published work on a topic, so that new research ideas can start from what is known.

Topic: ${A.topic}
Your part: ${ask}

${SEARCH}
Return up to eight papers that matter most, the settled results and the disputed points. About six searches are enough; open the abstract of every paper you list. Write no files.
${RULES_NOTE}`, { label: `look: ${key}`, phase: 'Look around', schema: FOUND, effort: level('medium'), ...BULK })))).filter(Boolean)
  if (!looks.length) return ended('none of the searches came back')
  if (looks.length < LOOKS.length) log(`only ${looks.length} of ${LOOKS.length} searches came back`)
}
const papers = [...new Map(looks.flatMap(l => l.papers).map(p => [p.id, p])).values()]
const settled = looks.flatMap(l => l.settled), disputed = looks.flatMap(l => l.disputed)
const field = A.topUp ? `Read this file in full with the Read tool: ${RUN}/field.md`
  : `Papers:\n${papers.map(p => `- [${p.id}] ${p.title} (${p.year}). ${p.found} Leaves open: ${p.leaves_open}`).join('\n')}\n\nSettled:\n${settled.map(x => '- ' + x).join('\n')}\n\nDisputed or surprising:\n${disputed.map(x => '- ' + x).join('\n')}`
const have = A.have ? `\nAvailable to whoever carries it out: ${A.have}\n` : ''

// 2. A different place to start for every writer
phase('Directions')
const plan = await light(`You hand out starting points to people who will each write one research idea. You write no ideas yourself.

Topic: ${A.topic}

What a quick search found:
${field}
${AVOID ? AVOID + 'Your directions lead somewhere else.\n' : ''}
First list every area, field or interest that the topic names. Then give exactly ${A.fresh} directions. Every area gets at least one; the areas at the centre of the topic get more. A direction is one to three sentences that name a tension between results, a surprise, or something everyone assumes and nobody has tested, and why a question may hide there. Do not state a hypothesis, a design or an answer: that is the writer's work.

Make the directions differ in the kind of question too: where a known result should break down, which of two causes is at work, what stays constant while everything else changes, what a common measure misses, what an older field already knows under another name.
Open no ${A.topUp || A.avoid ? 'other ' : ''}file and search nothing.`, { label: 'directions', phase: 'Directions', schema: DIRECTIONS, effort: level('high') })
const directions = plan ? plan.directions.slice(0, A.fresh) : []
if (directions.length < A.fresh) {  // fill up from what the search found, so that no writer is left without a start
  log(`${directions.length} of ${A.fresh} directions came back; the rest start from what the search found`)
  const spare = [...disputed, ...papers.map(p => `${p.title} [${p.id}] leaves open: ${p.leaves_open}`)]
  for (let i = 0; directions.length < A.fresh; i++) directions.push({ area: 'the topic', direction: spare[i] || `Point ${i + 1} among the disputed or open ones in what the search found.` })
}
const areas = plan ? plan.areas : []
const uncovered = areas.filter(a => !directions.some(d => d.area === a))
if (uncovered.length) log(`NO DIRECTION for: ${uncovered.join(', ')}`)

// 3. The drafts
phase('Write')
const GOOD = `What counts as good here: a question with at least two explanations that predict different results; a cause rather than two things that go together; a reason that follows from known findings; not answered in print; it would change what people do or believe; either outcome teaches something.`
const ending = `The idea must stand alone, in plain language. Open no ${A.topUp ? 'other ' : ''}file and search nothing.`
const jobs = [
  ...directions.map((d, i) => () => light(`You are an independent proposer of scientific ideas. Return only the intellectual core of ONE research idea for this topic: ${A.topic}

This is not a grant proposal. Leave out workflow, lists of controls, settings and risk plans. Prefer a claim that is not obvious and has consequences, and commit to one central claim. Give only one distinguishing prediction. It must be able to fail: if the result already follows from how the study is set up, or from the definition of what is changed, find another.

Where to start: ${d.direction}
Explore from there and do not just answer that wording.

${GOOD}
${have}
What a quick search found:
${field}

${ending}`, { label: `writer ${START + i + 1}`, phase: 'Write', schema: CARD, effort: level() }).then(c => c && { card: START + i + 1, writer: 'fresh', area: d.area, direction: d.direction, ...c })),
  ...Array.from({ length: PLAIN }, (_, i) => () => light(`Propose the best original research idea you can think of on this topic: ${A.topic}
${have}
What a quick search found:
${field}

${ending}`, { label: `plain writer ${START + directions.length + i + 1}`, phase: 'Write', schema: CARD, effort: level() }).then(c => c && { card: START + directions.length + i + 1, writer: 'plain', area: '', direction: '', ...c })),
]
const cards = (await parallel(jobs)).filter(Boolean)
if (!cards.length) return ended('no writer answered')
if (cards.length < jobs.length) log(`${cards.length} of ${jobs.length} writers answered`)
const show = c => `IDEA ${c.card}: ${c.title}\nCentral idea: ${c.central_idea}\nWhy it matters: ${c.why_it_matters}\nWhy it is not obvious: ${c.why_not_obvious}\nPrediction: ${c.key_prediction}`

// 4. One quick check each. A checker that gives no answer is replaced once.
phase('Check')
const results = []
for (let go = 0; go < 2; go++) {
  const todo = cards.filter(c => !results.some(r => r.card === c.card))
  if (!todo.length) break
  if (go) log(`checking again, because no answer came back: ${todo.map(c => c.card).join(', ')}`)
  const n = Math.ceil(todo.length / 3)
  const groups = Array.from({ length: n }, (_, g) => todo.filter((_, i) => i % n === g))
  const answers = await parallel(groups.map(g => () => agent(`Try to REFUTE each of these short research ideas. You did not write them, and a well-written idea is not a good one.

Topic: ${A.topic}

${g.map(show).join('\n\n')}
${AVOID ? AVOID + 'An idea that asks the same question with the same mechanism as one in that file is REFUTED as a repeat: name it in "answered_by". Nothing from that file may appear in a search query.\n' : ''}
For each idea, in about ten minutes:
(1) Prior work. Four to six searches in different words, one of them in the older field the idea borrows from and one limited to the last three months. Open the closest hits. "Answered" needs a named paper and the passage that answers it.
(2) Is the answer forced by the setup, or already known under another name? What would a specialist try first, and why does that not already settle it?
(3) Would the prediction tell this idea from its nearest alternative? If a toy simulation of a minute or two settles that, run it with python3 on the CPU, never on a GPU, with scratch files only in ${RUN}/scratch/quick-${g[0].card}/. numpy may be missing: then use Python's own library and install nothing.
Then write the idea down in "final" as it should now stand, repaired and as simple as possible, in plain language.
${have}Verdict: SURVIVES if it stands as written. NARROWED if part of it is answered or wrong but a smaller question is still open: then that smaller question is the idea. REFUTED only if nothing worth asking is left. Quick checks tend to refute too much, so look for the open part before you give an idea up.

${SEARCH}
${RULES_NOTE}`, { label: `check ${g.map(c => c.card).join('+')}`, phase: 'Check', schema: CHECKED, effort: level() })))
  answers.forEach((a, i) => { for (const r of a ? a.results : []) if (groups[i].some(c => c.card === r.card) && !results.some(x => x.card === r.card)) results.push(r) })
}
if (!results.length) return ended('no checker answered')
const unchecked = cards.filter(c => !results.some(r => r.card === c.card)).map(c => c.card)
if (unchecked.length) log(`NOT CHECKED: ${unchecked.join(', ')}`)
results.sort((a, b) => a.card - b.card)
log(results.map(r => `${r.card} ${r.verdict}`).join(' | '))
const left = results.filter(r => r.verdict !== 'REFUTED')

// 5. Who goes on first
phase('Choose')
const ranking = left.length > 1 ? await light(`Put these research ideas on one topic in order, best first: ${A.topic}

The best of them get a second check and a short test; the rest stop here. They have had one quick check each. Judge the question, not the writing: is it sharp, would the answer tell causes apart, does it carry beyond one case, is it unanswered, does it matter, and does either outcome teach something? How easy the project is does not count.
If two ask the same question with the same mechanism, name the weaker one under "repeats".

${left.map(r => `IDEA ${r.card}: ${r.final.title}\nQuestion: ${r.final.question}\nWhy open: ${r.final.why_unknown}\nWe expect: ${r.final.hypothesis}\nInstead: ${r.final.rivals}\nEach predicts: ${r.final.predictions}\nDesign: ${r.final.design}\nIf the idea wins, or its rival: ${r.final.outcomes}\nFirst test: ${r.final.pilot}\nClosest work: ${r.closest.map(c => c.work + ': ' + c.what_it_does).join(' | ')}\nWeakest point: ${r.weakest_point}`).join('\n\n')}

Open no file and search nothing.`, { label: 'choose', phase: 'Choose', schema: RANKED, effort: level() }) : { order: left.map(r => ({ card: r.card, why: 'the only one left', holds_it_back: r.weakest_point })), repeats: [] }
if (!ranking) log('NO ORDER: the reader did not answer; ideas that stand as written go first, then the narrowed ones')
const known = n => left.some(r => r.card === n)
const repeats = []
for (const r of ranking ? ranking.repeats : []) if (r.card !== r.same_as && known(r.card) && known(r.same_as) && !repeats.some(x => x.card === r.same_as || x.card === r.card)) repeats.push(r)
const inTurn = [...left].sort((a, b) => (a.verdict === 'NARROWED') - (b.verdict === 'NARROWED')).map(r => r.card)
const order = [...new Set([...(ranking ? ranking.order.map(o => o.card) : []), ...inTurn])].filter(n => known(n) && !repeats.some(r => r.card === n))
log(`${cards.length} drafts, ${order.length} left${repeats.length ? `, ${repeats.length} repeated a better one` : ''}`)
return { start: START, topic: A.topic, papers, settled, disputed, areas, uncovered, directions, cards, results, unchecked, order, reasons: ranking ? ranking.order : [], repeats }
