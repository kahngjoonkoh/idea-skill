export const meta = {
  name: 'idea-fresh',
  description: 'The second writer: one helper hands out directions, fresh writers each write one short idea, the best that differ are written out; plus a plain prompt for comparison',
  phases: [
    { title: 'Directions', detail: 'one helper covers every area the brief names' },
    { title: 'Write', detail: 'one fresh writer per direction, none sees another idea' },
    { title: 'Pick and write out', detail: 'the best that differ, each written out in full' },
  ],
}
// args: { ...common, keep: 5, plain: 2, rules?: "..." }   build.py has written RUN/fresh/packet-NN.md: 2 x keep, then the plain ones
// The writer's request is adapted from Table 18 of "El Agente Creativo" (Zhang et al., 2026, arXiv 2612.21016, CC BY 4.0). What was changed: https://github.com/kahngjoonkoh/idea-skill/blob/main/NOTICE
// The paper describes its controller and selector but does not print their prompts; the ones here are our own.
const A = typeof args === 'string' ? JSON.parse(args) : args
const RUN = A.run, KEEP = A.keep, PLAIN = A.plain || 0, CARDS = 2 * KEEP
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
const two = n => String(n).padStart(2, '0')
const packet = n => `${RUN}/fresh/packet-${two(n)}.md`
const CLOSED = `This is a closed call: open no other file, search nothing, write no file. ${RULES_NOTE}`
const GOOD = `What counts as good here: a question with at least two explanations that predict different results; a cause rather than two things that go together; a reason that follows from known findings; a condition where it should hold and one where it should not; not answered in print; it would change what people in the field do or believe; and either outcome teaches something.`

const DIRECTIONS = { type: 'object', required: ['areas', 'directions'], properties: {
  areas: { type: 'array', items: { type: 'string' }, description: 'every area, field or interest the brief names, one entry each' },
  directions: { type: 'array', items: { type: 'object', required: ['area', 'direction', 'papers'], properties: {
    area: S('one entry of areas, word for word'),
    direction: S('one to three sentences: the tension, surprise or gap to start from'),
    papers: { type: 'array', items: { type: 'string' }, description: 'four to eight paper IDs from the first file that bear on it, at least one of them from another corner' } } } } } }
const CARD = { type: 'object', required: ['title', 'central_idea', 'why_it_matters', 'why_not_obvious', 'key_prediction', 'inspired_by'], properties: {
  title: S('short and informative'),
  central_idea: S('the new question and the main claim; at most 90 words'),
  why_it_matters: S('what follows if it is true; at most 70 words'),
  why_not_obvious: S('the nearest intuition or earlier result, and how this differs; at most 100 words'),
  key_prediction: S('one observable prediction that tells this idea from the nearest alternative; at most 70 words'),
  inspired_by: { type: 'array', items: { type: 'string' }, description: 'IDs from the packet that were really used' } } }
const PICK = { type: 'object', required: ['picked', 'repeats', 'empty_areas'], properties: {
  picked: { type: 'array', items: { type: 'object', required: ['card', 'why'], properties: { card: { type: 'integer' }, why: S('one sentence') } } },
  repeats: S('cards that ask the same question with the same mechanism; or none'),
  empty_areas: S('areas that got no pick, and why; or none') } }
const FULL = { type: 'object', required: ['title', 'text'], properties: { title: S('short and informative'), text: S('the idea in full: 1,150 to 1,500 words of plain prose') } }
const SHAPE = `1,150 to 1,500 words of plain prose, without headings or lists, starting with the question. Mention only papers from the packet, by title, and invent no numbers or results.`

log(`run folder: ${A.run}`)  // status.py looks for this line when a result was never saved
phase('Directions')
const plan = await light(`You hand out starting points to people who will each write one research idea. You write no ideas yourself.

Read these files in full with the Read tool: ${packet(1)} (the goal, then abstracts of papers) and ${RUN}/scan.md (what a search of the field found; the disputed points come first). ${CLOSED}

First list every area, field or interest that the goal names. Then give exactly ${CARDS} directions. Every area gets at least one; the areas the goal puts at the centre get more. A direction is one to three sentences that name a tension between results, a surprise, or something everyone assumes and nobody has tested, and why a question may hide there. The writers can read only the papers in the first file, so take the paper IDs from there; the second file lists many more. Do not state a hypothesis, a design or an answer: that is the writer's work.

Make the directions differ in the kind of question too: where a known result should break down, which of two causes is at work, what stays constant while everything else changes, what a common measure misses, what an older field already knows under another name.`,
  { label: 'directions', phase: 'Directions', schema: DIRECTIONS, effort: level('high') })
if (!plan || !plan.directions.length) return { ended: 'FAILED', note: 'no directions' }
const directions = plan.directions.slice(0, CARDS)
log(`areas: ${plan.areas.join(' | ')}`)
const uncovered = plan.areas.filter(a => !directions.some(d => d.area === a))
if (uncovered.length) log(`NO DIRECTION for: ${uncovered.join(', ')}`)

