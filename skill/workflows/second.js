export const meta = {
  name: 'idea-second-check',
  description: 'Every idea that survived the first check gets a second checker who has not seen it, and one short test of the same size, before anyone scores it',
  phases: [{ title: 'Second check', detail: 'facts, prior work, loopholes, one short CPU test, repairs; two ideas per checker' }],
}
// args: { ...common, ids: ["P01", ...], own?: true for an idea the user brought, short?: true when the texts come from a quick check, rules?: "..." }
const A = typeof args === 'string' ? JSON.parse(args) : args
const RUN = A.run
const RULES_NOTE = `Skip the project's shared notes: the session that started you has read them, and the rules that bind every agent are these: ${A.rules || 'no commits, no pushes, no GPU work, leave running services alone, change and download nothing outside the run folder'}. Start every script of your own with "bash '${A.run}/kit/limited.sh'" in front of its command: it stops the script at 4 GB of memory or 10 minutes. If a test does not fit into that, make it smaller or say that it could not be done.`
// Effort: A.effort is this run's level. "most" is a step's ceiling, because simple steps gain nothing from more.
const LADDER = ['low', 'medium', 'high', 'xhigh', 'max']
const level = (most = 'max') => LADDER[Math.min(LADDER.indexOf(A.effort || 'high'), LADDER.indexOf(most))]
// A.bulk: a cheaper model for searching and simple judging, when the session itself runs on a dearer one.
const BULK = A.bulk ? { model: A.bulk } : {}
const S = (description) => ({ type: 'string', description })
const PARTS = ['title', 'example', 'question', 'why_unknown', 'hypothesis', 'rivals', 'predictions', 'design', 'analysis_plan', 'outcomes', 'smallest_version', 'pilot', 'cost', 'others_can_reuse']
const CHECK = { type: 'object', required: ['results'], properties: { results: { type: 'array', items: { type: 'object',
  required: ['id', 'claims', 'new_neighbours', 'searches', 'novelty_verdict', 'novelty_reason', 'loophole', 'test', 'amended', 'changes', 'stands', 'falls_because', 'bottom_line'],
  properties: {
    id: S('P01, P02, ...'),
    claims: { type: 'array', items: { type: 'object', required: ['claim', 'paper', 'result', 'what_the_paper_says', 'matters'], properties: { claim: S('the claim'), paper: S('title and ID'), result: { type: 'string', enum: ['confirmed', 'wrong', 'overstated', 'not found', 'could not open'] }, what_the_paper_says: S('with page, section or table'), matters: S('does the idea depend on it') } } },
    new_neighbours: { type: 'array', items: { type: 'object', required: ['work', 'read', 'passage', 'what_it_does', 'how_close'], properties: { work: S('title and ID or link'), read: S('full text | some pages | abstract | title only'), passage: S('25 words at most'), what_it_does: S('one or two plain sentences about the paper; do not mention the idea'), how_close: S('answers the question, part of it, or none') } } },
    searches: S('the searches you ran and what you did not find, as plain facts without your opinion; the scorers will read this'),
    novelty_verdict: { type: 'string', enum: ['still open', 'partly answered', 'answered'] },
    novelty_reason: S('why, in one or two sentences'),
    loophole: S('a simple rule, setting or artefact that would give the expected result without the thing being tested; or none found, with what you tried'),
    test: { type: 'object', required: ['what', 'against_if', 'settings', 'result', 'script', 'reading'], properties: {
      what: S('what you ran, in one or two sentences; or why nothing about this idea can be tried in ten minutes'),
      against_if: S('written down before running: the result that would count against the idea'),
      settings: S('sizes, runs, minutes'), result: S('the numbers, as plain facts without your opinion; the scorers will read this'), script: S('path of the script'),
      reading: { type: 'string', enum: ['for the idea', 'against the idea', 'unclear', 'not possible'] } } },
    amended: { type: 'array', description: 'only the parts that have to change', items: { type: 'object', required: ['part', 'text'], properties: { part: { type: 'string', enum: PARTS, description: 'by the heading in the text: title = the first line, why_unknown = Why the answer is not known, hypothesis = What we expect, rivals = Rival explanation, predictions = What each would predict, analysis_plan = Deciding comparison, outcomes = What each outcome would mean, pilot = First cheap test, others_can_reuse = What others can use afterwards; the rest have the same name' }, text: S('the whole part as it should now read, in plain language, with no mention of a check or an earlier version') } } },
    changes: S('what you changed and why, in one or two sentences; or nothing'),
    stands: { type: 'string', enum: ['stands', 'stands after changes', 'falls'] },
    falls_because: S('only if it falls: the paper and passage that answer it, or the script that shows it cannot work; else empty'),
    bottom_line: S('two sentences: does this idea stand, and what must be settled first'),
  } } } } }

