import {api, useAccountStorage} from './access.jsx'
import React, {useState} from 'react'

const starter = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>My counter</title>
<style>
  body { max-width: 36rem; margin: 3rem auto; padding: 1rem; font: 18px system-ui; }
  button { padding: .6rem 1rem; }
</style>
<h1>My counter</h1>
<button type="button">Count clicks</button>
<output>0</output>
<script>
  let count = 0
  document.querySelector('button').onclick = () => {
    document.querySelector('output').textContent = ++count
  }
</script>
</html>`

function save(blob, filename) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 30000)
}

export default function ProjectBuilder({brief, setBrief, provider}) {
  const storage = useAccountStorage()
  const [source, setSource] = useState(() => storage.getItem('loki-project-html') ?? starter)
  const [preview, setPreview] = useState('')
  const [busy, setBusy] = useState(false)
  const [building, setBuilding] = useState(false)
  const [status, setStatus] = useState('')
  const [buildStatus, setBuildStatus] = useState('')

  function edit(html) {
    setSource(html)
    setPreview('')
    try { storage.setItem('loki-project-html', html) }
    catch { setStatus('Browser storage is full. Download your HTML to keep it.') }
  }

  async function generate() {
    setBusy(true)
    setStatus('Generating the project…')
    try {
      const response = await api('/api/work/generate', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({brief, provider: provider || null})
      })
      const result = await response.json()
      if (!response.ok) throw Error(typeof result.detail === 'string' ? result.detail : 'Generation failed.')
      edit(result.html)
      setPreview(result.html)
      setStatus('Project generated.')
    } catch (e) { setStatus(e.message) }
    finally { setBusy(false) }
  }

  async function buildLoki() {
    setBuilding(true)
    setBuildStatus('Building the Codespace frontend…')
    try {
      const response = await api('/api/work/build', {method:'POST'})
      if (!response.ok) throw Error((await response.json()).detail || 'Build failed.')
      save(await response.blob(), 'loki-frontend.zip')
      setBuildStatus('Build passed. Your ZIP is ready in downloads.')
    } catch (e) { setBuildStatus(e.message) }
    finally { setBuilding(false) }
  }

  return <section className="project-builder">
    <h2>Build a web project</h2>
    <label htmlFor="project-brief">Describe your single-page app</label>
    <textarea id="project-brief" value={brief} maxLength={4000} disabled={busy} onChange={e => setBrief(e.target.value)}/>
    <div className="controls"><button disabled={busy || !brief.trim()} onClick={generate}>Generate HTML{provider ? ' with '+provider : ''}</button></div>
    <p role="status">{status}</p>
    <label htmlFor="project-source">Editable index.html</label>
    <textarea id="project-source" spellCheck="false" disabled={busy} value={source} onChange={e => edit(e.target.value)}/>
    <div className="controls"><button disabled={busy || !source.trim()} onClick={() => setPreview(source)}>Run preview</button>
      <button disabled={busy || !source.trim()} onClick={() => save(new Blob([source], {type:'text/html'}), 'index.html')}>Download HTML</button></div>
    {preview && <iframe title="Project preview" sandbox="allow-scripts" referrerPolicy="no-referrer" srcDoc={preview}/>}
    <h2>Build Satyam12m/loki</h2>
    <p>Compile the current Codespace frontend and download the production files.</p>
    <div className="controls"><button disabled={building} onClick={buildLoki}>Build Loki frontend</button></div>
    <p role="status">{buildStatus}</p>
  </section>
}
