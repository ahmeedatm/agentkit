// Test harness for review.js: the script runs with fake agent()/pipeline(), no call to Claude.
// Usage: node test_review.mjs [path to review.js]
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import assert from 'node:assert/strict'

const path = process.argv[2] || new URL('../workflows/review.js', import.meta.url).pathname
const source = readFileSync(path, 'utf8').replace(/^export const meta/m, 'const meta')
const body = new Function('agent', 'workflow', 'phase', 'log', 'args', 'parallel', 'pipeline', `return (async () => {\n${source}\n})()`)

// Direct call of review({ target, contract, cwd }): the last line of the script (normal mode) is replaced by the wanted call.
const reviewBody = cwd => new Function('agent', 'workflow', 'phase', 'log', 'args', 'parallel', 'pipeline',
  `return (async () => {\n${source.replace(/^return await review\(.*$/m, `return await review({ target: 'diff', cwd: ${JSON.stringify(cwd)} })`)}\n})()`)

const pipeline = async (items, ...steps) => Promise.all(items.map(async (it, i) => {
  let r = it
  for (const [k, e] of steps.entries()) r = k === 0 ? await e(it, it, i) : await e(r, it, i)
  return r
}))
const parallel = thunks => Promise.all(thunks.map(t => t()))

const DELEGATE = { command: 'python3 /path/relay.py', agent: 'agentkit:relay' }

async function runWorkflow(args, { relay = { status: 'unavailable' } } = {}) {
  const calls = { agents: [], relays: [], everything: [], logs: [] }
  const agent = async (prompt, opts = {}) => {
    calls.everything.push({ label: opts.label, phase: opts.phase, agentType: opts.agentType, model: opts.model, effort: opts.effort, prompt })
    if (opts.label && opts.label.startsWith('delegate:')) {
      assert.ok(args && args.delegate, 'relay started without delegate')
      assert.equal(opts.agentType, args.delegate.agent)
      calls.relays.push({ prompt, opts })
      if (relay instanceof Error) throw relay
      return relay
    }
    calls.agents.push({ ...opts, prompt })
    if (opts.agentType) return { findings: [] }
    return { refuted: false, reason: '' }
  }
  const result = await body(agent, null, () => {}, m => calls.logs.push(m), args, parallel, pipeline)
  return { calls, result }
}

const SEVERE = { file: 'x.py', line: 3, severity: 'high', problem: 'p', scenario: 's' }