const prompt = (p) => `You are a second, independent checker of research ideas. Someone else already searched for prior work and attacked these ideas; assume they missed something.
Read these files first, in full: ${RUN}/judge-brief.md, then ${p.map(x => `${RUN}/blind/${x}.md`).join(' and ')}. Open nothing else in this folder apart from the simulation scripts these texts name: other files say who wrote which idea and what the first checker thought, and knowing either would spoil your independence. Follow the evidence rules in the brief exactly: paper IDs only from tool results or the texts you are given, no person's name in any query (paper authors included; a theory or paper title that contains a name is fine), nothing internal in any query, no paid API. ${RULES_NOTE}
${A.search || 'Load the paper tools with ToolSearch: select:mcp__claude_ai_alphaXiv__discover_papers,mcp__claude_ai_alphaXiv__answer_pdf_queries,mcp__claude_ai_alphaXiv__get_paper_content,WebSearch. If the three alphaXiv tools are not there, try the same names beginning with mcp__alphaxiv__ instead. If those are missing too, or ask for a sign-in, search arxiv.org with WebSearch and open the papers there.'}

For each idea:
(1) Facts. List every number, quotation or finding the text credits to a paper, the ones the idea leans on most first, and check each against the paper itself. Check that each ID matches its title.
(2) Prior work. Run at least eight searches that use other words, other fields and other years than those listed in the text, and include the last two months. Open the closest hits. Decide whether the exact question is still open. "Answered" needs a named paper and the passage that answers it.
(3) Loophole. If the text names the script of a small simulation, open it and see whether it ran the test the text describes. Then look for a simple rule, a parameter setting or a measurement artefact that would produce the expected result without the thing being tested.
(4) Short test. Take the text's own first cheap test, or the smallest toy version of its deciding comparison, and run it for five to ten minutes at most. Write down before running which result would count against the idea. Every idea gets one test of about this size, so that none looks better only because it was the one that got tested; do not skip it for an idea you already believe or doubt. Report what happened, also when it showed nothing. If nothing about the idea can be tried this way, say why.
(5) Repair. Give the parts of the text that have to change, each written out whole as it should now read: a wrong fact, a loophole that can be closed, a threshold the short test showed to be wrong. Do not make a claim stronger, do not add conditions the question does not need, and leave the short test's result out of these parts, because it is reported on its own. Parts you do not list stay as they are.${A.short ? ' These texts are short on purpose. Where a part is missing or too thin to judge the design by (the deciding comparison, the control, what each outcome would mean), write that part, still in a few sentences.' : ''}
(6) Verdict. FALLS only when a paper answers the question, or when a calculation or the short test shows that the expected result cannot happen or cannot fail to happen. If a smaller question is still open after that, write it into the parts you change and let the idea stand after changes. Otherwise it stands, with or without your changes.

Python on the CPU only, never a GPU, at most 2 scripts at a time; numpy may be missing: then use Python's own library and install nothing; scratch files only in ${RUN}/scratch/second-${p.join('-')}/. Write nothing else in the project.
Be concrete and brief.${A.own ? '\nThis idea belongs to the person asking. They want to know whether it holds, so be as strict as with any other, and say plainly what is good about it too.' : ''}`

log(`run folder: ${A.run}`)  // status.py looks for this line when a result was never saved
phase('Second check')
const ids = A.ids, results = []
const open = () => ids.filter(id => !results.some(c => c.id === id))
for (let go = 0; go < 2 && open().length; go++) {  // a checker that gives no answer is replaced once
  const todo = open()
  if (go) log(`checking again, because no answer came back: ${todo.join(', ')}`)
  const pairs = Array.from({ length: Math.ceil(todo.length / 2) }, (_, i) => [...new Set([todo[i], todo[todo.length - 1 - i]])])
  const checks = await parallel(pairs.map(p => () => agent(prompt(p), { label: `recheck:${p.join('+')}`, phase: 'Second check', effort: level(), schema: CHECK })))
  checks.forEach((c, i) => { for (const r of c ? c.results : []) if (pairs[i].includes(r.id) && open().includes(r.id)) results.push(r) })
}
if (!results.length) return { ended: 'FAILED', note: 'no second checker answered' }
log(results.map(c => `${c.id} ${c.stands}, test ${c.test.reading}`).join(' | '))
const lacking = open()
if (lacking.length) log(`NO SECOND CHECK: ${lacking.join(', ')}`)
return { checks: results }
