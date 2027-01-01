import { StrictMode, useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { call, money, type Line, type Reply, type Result, type Rules, type Start, type WhatIf } from './api'
import './style.css'

const KIND: Record<string, string> = { 'State of Good Repair': 'Repairs', 'Growth Related': 'Growth', 'Service Improvement and Enhancement': 'Better services' }

function App() {
  const [start, setStart] = useState<Start>()
  const [rules, setRules] = useState<Rules>()
  const [result, setResult] = useState<Result>()
  const [chosen, setChosen] = useState<WhatIf>()
  const [filter, setFilter] = useState('')
  const [error, setError] = useState('')
  const latest = useRef(0)
  const panel = useRef<HTMLElement>(null)

  useEffect(() => { call<Start>('/start').then((s) => { setStart(s); setRules(s.rules) }, (e: Error) => setError(e.message)) }, [])
  useEffect(() => {
    if (!rules) return
    const mine = ++latest.current
    setChosen(undefined)
    const timer = setTimeout(() => call<Result>('/result', rules).then(
      (r) => { if (mine === latest.current) { setResult(r); setError('') } },
      (e: Error) => { if (mine === latest.current) setError(e.message) }), 200)
    return () => clearTimeout(timer)
  }, [rules])

  if (!start || !rules) return <main>{error && <p className="error" role="alert">{error}</p>}</main>
  const open = async (id: number) => {
    try { setChosen(await call<WhatIf>('/what-would-it-take', { rules, project: id })); setTimeout(() => panel.current?.focus()) } catch (e) { setError((e as Error).message) }
  }
  const shown = result?.changed.filter((c) => `${c.title} ${c.program}`.toLowerCase().includes(filter.toLowerCase())) ?? []
  const kept = [
    ...rules.keep_programs.map((p) => ({ label: p, drop: () => setRules({ ...rules, keep_programs: rules.keep_programs.filter((x) => x !== p) }) })),
    ...rules.keep_wards.map((w) => ({ label: start.wards[w], drop: () => setRules({ ...rules, keep_wards: rules.keep_wards.filter((x) => x !== w) }) })),
    ...rules.keep_projects.map((p) => ({ label: start.projects[p], drop: () => setRules({ ...rules, keep_projects: rules.keep_projects.filter((x) => x !== p) }) }))]

  return (
    <>
      <header><strong>Trade-Off</strong><span>Toronto's 2026–2035 capital plan. An exercise, not the City's advice.</span></header>
      <div className="page">
        <aside>
          <Ask start={start} rules={rules} onApply={setRules} />
          <h2>Rules</h2>
          <Slider label="Cut the budget by" value={rules.cut} max={0.4} onChange={(cut) => setRules({ ...rules, cut })} />
          <Slider label="Most any ward can lose" value={rules.ward_limit} max={1} onChange={(ward_limit) => setRules({ ...rules, ward_limit })} />
          <Slider label="Most any program can lose" value={rules.program_limit} max={1} onChange={(program_limit) => setRules({ ...rules, program_limit })} />
          <fieldset><legend>How much each kind of project matters</legend>
            {Object.entries(rules.weights).map(([name, w]) => (
              <label key={name} className="weight"><span>{KIND[name]}</span><input type="range" min={1} max={5} value={w} onChange={(e) => setRules({ ...rules, weights: { ...rules.weights, [name]: +e.target.value } })} /><output>{w}</output></label>))}
            <small>Safety and legally required projects are always kept.</small>
          </fieldset>
          {kept.length > 0 && <div><h3>Always keep</h3><ul className="kept">{kept.map((k) => <li key={k.label}><span>{k.label}</span><button aria-label={`Stop keeping ${k.label}`} onClick={k.drop}>Remove</button></li>)}</ul></div>}
        </aside>
        <main>
          {error && <p className="error" role="alert">{error}</p>}
          {result && (
            <>
              <section className="headline">
                <h1>{rules.cut === 0 ? 'Nothing has to go' : `To save ${money(result.total - result.available)}, ${count(result, 'cut')}`}</h1>
                <p>{result.kept} of {result.kept + result.changed.length} projects stay on schedule{result.changed.some((c) => c.status === 'delayed') ? `, and ${result.changed.filter((c) => c.status === 'delayed').length} are delayed` : ''}. {result.small} projects under $5 million are always kept.</p>
              </section>
              {chosen && <Take ref={panel} answer={chosen} onKeep={() => setRules({ ...rules, keep_projects: [...rules.keep_projects, chosen.project.id] })} onClose={() => setChosen(undefined)} />}
              {result.programs.length > 0 && (
                <section>
                  <h2>Who loses</h2>
                  <ul className="bars">{result.programs.slice(0, 8).map((p) => <li key={p.name}><span>{p.name}</span><i style={{ width: `${(p.lost / result.programs[0].lost) * 100}%` }} /><b>{money(p.lost)}</b><small>{Math.round(p.share * 100)}% of its plan</small></li>)}</ul>
                </section>)}
              {result.changed.length > 0 && (
                <section>
                  <div className="row"><h2>Cut or delayed</h2><input type="search" aria-label="Find a project" placeholder="Find a project" value={filter} onChange={(e) => setFilter(e.target.value)} /></div>
                  <ul className="projects">{shown.map((c) => (
                    <li key={c.id}><button aria-pressed={chosen?.project.id === c.id} onClick={() => open(c.id)}><span><b>{c.title}</b><small>{c.program} · {KIND[c.category]}</small></span><span className="cost">{money(c.cost)}<small className={c.status}>{state(c)}</small></span></button></li>))}
                  </ul>
                  {shown.length === 0 && <p>No cut or delayed project matches “{filter}”.</p>}
                </section>)}
            </>)}
        </main>
      </div>
    </>
  )
}

const state = (c: Line) => (c.status === 'delayed' ? `Delayed ${c.delay} year${c.delay > 1 ? 's' : ''}` : c.status === 'cut' ? 'Cut' : 'Kept')
const count = (r: Result, status: string) => { const n = r.changed.filter((c) => c.status === status).length; return `${n} project${n === 1 ? ' has' : 's have'} to go` }

function Slider({ label, value, max, onChange }: { label: string; value: number; max: number; onChange: (v: number) => void }) {
  return <label className="slider"><span>{label}<output>{Math.round(value * 100)}%</output></span><input type="range" min={0} max={max * 100} value={Math.round(value * 100)} onChange={(e) => onChange(+e.target.value / 100)} /></label>
}

function Ask({ start, rules, onApply }: { start: Start; rules: Rules; onApply: (r: Rules) => void }) {
  const [text, setText] = useState('')
  const [reply, setReply] = useState<Reply>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const read = async (t: string) => {
    setText(t); setBusy(true); setError(''); setReply(undefined)
    try { setReply(await call<Reply>('/requests', { text: t, rules })) } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  const submit = (e: FormEvent) => { e.preventDefault(); if (text.trim().length > 2) read(text) }
  return (
    <div className="request">
      <form onSubmit={submit}><label htmlFor="request">Say what matters to you</label><div className="row"><input id="request" value={text} maxLength={400} autoComplete="off" onChange={(e) => setText(e.target.value)} /><button disabled={busy}>Read</button></div></form>
      {!reply && <div className="samples">{!start.live && <small>This demo knows these:</small>}{start.samples.map((s) => <button key={s} disabled={busy} onClick={() => read(s)}>{s}</button>)}</div>}
      <div aria-live="polite">
        {error && <p className="error">{error}</p>}
        {reply?.unclear && <div className="reply"><p>{reply.unclear}</p><button onClick={() => setReply(undefined)}>OK</button></div>}
        {reply && reply.changes.length > 0 && <div className="reply"><p>This would change the rules:</p><ul>{reply.changes.map((c) => <li key={c}>{c}</li>)}</ul><div className="row"><button className="primary" onClick={() => { onApply(reply.rules); setReply(undefined); setText('') }}>Change the rules</button><button onClick={() => setReply(undefined)}>Cancel</button></div></div>}
      </div>
    </div>
  )
}

function Take({ answer, onKeep, onClose, ref }: { answer: WhatIf; onKeep: () => void; onClose: () => void; ref: React.Ref<HTMLElement> }) {
  const { project, swap } = answer
  return (
    <section className="take" tabIndex={-1} ref={ref} aria-label={`What it takes to keep ${project.title}`}>
      <div className="row"><h2>What would it take to keep {project.title}?</h2><button onClick={onClose}>Close</button></div>
      <div className="ways">
        <div><h3>Find new money</h3><p className="big">{money(answer.extra_money)}</p><p>Then nothing else changes.</p></div>
        <div>
          <h3>Or give up something else</h3>
          {answer.impossible && <p>{answer.impossible}.</p>}
          {swap && <>
            <ul>{swap.worse_off.slice(0, 6).map((l) => <li key={l.id}><span>{l.title}</span><span>{money(l.cost)}, {state(l).toLowerCase()}</span></li>)}</ul>
            {swap.worse_off.length > 6 && <p>And {swap.worse_off.length - 6} smaller ones.</p>}
            {swap.worse_off.length === 0 && <p>Nothing. There is enough unspent money.</p>}
            {swap.better_off.length > 0 && <p>That also lets {swap.better_off.length === 1 ? swap.better_off[0].title : `${swap.better_off.length} other projects`} go ahead or start sooner.</p>}
          </>}
        </div>
      </div>
      {swap && <p className={swap.tie ? 'verdict tie' : 'verdict'}>{swap.tie ? "By your rules, both plans are equally good. The rules can't settle this one, so a person has to." : `By your rules, the swap makes the plan ${(swap.harm * 100).toFixed(1)}% worse.`}</p>}
      {swap && <button className="primary" onClick={onKeep}>Keep it, and accept the swap</button>}
    </section>
  )
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
