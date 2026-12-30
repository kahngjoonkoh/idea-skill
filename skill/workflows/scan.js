export const meta = {
  name: 'idea-scan',
  description: 'Find the published work an idea run should start from: one search agent per corner of the topic',
  phases: [{ title: 'Scan', detail: 'one agent per facet; paper IDs come from tool results only' }],
}
// args: { ...common, topic: "one or two sentences", facets: [{ key, ask }], perFacet?: 10, rules?: "..." }
// The topic and the asks may end up in search queries: keep them free of private detail.
const A = typeof args === 'string' ? JSON.parse(args) : args
const PER = A.perFacet || 10
const RULES_NOTE = `Skip the project's shared notes: the session that started you has read them, and the rules that bind every agent are these: ${A.rules || 'no commits, no pushes, no GPU work, leave running services alone, change and download nothing outside the run folder'}. Start every script of your own with "bash '${A.run}/kit/limited.sh'" in front of its command: it stops the script at 4 GB of memory or 10 minutes. If a test does not fit into that, make it smaller or say that it could not be done.`
// Effort: A.effort is this run's level. "most" is a step's ceiling, because simple steps gain nothing from more.
const LADDER = ['low', 'medium', 'high', 'xhigh', 'max']
const level = (most = 'max') => LADDER[Math.min(LADDER.indexOf(A.effort || 'high'), LADDER.indexOf(most))]
// A.bulk: a cheaper model for searching and simple judging, when the session itself runs on a dearer one.
const BULK = A.bulk ? { model: A.bulk } : {}
const OUT = {
  type: 'object',
  required: ['papers', 'known', 'disputed', 'searches'],
  properties: {
    papers: { type: 'array', items: { type: 'object', required: ['id', 'title', 'year', 'found', 'leaves_open'], properties: {
      id: { type: 'string', description: 'arXiv ID such as 2401.01234, or doi:10.xxxx/yyyy when the paper is not on arXiv; copied from a tool result' },
      title: { type: 'string', description: 'exact title from the same tool result' },
      year: { type: 'integer' },
      found: { type: 'string', description: 'what it showed, in one plain sentence' },
      leaves_open: { type: 'string', description: 'a specific thing it does not settle, in one sentence' },
    } } },
    known: { type: 'array', description: 'established results in this corner that a new idea must not simply rediscover', items: { type: 'object', required: ['result', 'source'], properties: { result: { type: 'string' }, source: { type: 'string', description: 'paper ID' } } } },
    disputed: { type: 'array', description: 'open disagreements, or findings that seem to contradict each other', items: { type: 'object', required: ['disagreement', 'sources'], properties: { disagreement: { type: 'string' }, sources: { type: 'string', description: 'paper IDs on each side' } } } },
    searches: { type: 'string', description: 'the queries you ran, and anything you looked for and did not find' },
  },
}
const prompt = (f) => `Survey one corner of a research topic, so that new research ideas can start from what is already known.

Topic: ${A.topic}
Your corner: ${f.ask}

${A.search || 'Load the paper tools with ToolSearch: select:mcp__claude_ai_alphaXiv__discover_papers,mcp__claude_ai_alphaXiv__answer_pdf_queries,mcp__claude_ai_alphaXiv__get_paper_content,WebSearch. If the three alphaXiv tools are not there, try the same names beginning with mcp__alphaxiv__ instead. If those are missing too, or ask for a sign-in, search arxiv.org with WebSearch and open the papers there.'}

Return up to ${PER} papers that matter most in your corner: about two thirds from the last two years, the rest the older results everyone builds on. Prefer papers that found something surprising, failed in an instructive way, or disagree with another paper, over papers that announce a tool. Open the abstract of every paper you list, and more than the abstract for the three most important.
Then list the established results a new idea must not simply rediscover, and the open disagreements.

Rules: every paper ID and title comes from a tool result in this run, never from memory. Queries describe the subject only: no person's name (authors included; a theory or paper title that contains a name is fine), no project or company name of ours. Write no files. If a site refuses automated access, use another source.
${RULES_NOTE}`

log(`run folder: ${A.run}`)  // status.py looks for this line when a result was never saved
phase('Scan')
const res = await parallel(A.facets.map(f => () =>
  agent(prompt(f), { label: `scan:${f.key}`, phase: 'Scan', schema: OUT, effort: level('medium'), ...BULK }).then(r => r && { key: f.key, ...r })))
const ok = res.filter(Boolean)
const missing = A.facets.map(f => f.key).filter(k => !ok.some(r => r.key === k))
if (missing.length) log(`no result from: ${missing.join(', ')}`)
log(ok.map(r => `${r.key} ${r.papers.length}`).join(' | '))
return {
  candidates: ok.flatMap(r => r.papers.map(p => ({ ...p, facet: r.key }))),
  known: ok.flatMap(r => r.known.map(k => ({ ...k, facet: r.key }))),
  disputed: ok.flatMap(r => r.disputed.map(k => ({ ...k, facet: r.key }))),
  searches: ok.map(r => ({ facet: r.key, searches: r.searches })), missing,
}
