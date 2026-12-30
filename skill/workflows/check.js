export const meta = {
  name: 'idea-check',
  description: 'Try to refute each draft: prior work, topic, hypothesis, design and feasibility; repair what survives',
  phases: [{ title: 'Check', detail: 'one checker per group of two or three drafts that share literature' }],
}
// args: { ...common, groups: [{ key, ids: ["D01", ...], hint?: "where to look" }], own?: true for an idea the user brought, rules?: "..." }
const A = typeof args === 'string' ? JSON.parse(args) : args
const RUN = A.run
const RULES_NOTE = `Skip the project's shared notes: the session that started you has read them, and the rules that bind every agent are these: ${A.rules || 'no commits, no pushes, no GPU work, leave running services alone, change and download nothing outside the run folder'}. Start every script of your own with "bash '${A.run}/kit/limited.sh'" in front of its command: it stops the script at 4 GB of memory or 10 minutes. If a test does not fit into that, make it smaller or say that it could not be done.`
// Effort: A.effort is this run's level. "most" is a step's ceiling, because simple steps gain nothing from more.
const LADDER = ['low', 'medium', 'high', 'xhigh', 'max']
const level = (most = 'max') => LADDER[Math.min(LADDER.indexOf(A.effort || 'high'), LADDER.indexOf(most))]
// A.bulk: a cheaper model for searching and simple judging, when the session itself runs on a dearer one.
const BULK = A.bulk ? { model: A.bulk } : {}
const S = (description) => ({ type: 'string', description })
const FINAL = { type: 'object', description: 'the idea as it should stand after your attack, in plain language for a reader who does not know the field, complete without the original. Do not mention where it came from, any draft id, or other drafts.',
  required: ['title', 'example', 'question', 'why_unknown', 'hypothesis', 'rivals', 'predictions', 'design', 'analysis_plan', 'outcomes', 'smallest_version', 'pilot', 'cost', 'others_can_reuse'],
  properties: {
    title: S('a question a newcomer understands'),
    example: S('two or three sentences that make the question concrete'),
    question: S('one sentence'),
    why_unknown: S('the closest published results and exactly what they leave open'),
    hypothesis: S('what we expect and the reason'),
    rivals: S('the explanation a sensible reader would expect instead'),
    predictions: S('what each would predict on a stated measure, with thresholds'),
    design: S('what is changed, what is held fixed, what is measured, the controls'),
    analysis_plan: S('the deciding comparison, number of runs, run-to-run spread'),
    outcomes: S('what it means if the hypothesis wins, if the rival wins, if neither does'),
    smallest_version: S('the smallest version worth publishing'),
    pilot: S('at most two weeks, with stopping rules written down; the cheapest check that could kill the idea comes first'),
    cost: S('hardware, compute time with its basis, data, access'),
    others_can_reuse: S('what others can use afterwards besides the numbers'),
  } }
const VERDICTS = { type: 'object', required: ['verdicts'], properties: { verdicts: { type: 'array', items: { type: 'object',
  required: ['id', 'verdict', 'merged_into', 'in_one_sentence', 'repeat_of', 'closest', 'searches', 'simulations', 'novelty_attack', 'answered_by', 'topic_attack', 'obvious_version', 'hypothesis_attack', 'could_fail', 'design_attack', 'can_it_be_done', 'numbers_checked', 'final', 'what_changed', 'weakest_point', 'scoop', 'unverified'],
  properties: {
    id: S('the draft id'),
    verdict: { type: 'string', enum: ['SURVIVES', 'NARROWED', 'MERGED', 'REFUTED'] },
    merged_into: S('the id whose final now carries this idea, or empty'),
    in_one_sentence: S('the idea in one plain sentence, under 30 words'),
    repeat_of: S('items in on-the-table.md that ask the same question with the same mechanism, and what differs; or none'),
    closest: { type: 'array', items: { type: 'object', required: ['work', 'read', 'passage', 'what_it_does', 'leaves_open'], properties: {
      work: S('title and ID or link'), read: S('full text | some pages | abstract | title only'), passage: S('25 words at most from the paper that back what you say it does'), what_it_does: S('one or two sentences; do not mention the draft'), leaves_open: S('one sentence') } } },
    searches: S('the searches you ran and what you did not find, as plain facts without your opinion of the idea; independent scorers will read this'),
    simulations: S('for each number from a small simulation that "final" quotes: the path of its script, its settings, and whether it ran the test "final" describes or a variant; or none. Plain facts without your opinion; independent readers will see this'),
    novelty_attack: S('is the question already answered, here or in the field it borrows from'),
    answered_by: S('only if the question is already answered: the paper (title and ID) and the passage that answers it; else empty'),
    topic_attack: S('does it pass each line of the topic gate, and why'),
    obvious_version: S('the most obvious version of this idea, and why it does not already settle the matter: false premise | works and is known | works but the field does not believe it or has not noticed; with the evidence'),
    hypothesis_attack: S('is the answer already known or forced by the setup; is the rival a straw man; does published evidence contradict it'),
    could_fail: S('what the main prediction tests beyond what was changed, and the negative control that could show it wrong; or that it only restates the change'),
    design_attack: S('can the design tell hypothesis from rival; formulas and counts recomputed; what a simple rule or artefact could fake'),
    can_it_be_done: S('time and hardware worked out from numbers, not guessed; what would make it impossible'),
    numbers_checked: { type: 'array', items: { type: 'object', required: ['claim', 'source', 'result'], properties: { claim: S('the claim'), source: S('where you checked it'), result: S('confirmed | wrong (with the right value) | not found') } } },
    final: FINAL,
    what_changed: S('what you changed from the original idea, and why, in one or two sentences; or nothing'),
    weakest_point: S('the one thing most likely to sink it, in one or two sentences'),
    scoop: S('who could do this first, and any sign that they are'),
    unverified: S('what you relied on without checking'),
  } } } } }

