import {api} from './access.jsx'
import React, {useEffect, useState} from 'react'

export default function RepositoryPicker({value, onChange, disabled, defaultLabel}) {
  const [repos, setRepos] = useState([])
  const [url, setUrl] = useState('')
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    api('/api/repositories', {signal: controller.signal}).then(async response => {
      if (!response.ok) throw Error()
      const available = await response.json()
      setRepos(current => [...new Map([...available, ...current].map(repo => [repo.id, repo])).values()])
    }).catch(() => {
      if (!controller.signal.aborted) setError('Could not load the repository list.')
    })
    return () => controller.abort()
  }, [])

  async function add(event) {
    event.preventDefault()
    if (!url.trim() || adding || disabled) return
    setError('')
    setAdding(true)
    try {
      const response = await api('/api/repositories', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({url: url.trim()})
      })
      const repo = await response.json()
      if (!response.ok) throw Error(typeof repo.detail === 'string' ? repo.detail : 'Could not add the repository.')
      setRepos(current => [...current.filter(item => item.id !== repo.id), repo])
      onChange(repo.id)
      setUrl('')
    } catch (failure) {
      setError(failure.message)
    } finally {
      setAdding(false)
    }
  }

  return <details className="repo-picker"><summary>Repository · {value || defaultLabel}</summary>
    <label>Search repository <select value={value} disabled={disabled || adding} onChange={e => onChange(e.target.value)}>
      <option value="">{defaultLabel}</option>
      {repos.map(repo => <option key={repo.id} value={repo.id}>{repo.id} @ {repo.commit_sha.slice(0, 8)}</option>)}
    </select></label>
    <form onSubmit={add}><label htmlFor="repo-url">Public GitHub repository</label>
      <div className="controls"><input id="repo-url" placeholder="owner/repository" maxLength={240} value={url}
        disabled={adding || disabled} onChange={e => setUrl(e.target.value)} />
        <button disabled={!url.trim() || adding || disabled}>{adding ? 'Indexing…' : 'Add repository'}</button></div>
    </form>{error && <p role="alert">{error}</p>}
  </details>
}