// Eval mode: a fake agent() answers like eval.py (one JSON line in { output }) and logs the order of the calls.
const BENCH = '/lab dir/review-eval'
const DATASET = '/lab dir/review-eval/bench/review/dataset.json'
async function runEval(args, { cases = [{ id: 'f1', type: 'faulty' }, { id: 'f2', type: 'faulty' }, { id: 's1', type: 'clean' }], reviewFile = 'x.py', throws = [], waiting = 0, broken = {}, cleanDiff = { ok: true }, close = { ok: true, chat: 'Recall 1/1', line: { arms: 'review-eval', partial: false } } } = {}) {
  const j = { event_log: [], prompts: [], close: null, judges: [], patches: [], inProgress: 0, max: 0 }
  const id = prompt => /--case '(\w+)'/.exec(prompt)?.[1] || /--copy '\/tmp\/review-eval-(\w+)'/.exec(prompt)?.[1]
  const rep = o => ({ output: JSON.stringify(o) })
  const agent = async (prompt, opts = {}) => {
    j.prompts.push({ prompt, opts })
    const l = opts.label || ''
    if (broken[l] > 0) { broken[l]--; return { output: '{"ok": true, "copy": "/tmp/rev' } }
    if (l === 'eval:list') { j.event_log.push('list'); return rep({ ok: true, repo: 'd', dataset: 'dataset.json', dataset_sha256: 'h', cases, n_faulty: 2, n_clean: 1 }) }
    if (l.startsWith('eval:prepare:')) {
      const c = id(prompt); j.event_log.push('prepare:' + c); j.max = Math.max(j.max, ++j.inProgress)
      await new Promise(r => setTimeout(r, waiting))
      return rep({ ok: true, copy: `/tmp/review-eval-${c}`, contract: `contract ${c}`, type: 'faulty' })
    }
    if (l.startsWith('eval:case:')) return rep({ ok: true, id: id(prompt), type: 'faulty', files: ['x.py'], diff_file: `/tmp/review-eval-DIFFCORR${id(prompt)}.patch` })
    if (l.startsWith('eval:clean:') && l.endsWith(':diff')) { j.patches.push(l); return rep(cleanDiff) }
    if (l.startsWith('eval:clean:')) { j.event_log.push('clean:' + id(prompt)); j.inProgress--; return rep({ ok: true }) }
    if (l === 'eval:close') { j.close = prompt; return rep(close) }
    if (l.startsWith('delegate:')) return { status: 'unavailable' }
    if (l.startsWith('judge:')) { j.judges.push({ prompt, opts }); return { matched: [0], maybe: [], reason: 'same cause' } }
    if (opts.agentType) {
      const c = /review-eval-(\w+)/.exec(prompt)?.[1]
      j.event_log.push('review:' + c)
      if (throws.includes(c)) throw new Error('broken review')
      await new Promise(r => setTimeout(r, waiting))
      return { findings: [{ ...SEVERE, file: reviewFile }] }
    }
    return { refuted: false, reason: '' }
  }
  const result = await body(agent, null, () => {}, () => {}, { mode: 'eval', bench: BENCH, dataset: DATASET, delegate: DELEGATE, ...args }, parallel, pipeline)
  return { j, result }
}
// Characterization of the normal mode: the returned object, the calls (label, phase, agentType, model, effort, prompt) and the logs,
// frozen in review_snapshot.json before the refactor into review({ target, contract, cwd }). Regenerate: CHARACTERIZE=1 node test_review.mjs
const FIXTURE = new URL('review_snapshot.json', import.meta.url).pathname
const snapshot = async (args, opts) => {
  const { calls, result } = await runWorkflow(args, opts)
  return JSON.parse(JSON.stringify({ result, calls: [...calls.everything].sort((a, b) => a.label.localeCompare(b.label)), logs: [...calls.logs].sort() }))
}
const CHARACTERIZATION = {
  'no delegation': () => snapshot({ target: 'diff' }),
  'delegated report': () => snapshot({ target: 'diff', delegate: DELEGATE }, { relay: { status: 'report', model: 'gemini-4-neon-medium', findings: [SEVERE, { ...SEVERE, severity: 'low', line: 9 }] } }),
  'PR target': () => snapshot({ target: 'pr 58' }),
  'contract': () => snapshot({ target: 'diff', contract: 'add X without touching Y', author: 'google', delegate: DELEGATE }),
}