phase('Write')
const plainJobs = Array.from({ length: PLAIN }, (_, i) => () => light(`Read this file in full with the Read tool: ${packet(CARDS + i + 1)}. It states a goal and gives abstracts of papers. ${CLOSED}

Propose the best original research idea you can think of for this goal, written out in ${SHAPE}`,
  { label: `plain prompt ${i + 1}`, phase: 'Write', schema: FULL, effort: level() }))
const cardJobs = directions.map((d, i) => () => light(`You are an independent proposer of scientific ideas. Return only the intellectual core of ONE research idea.

Read this file in full with the Read tool: ${packet(i + 1)}. It states the goal and gives abstracts of papers in no particular order. ${CLOSED}

This is not a grant proposal. Leave out workflow, lists of controls, settings, literature surveys and risk plans; technical detail is not evidence that an idea is good. Prefer a claim that is not obvious and has consequences, one that could open a line of research, and commit to one central claim. Give only one distinguishing prediction. It must be able to fail: if the result already follows from how the study is set up, or from the definition of what is changed, find another.

Where to start: ${d.direction}
Papers that bear on it: ${d.papers.join(', ')} (skip any that is not in your file).
Explore from there and do not just answer that wording. You may turn the direction around if a better question lies next to it, as long as the idea still belongs to: ${d.area}.

${GOOD} Improve the idea itself, not the wording.

The idea must stand alone, in plain language. The number of papers cited earns nothing.`,
  { label: `writer ${i + 1}`, phase: 'Write', schema: CARD, effort: level() }).then(c => c && { card: i + 1, area: d.area, direction: d.direction, ...c }))
const written = await parallel([...cardJobs, ...plainJobs])
const cards = written.slice(0, directions.length).filter(Boolean), plain = written.slice(directions.length).filter(Boolean)
if (!cards.length) return { ended: 'FAILED', note: 'no writer answered' }
if (cards.length < directions.length || plain.length < PLAIN) log(`${cards.length} of ${directions.length} cards and ${plain.length} of ${PLAIN} plain ideas came back`)

phase('Pick and write out')
const show = c => `CARD ${c.card} [${c.area}] ${c.title}\nCentral idea: ${c.central_idea}\nWhy it matters: ${c.why_it_matters}\nWhy it is not obvious: ${c.why_not_obvious}\nPrediction: ${c.key_prediction}`
const choice = await light(`Choose ${Math.min(KEEP, cards.length)} of these ${cards.length} short research ideas. The chosen ones will be written out and then attacked by people who try to refute them.

${GOOD}

Take the strongest that differ from each other: two cards that ask the same question with the same mechanism count as one. Each of these areas gets at least one pick if any of its cards asks a real question: ${plan.areas.join('; ')}. If there are more areas than picks, leave out the areas whose cards are weakest and say so. Judge the idea and not the writing. ${CLOSED}

${cards.map(show).join('\n\n')}`, { label: 'pick', phase: 'Pick and write out', schema: PICK, effort: level('high') })
const chosen = [...new Set(choice ? choice.picked.map(p => p.card) : [])].map(n => cards.find(c => c.card === n)).filter(Boolean)
if (chosen.length < Math.min(KEEP, cards.length)) log(`the picker chose ${chosen.length} of ${KEEP}; the rest are filled up in order`)
const queue = [...chosen, ...cards.filter(c => !chosen.includes(c))]  // the picks first, then the others as a reserve
if (choice && choice.empty_areas && choice.empty_areas !== 'none') log(`areas without a pick: ${choice.empty_areas}`)
const writeOut = c => light(`Write this research idea out in full, as its author would. Keep its central claim and its prediction; do not swap them for something safer.

${show(c)}

For the goal and for facts about earlier work, read this file in full with the Read tool: ${packet(c.card)}. ${CLOSED}

Say what the question is and why nobody knows the answer; the reasoning, from known findings, that leads to the claim; what a sensible reader would expect instead; what is changed, what is held fixed and what is measured; the comparison that decides, and what each explanation predicts for it; the most likely way to be fooled, and the control for it; the smallest first test, and the result that would end the project; and what either outcome would mean. Write ${SHAPE}`,
  { label: `write out: ${c.title.slice(0, 40)}`, phase: 'Pick and write out', schema: FULL, effort: level('high') }).then(f => f && { card: c.card, area: c.area, ...f })
const full = []
for (let round = 0; round < 2 && full.length < KEEP && queue.length; round++) {
  const batch = queue.splice(0, KEEP - full.length)
  log(`writing out: ${batch.map(c => c.title).join(' | ')}`)
  full.push(...(await parallel(batch.map(c => () => writeOut(c)))).filter(Boolean))
}
if (!full.length) return { ended: 'FAILED', note: 'no idea could be written out' }
if (full.length < KEEP) log(`only ${full.length} of ${KEEP} ideas were written out`)
return { areas: plan.areas, uncovered, directions, cards, choice, full, plain }
