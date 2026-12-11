import {api, useAccountStorage, AccountGate} from './access.jsx'
import React, {useEffect, useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import ProjectBuilder from './ProjectBuilder.jsx'
import RepositoryPicker from './RepositoryPicker.jsx'
import {loadChatTurns, saveChatTurns} from './chatStorage.js'
import './style.css'

const Work = React.lazy(() => import('./Work.jsx'))

function location(p) {
  return p.path + ':' + p.start_line + '–' + p.end_line + ' @ ' + p.commit_sha.slice(0, 8)
}
function Evidence({turn, index}) {
  const inspector = useRef(null)
  if (turn.scope !== 'repository') return null
  return <>
    {turn.citations.map((p,i) => <div className="citation" key={i}>
      <span>{p.claim}</span><a href={'#passage-'+index+p.chunk_id} onClick={()=>{inspector.current.open=true}}>{location(p)}</a>
    </div>)}
    <details ref={inspector}><summary>Retrieved Passages &amp; Verification · {turn.passages.length}</summary>
      {turn.not_established.map((gap,i)=><p key={i}><strong>Not established</strong> {gap}</p>)}
      {!!turn.rejected_chunk_ids.length && <p>Rejected citation IDs: {turn.rejected_chunk_ids.join(', ')}</p>}
      {turn.passages.map(p=><section key={p.chunk_id} id={'passage-'+index+p.chunk_id}>
        <b>{p.chunk_id} · BM25 {p.score.toFixed(2)}</b><code>{location(p)}</code><pre>{p.snippet}</pre>
      </section>)}
    </details>
  </>
}
function Chat() {
  const storage = useAccountStorage()
  const [turns,setTurns]=useState(()=>loadChatTurns(storage)), [text,setText]=useState(''), [mode,setMode]=useState('auto')
  const [busy,setBusy]=useState(false), [error,setError]=useState(''), [health,setHealth]=useState(null)
  const [provider,setProvider]=useState('')
  const activeProvider = provider || health?.provider?.toLowerCase() || ''
  const defaultLabel = health?.repository || 'Satyam12m/loki'
  const [repository, setRepository] = useState('')
  const conversation = turns.filter(t => t.provider.toLowerCase() === activeProvider && (t.repository || '') === repository)
  function selectRepository(id) {
    setRepository(id)
    setMode('repository')
  }
  const bottom=useRef(null)
  useEffect(() => {
    const controller = new AbortController()
    const query = provider ? '?provider=' + provider : ''
    api('/api/health' + query, {signal:controller.signal})
      .then(r => r.json()).then(setHealth)
      .catch(() => { if (!controller.signal.aborted) setHealth({}) })
    return () => controller.abort()
  }, [provider])
  useEffect(()=>{bottom.current?.scrollIntoView({block:'nearest'})},[turns,busy])
  useEffect(()=>{saveChatTurns(storage, turns)},[turns])
  async function send(e) {
    e.preventDefault()
    const question=text.trim()
    if(!question || busy || !activeProvider) return
    setBusy(true); setError(''); setText('')
    const history=conversation.flatMap(t=>[{role:'user',content:t.question,scope:t.scope},
      {role:'assistant',content:t.answer.slice(0,8000),scope:t.scope}]).slice(-16)
    try {
      const submission = await api('/api/chat/jobs', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({question,history,mode,provider:activeProvider,repository:repository || null})
      })
      if (!submission.ok) throw Error(submission.status === 429 ? 'Loki is busy. Try again shortly.' : 'Could not submit the question ('+submission.status+').')
      const {id} = await submission.json()
      let result
      let retries = 0
      while (!result) {
        await new Promise(resolve => setTimeout(resolve, 1500))
        const response = await api('/api/chat/jobs/'+id, {cache:'no-store'})
        if ([503,504].includes(response.status) && retries++ < 5) continue
        if (!response.ok) {
          const failure = await response.json().catch(()=>({}))
          throw Error(failure.detail || 'Could not get the answer ('+response.status+').')
        }
        retries = 0
        if (response.status !== 202) result = await response.json()
      }
      setTurns(old=>[...old,{...result,question}])
    } catch(e) {setText(question); setError(e.message)} finally {setBusy(false)}
  }
  const [page, setPage] = useState('Chat')
  const [brief, setBrief] = useState('')
  const [workItems, setWorkItems] = useState([])
  const nextItemId = useRef(1)

  function openInWork(question, turn = null) {
    const item = {id: nextItemId.current++, question, turn, repository, done: false}
    setWorkItems(items => {
      const existing = items.find(entry => entry.question === question && entry.turn === turn && entry.repository === repository)
      return existing ? [existing, ...items.filter(entry => entry !== existing)] : [item, ...items]
    })
    setBrief(question)
    setPage('Work')
  }

  function toggleItem(id) {
    setWorkItems(items => items.map(item => item.id === id ? {...item, done: !item.done} : item))
  }
  return <><div className="green-flame" aria-hidden="true"><i/><i/><i/></div>
    <header><div className="brand"><img src={import.meta.env.BASE_URL + 'loki-mark.svg'} width="54" height="54" alt="" />
      <span className="wordmark" aria-label="Loki"><b>L</b><b>O</b><b>K</b><b>I</b></span></div>
    <nav aria-label="Modes">{['Chat','Work'].map(name =>
      <button key={name} aria-pressed={page === name} onClick={() => setPage(name)}>{name}</button>
    )}</nav><div className="minutes-duty"><img className="minutes-portrait" src={import.meta.env.BASE_URL + 'miss-minutes.svg'} width="64" height="66" alt="" />
      <span>Miss Minutes<small>Requirement review</small></span></div></header>
    {page === 'Work' ? <React.Suspense fallback={<main>Loading Work…</main>}>
      <Work>
        <ProjectBuilder brief={brief} setBrief={setBrief} provider={activeProvider}/>
        <section aria-labelledby="work-list">
          <h2 id="work-list">Work list</h2>
          {!workItems.length && <p>Use “Open in Work” on a Chat message or draft to add a task here.</p>}
          {workItems.map(item => <article key={item.id}>
            <label className="work-item"><input type="checkbox" checked={item.done}
              onChange={() => toggleItem(item.id)} /><span>{item.question}</span></label>
            <small>{item.repository || defaultLabel}</small>
            {item.turn && <><p>{item.turn.answer}</p><Evidence turn={item.turn} index={'work-'+item.id}/></>}
          </article>)}
        </section>
      </Work>
    </React.Suspense> :
    <main><div className="heading"><h1>Chat</h1><span className="status">{health===null?'Connecting…':(health.provider || 'Model') + (health.model_ready?' online':' unavailable')}</span></div>
    <RepositoryPicker defaultLabel={defaultLabel} value={repository} onChange={selectRepository} disabled={busy}/>
    <div className="thread" aria-live="polite">
      {!conversation.length && <p className="empty">Ask a question about your project or start a conversation.</p>}
      {conversation.map((t,i)=><article key={i}><h3>You</h3><p>{t.question}</p><h3>Loki · {t.provider}</h3><p>{t.answer}</p><Evidence turn={t} index={i}/>
        <div className="controls"><button onClick={() => openInWork(t.question, t)}>Open in Work</button></div></article>)}
      {busy && <p>Waiting for Loki…</p>}<div ref={bottom}/></div>
    <form onSubmit={send}><label htmlFor="message">Message</label><textarea id="message" maxLength={4000} value={text} placeholder="Ask Loki…" disabled={busy} onChange={e=>setText(e.target.value)}
      onKeyDown={e => {
        if (e.key !== 'Enter' || e.shiftKey || e.nativeEvent.isComposing || e.nativeEvent.keyCode === 229) return
        e.preventDefault()
        if (!e.repeat) e.currentTarget.form.requestSubmit()
      }}/>
    <div className="controls"><label>Provider <select value={activeProvider} disabled={busy} onChange={e=>{
      setHealth(null); setError(''); setProvider(e.target.value)
    }}>
      {!activeProvider && <option value="">Select provider</option>}
      <option value="gemini">Gemini</option><option value="ollama">Ollama</option>
    </select></label><label>Context <select value={mode} onChange={e=>setMode(e.target.value)}><option value="auto">Automatic</option><option value="general">General</option><option value="repository">Repository</option></select></label>
    <button type="button" disabled={!text.trim() || busy} onClick={() => openInWork(text.trim())}>Open in Work</button>
    <button disabled={busy||!text.trim()||!activeProvider}>Send ↑</button></div>{error && <p role="alert">{error}</p>}</form></main>}</>
}
createRoot(document.getElementById('root')).render(<AccountGate><Chat/></AccountGate>)