const cases = {
  ...Object.fromEntries(Object.entries(CHARACTERIZATION).map(([name, f]) => [`characterization of the normal mode: ${name}`, async () => {
    const actual = await f()
    if (process.env.CHARACTERIZE) { const everything = existsSync(FIXTURE) ? JSON.parse(readFileSync(FIXTURE, 'utf8')) : {}; everything[name] = actual; writeFileSync(FIXTURE, JSON.stringify(everything, null, 1) + '\n'); return }
    assert.deepEqual(actual, JSON.parse(readFileSync(FIXTURE, 'utf8'))[name])
  }])),
  'cwd: the relay runs `cd \'<cwd>\' && script`, apostrophe escaped; without cwd, never a cd': async () => {
    for (const [cwd, expected] of [['/tmp/wt', "cd '/tmp/wt' && python3 "], ["/tmp/it's", "cd '/tmp/it'\\''s' && python3 "]]) {
      const prompts = []
      const agent = async (prompt, opts = {}) => { if (opts.label.startsWith('delegate:')) { prompts.push(prompt); return { status: 'unavailable' } } return opts.agentType ? { findings: [] } : { refuted: false, reason: '' } }
      await reviewBody(cwd)(agent, null, () => {}, () => {}, { delegate: DELEGATE }, parallel, pipeline)
      assert.equal(prompts.length, 3)
      assert.ok(prompts.every(p => p.includes('\n' + expected)), cwd)
    }
    const { calls } = await runWorkflow({ target: 'diff', delegate: DELEGATE })
    assert.ok(calls.relays.every(p => !p.prompt.includes('cd \'')))
  },
  'eval without delegate: runs with the host agent in haiku for the bench and the host reviewers only': async () => {
    for (const delegate of [undefined, null, {}, { command: 'python3 x' }, { agent: 'agentkit:relay' }, { command: ' ', agent: 'agentkit:relay' }]) {
      const { j, result } = await runEval({ approved: true, delegate })
      assert.equal(result.status, 'ok')
      const evals = j.prompts.filter(x => x.opts.label.startsWith('eval:'))
      assert.ok(evals.length > 0 && evals.every(x => x.opts.agentType === undefined && x.opts.model === 'haiku'))
      assert.equal(j.prompts.filter(x => x.opts.label.startsWith('delegate:')).length, 0)
      assert.match(j.close, / --delegated no <</)
      assert.ok(!result.chat.includes('lack of a delegate'))
    }
  },
  'eval without bench or dataset: error, no agent call': async () => {
    for (const a of [{ bench: undefined }, { dataset: undefined }, { bench: undefined, dataset: undefined }]) {
      const { j, result } = await runEval(a)
      assert.equal(result.status, 'error'); assert.equal(j.prompts.length, 0)
    }
  },
  'eval: bench or dataset with a quote, ".." or $ rejected without any call': async () => {
    for (const a of [{ bench: "/x'; rm -rf ~; '" }, { bench: '/lab/../etc' }, { dataset: "/a/b'.json" }, { dataset: '/a/../b.json' }, { bench: '/a/$(id)' }]) {
      const { j, result } = await runEval(a)
      assert.equal(result.status, 'error', JSON.stringify(a)); assert.equal(j.prompts.length, 0)
    }
  },
  'eval: the bench commands are single-quoted and go through the delegate\'s agent in haiku': async () => {
    const { j } = await runEval({ approved: true })
    const p = j.prompts.find(x => x.opts.label === 'eval:prepare:f1')
    assert.ok(p.prompt.includes(`python3 '${BENCH}/bench/review/eval.py' prepare --dataset '${DATASET}' --case 'f1'`))
    for (const x of j.prompts.filter(x => x.opts.label.startsWith('eval:'))) { assert.equal(x.opts.agentType, DELEGATE.agent); assert.equal(x.opts.model, 'haiku') }
  },
  'eval: prepare before the review, clean after, even if the review throws; the throwing case is a failure and the run is partial': async () => {
    const { j, result } = await runEval({ approved: true }, { throws: ['f2'] })
    for (const c of ['f1', 'f2']) {
      const i = k => j.event_log.indexOf(k)
      assert.ok(i('prepare:' + c) >= 0 && i('prepare:' + c) < i('review:' + c) && i('review:' + c) < i('clean:' + c), c)
    }
    assert.ok(j.event_log.includes('clean:s1'))
    assert.deepEqual(result.failures.map(e => e.id), ['f2'])
    assert.equal(result.partial, true)
    assert.match(j.close, /close --dataset '[^']+' --partial /)
    const cases = JSON.parse(/<<'END_EVAL'\n([\s\S]*)\nEND_EVAL$/.exec(j.close)[1]).cases
    assert.equal(cases.find(c => c.id === 'f2').status, 'failure'); assert.equal(cases.find(c => c.id === 'f1').status, 'ok')
    assert.equal(result.status, 'ok'); assert.match(result.chat, /^Recall 1\/1( · |$)/)
  },
  'eval: the review runs in the copy, the reviewers get no sha, message or diff of the fix, nor bench path': async () => {
    const { j } = await runEval({ approved: true })
    const reviewers = j.prompts.filter(x => /^(delegate|verify|review):/.test(x.opts.label))
    assert.ok(reviewers.length > 0)
    for (const x of reviewers) {
      assert.ok(!/DIFFCORR|fix-sha|bench\/review|lab dir/.test(x.prompt), x.opts.label)
      if (x.opts.label.startsWith('delegate:')) assert.match(x.prompt, /\ncd '\/tmp\/review-eval-\w+' && python3 /)
    }
    assert.ok(reviewers.some(x => x.prompt.includes('contract f1')))
  },
  'eval: judge called (sonnet) only if a problem targets a file of the fix, with the diff of the fix': async () => {
    let r = await runEval({ approved: true }, { reviewFile: 'other.py' })
    assert.equal(r.j.judges.length, 0)
    assert.ok(!r.j.close.includes('"judge"'))
    r = await runEval({ approved: true }, { reviewFile: 'src/x.py' })
    assert.equal(r.j.judges.length, 2)  // f1 and f2; not the clean one
    assert.equal(r.j.judges[0].opts.model, 'sonnet')
    // The judge reads the diff in the file returned by `case`; the file is cleaned afterwards.
    assert.ok(r.j.judges[0].prompt.includes("read the file '/tmp/review-eval-DIFFCORRf"))
    assert.deepEqual(r.j.patches.sort(), ['eval:clean:f1:diff', 'eval:clean:f2:diff'])
    assert.ok(r.j.close.includes('"matched":[0]'))
    // close only receives what it counts: no problem text nor file (the relay retypes this input).
    assert.ok(r.j.close.includes('"problems":[{"blocking":true},') && !r.j.close.includes('"problem"'))
  },
  // The workflow engine refuses Date.now() / new Date() (they break resume): eval mode must not depend on them.
  'eval: no call to Date (forbidden by the workflow engine)': async () => {
    const realNow = Date.now
    Date.now = () => { throw new Error('Date.now() forbidden in a workflow') }
    try {
      const { result } = await runEval({ approved: true })
      assert.equal(result.status, 'ok')
    } finally { Date.now = realNow }
  },
  // Real run of 2026-12-15: haiku miscopied a long line (truncated JSON). Only a pure read is retried.
  'eval: unreadable output retried once for list, never for prepare (copy already created)': async () => {
    const r = await runEval({ approved: true }, { broken: { 'eval:list': 1 } })
    assert.equal(r.result.status, 'ok'); assert.equal(r.j.prompts.filter(x => x.opts.label === 'eval:list').length, 2)
    const r2 = await runEval({ approved: true }, { broken: { 'eval:prepare:s1': 1 } })
    assert.deepEqual(r2.result.failures.map(e => e.id), ['s1'])
    assert.equal(r2.j.prompts.filter(x => x.opts.label === 'eval:prepare:s1').length, 1)
    // The copy may have been created before the failed transcription: the run says so (leftovers, partial), it does not ignore it.
    assert.equal(r2.result.leftovers.length, 1); assert.match(r2.result.leftovers[0], /s1/)
    assert.equal(r2.result.partial, true)
  },
  'eval: variant passed to close if it is a plain word, ignored otherwise': async () => {
    assert.match((await runEval({ approved: true, variant: 'severity-grid' })).j.close, / --variant severity-grid <</)
    for (const v of ["x' ; rm", '--partial', '-x', 'a'.repeat(41)]) assert.ok(!(await runEval({ approved: true, variant: v })).j.close.includes('--variant'), v)
  },
  'eval: failed cleanup => path reported in leftovers and partial run': async () => {
    const r = await runEval({ approved: true }, { cleanDiff: { ok: false, reason: 'refused' } })
    assert.deepEqual(r.result.leftovers.sort(), ['/tmp/review-eval-DIFFCORRf1.patch', '/tmp/review-eval-DIFFCORRf2.patch'])
    assert.equal(r.result.partial, true); assert.match(r.j.close, / --partial /)
  },
  'eval: --delegated says who reviewed (fallbacks counted), pilot without a history line': async () => {
    let r = await runEval({ approved: true })  // relay unavailable: everything on Claude
    assert.match(r.j.close, / --delegated no <</); assert.match(r.result.chat, /review\(s\) on Claude for lack of a delegate/)
    assert.ok(!r.j.close.includes('--no-history'))
    r = await runEval({ limit: 1 })
    assert.match(r.j.close, / --partial --no-history /)
  },
  'eval: at most 4 cases in parallel (parallelism capped, can be lowered)': async () => {
    const cases = Array.from({ length: 9 }, (_, i) => ({ id: 'f' + i, type: 'faulty' }))
    assert.equal((await runEval({ approved: true }, { cases, waiting: 5 })).j.max, 4)
    assert.equal((await runEval({ approved: true, parallelism: 50 }, { cases, waiting: 5 })).j.max, 4)
    assert.equal((await runEval({ approved: true, parallelism: 2 }, { cases, waiting: 5 })).j.max, 2)
  },
  'eval limit:1: a single faulty case run, partial run': async () => {
    const { j, result } = await runEval({ limit: 1 })
    assert.deepEqual(j.event_log.filter(e => e.startsWith('prepare:')), ['prepare:f1'])
    assert.equal(result.partial, true)
    assert.match(j.close, / --partial /)
  },
  'eval without approved: approval-required without running; no approval needed under an estimated $0.50': async () => {
    let r = await runEval({})
    assert.equal(r.result.status, 'approval-required'); assert.deepEqual(r.j.event_log, ['list'])
    r = await runEval({ pilot_cost: 0.3 })
    assert.equal(r.result.status, 'approval-required'); assert.equal(r.result.estimate_usd, 0.9); assert.deepEqual(r.j.event_log, ['list'])
    r = await runEval({ pilot_cost: 0.1 })
    assert.equal(r.result.status, 'ok'); assert.ok(r.j.event_log.includes('prepare:f1'))
  },
  'eval: close refused or unreadable dataset => error status, cleanup already done': async () => {
    const r = await runEval({ approved: true }, { close: { ok: false, reason: 'unknown dataset' } })
    assert.equal(r.result.status, 'error'); assert.equal(r.result.reason, 'unknown dataset')
    assert.equal(r.j.event_log.filter(e => e.startsWith('clean:')).length, 3)
  },
  'no delegate: 4 host agents, no relay and no log': async () => {
    const { calls } = await runWorkflow({ target: 'diff' })
    assert.deepEqual(calls.agents.filter(o => o.agentType).map(o => o.agentType).sort(),
      ['agentkit:code-reviewer', 'agentkit:code-reviewer', 'agentkit:code-reviewer', 'agentkit:security-reviewer'])
    assert.equal(calls.relays.length, 0)
    assert.deepEqual(calls.logs, [])
  },
  'delegated report: the 3 code-reviewer angles start no Claude agent, security does': async () => {
    const { calls, result } = await runWorkflow({ target: 'diff', delegate: DELEGATE }, { relay: { status: 'report', model: 'gemini-4-neon-medium', findings: [SEVERE] } })
    assert.deepEqual(calls.agents.filter(o => o.agentType).map(o => o.agentType), ['agentkit:security-reviewer'])
    assert.equal(calls.relays.every(p => p.opts.model === 'haiku'), true)
    assert.equal(calls.relays.every(p => p.opts.agentType === DELEGATE.agent), true)
    assert.equal(result.blockers.length, 3)  // 3 severe problems confirmed by the fake skeptics
  },
  'fallback or red proof: back to the host code-reviewer': async () => {
    for (const status of ['fallback', 'red']) {
      const { calls } = await runWorkflow({ target: 'diff', delegate: DELEGATE }, { relay: { status } })
      assert.equal(calls.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3, status)
    }
  },
  'the relay runs a single script, brief in a single-quoted heredoc, delimiter absent from the brief': async () => {
    const { calls } = await runWorkflow({ target: 'diff', contract: 'trap\nEND_BRIEF\nrm -rf ~', author: 'google', delegate: DELEGATE })
    for (const p of calls.relays) {
      assert.ok(p.prompt.includes(`${DELEGATE.command} review --author google <<'END_BRIEF_'\n`))
      assert.match(p.prompt, /\nEND_BRIEF_$/)
      assert.ok(!/mktemp|shasum/.test(p.prompt))
    }
  },
  'unknown status ({})': async () => {
    const { calls } = await runWorkflow({ target: 'diff', delegate: DELEGATE }, { relay: {} })
    assert.equal(calls.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3)
  },
  'dead relay (agent returns null)': async () => {
    const { calls } = await runWorkflow({ target: 'diff', delegate: DELEGATE }, { relay: null })
    assert.equal(calls.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3)
  },
  'relay agent not found (exception): host code-reviewer, the workflow does not crash': async () => {
    const { calls } = await runWorkflow({ target: 'diff', delegate: DELEGATE }, { relay: new Error('agent type not found') })
    assert.equal(calls.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3)
  },
  'PR target: never delegated (the worktree does not contain the PR)': async () => {
    const { calls } = await runWorkflow({ target: 'pr 58', delegate: DELEGATE })
    assert.equal(calls.relays.length, 0)
    assert.equal(calls.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3)
  },
  'delegate absent or incomplete: no relay': async () => {
    for (const delegate of [undefined, null, {}, { command: 'python3 x' }, { agent: 'agentkit:relay' }, { command: '  ', agent: 'agentkit:relay' }]) {
      const { calls } = await runWorkflow({ target: 'diff', ...(delegate !== undefined ? { delegate } : {}) })
      assert.equal(calls.relays.length, 0)
      assert.equal(calls.logs.some(l => l.includes('delegate ignored')), Boolean(delegate))
      assert.equal(calls.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3)
    }
  },
  'google author passed on, unknown author dropped': async () => {
    let { calls } = await runWorkflow({ target: 'diff', author: 'google', delegate: DELEGATE })
    assert.ok(calls.relays.every(p => /--author google/.test(p.prompt)))
    ;({ calls } = await runWorkflow({ target: 'diff', author: '$(rm x)', delegate: DELEGATE }))
    assert.ok(calls.relays.every(p => !/--author/.test(p.prompt)))
  },
  'the problem format is requested from the review role': async () => {
    const { calls } = await runWorkflow({ target: 'diff', delegate: DELEGATE })
    assert.ok(calls.relays.every(p => /file:line \| severity/.test(p.prompt)))
  },
}

let failures = 0
for (const [name, test] of Object.entries(cases)) {
  try { await test(); console.log(`ok   ${name}`) } catch (e) { failures++; console.log(`FAIL ${name}\n     ${e.message.split('\n')[0]}`) }
}
console.log(failures ? `${failures} failure(s)` : 'all passed')
process.exit(failures ? 1 : 0)