const prompt = (g) => `Try to REFUTE each of these research ideas: ${g.ids.join(', ')}. The full text of each is in ${RUN}/drafts/<ID>.md.

Read first, in full: ${RUN}/judge-brief.md (the job, the topic gate, what is already known, resources, evidence rules), ${RUN}/kit/rubric.md, and ${RUN}/on-the-table.md if it exists (internal: nothing from it may appear in a query). Then read each idea in full. Open nothing else in this run folder, above all not key/, gen/, fresh/ or fresh.json: they say who wrote which idea, and knowing it would spoil a blind comparison. You did not write the ideas and nobody is attached to them. A well-written idea is not a good one, so judge the question and not the prose. Follow the evidence rules in the brief exactly.

${A.search || 'Load the paper tools with ToolSearch: select:mcp__claude_ai_alphaXiv__discover_papers,mcp__claude_ai_alphaXiv__answer_pdf_queries,mcp__claude_ai_alphaXiv__get_paper_content,WebSearch. If the three alphaXiv tools are not there, try the same names beginning with mcp__alphaxiv__ instead. If those are missing too, or ask for a sign-in, search arxiv.org with WebSearch and open the papers there.'} Include searches limited to the last three months. Ideas like these often borrow from another field, so search that field too, in its own words.

Six attacks per idea:
(A) Prior work. Find a published paper that already answers the question. Open the closest ones and read the relevant pages, not only abstracts. Say how close the closest one is.
${A.own ? '(B) Topic. This idea belongs to the person asking, so there is no topic gate. Does it ask what they think it asks?' : '(B) Topic. Take the topic gate line by line. Is it a repeat of something in on-the-table.md?'}
(C) Hypothesis. Is the answer already known, forced by the setup, or contradicted by published numbers? Is the rival a straw man? Does the main prediction test a consequence, or does it only restate what was changed? Name the negative control that could show it wrong.
(D) The obvious version. What would a specialist try first here, and why does that not already settle the matter? There are three honest answers: it rests on a false premise; it works and is known, so this is a small step; it works but the field does not believe it or has not noticed. Say which, with evidence.
(E) Design. Would it tell the hypothesis from the rival? Recompute every formula, ceiling and counting claim yourself. Where a toy version can be simulated in a few minutes, do it: many ideas fail because their main measure is flat, circular or noisy in the simplest case. Look for a simple rule or artefact that would give the expected result without the thing being tested, and ask whether what is measured is observed completely and without selection. When you simulate a control from the design, run the control the text describes. If you ran a variant instead, say so, and do not quote its numbers in "final" as if they came from the described one.
(F) Can it be done with the stated resources? Work out the time from numbers.

Simulations: CPU only, never a GPU, at most 2 at a time and a few minutes each. numpy may be missing: then use Python's own library and install nothing. Keep scratch files in ${RUN}/scratch/${g.key}/. Write nothing else in the project.
${RULES_NOTE}

Verdict: SURVIVES if it stands as written. NARROWED if part of it is answered, wrong or forced, but a smaller or repaired version still asks something open: then that version is the idea. REFUTED only if nothing worth asking is left, because the question is answered, is a repeat, or was never a real open question; look for the open part before you decide this. "Answered" needs a named paper and the passage that answers it; without both, the most you can say is NARROWED. MERGED if another idea in your set should carry it.
For SURVIVES and NARROWED write "final": the full idea as it should now stand, with your fixes built in, as simple as the science allows: one clean question, one deciding comparison, few conditions. Someone who does not know the field should follow it in one reading. For REFUTED or MERGED, give the reason briefly in the fields of "final".
${g.hint ? '\nWhere to look: ' + g.hint : ''}`

log(`run folder: ${A.run}`)  // status.py looks for this line when a result was never saved
phase('Check')
const out = await parallel(A.groups.map(g => () =>
  agent(prompt(g), { label: `check:${g.key}`, phase: 'Check', effort: level(), schema: VERDICTS })
    .then(v => ({ key: g.key, ids: g.ids, verdicts: v ? v.verdicts : null }))))
const done = out.filter(Boolean)
for (const g of done) log(`${g.key}: ${g.verdicts ? g.verdicts.map(v => v.id + ' ' + v.verdict).join(', ') : 'no result'}`)
const judged = new Set(done.flatMap(g => (g.verdicts || []).map(v => v.id)))
const missed = A.groups.flatMap(g => g.ids).filter(id => !judged.has(id))
if (missed.length) log(`NOT CHECKED: ${missed.join(', ')}`)
return done
