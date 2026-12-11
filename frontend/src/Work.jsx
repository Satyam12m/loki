import {api, useAccountStorage} from './access.jsx'
import React, {useEffect, useRef, useState} from 'react'
import mermaid from 'mermaid'
import {eligibleCandidates, sharedSlots} from './availability.js'
import {
  createNextRequirementVersion,
  createRequirementVersion,
  isRequirementVersion,
  syncRuleArtifacts,
} from './workArtifacts.js'

const STORAGE_KEY = 'loki-work-requirement-versions'
const teamSchedule = ['Mon 10:00', 'Tue 14:00', 'Thu 11:00']
const exampleCandidates = [
  {name: 'Asha', schedule: ['Mon 10:00', 'Wed 09:00']},
  {name: 'Ravi', schedule: ['Tue 14:00', 'Thu 11:00']},
  {name: 'Mira', schedule: ['Mon 10:00', 'Tue 14:00', 'Thu 11:00']},
].map(candidate => {
  const overlap = sharedSlots(teamSchedule, candidate.schedule)
  return {...candidate, overlap, sharedSlots: overlap.length}
})

function loadVersions(storage) {
  const starter = syncRuleArtifacts(createRequirementVersion(2))
  try {
    const stored = storage.getItem(STORAGE_KEY)
    if (stored === null) return {versions: [starter], message: ''}
    const versions = JSON.parse(stored)
    if (!Array.isArray(versions) || !versions.length || versions.some(version => !isRequirementVersion(version))) {
      throw new Error('Saved requirement versions have an invalid format.')
    }
    const sorted = [...versions].sort((a, b) => a.version - b.version)
    if (new Set(sorted.map(version => version.version)).size !== sorted.length) {
      throw new Error('Saved requirement versions contain duplicate version numbers.')
    }
    return {versions: sorted, message: ''}
  } catch (failure) {
    return {versions: [starter], message: `Could not load saved Work versions: ${failure.message}`}
  }
}

mermaid.initialize({
  startOnLoad: false,
  securityLevel: 'strict',
  htmlLabels: false,
  flowchart: {htmlLabels: false, useMaxWidth: false},
  theme: 'base',
  themeVariables: {
    fontFamily: 'Arial, sans-serif', primaryColor: '#e5f1e9', primaryTextColor: '#183b31',
    primaryBorderColor: '#33745d', lineColor: '#395b4b', edgeLabelBackground: '#faf8ef'
  }
})

export default function Work({children}) {
  const storage = useAccountStorage()
  const [initial] = useState(() => loadVersions(storage))
  const [versions, setVersions] = useState(initial.versions)
  const [draft, setDraft] = useState(initial.versions.at(-1))
  const [notice, setNotice] = useState(initial.message)
  const [artifactsSynced, setArtifactsSynced] = useState(true)
  const [diagramError, setDiagramError] = useState('')
  const [workflowError, setWorkflowError] = useState('')
  const [checking, setChecking] = useState(false)
  const [acceptance, setAcceptance] = useState(null)
  const diagram = useRef(null)
  const renderId = useRef(0)
  const eligible = eligibleCandidates(exampleCandidates, draft.minimumSharedSlots)

  useEffect(() => {
    let active = true
    const id = `availability-chart-${++renderId.current}`
    setDiagramError('')
    diagram.current?.replaceChildren()
    mermaid.render(id, draft.diagram).then(({svg}) => {
      if (!active) return
      diagram.current.innerHTML = svg
    }).catch(() => {
      if (active) setDiagramError('Could not render the diagram source. Check its Mermaid syntax.')
    })
    return () => { active = false }
  }, [draft.diagram])

  function updateDraft(field, value) {
    setDraft(current => ({...current, [field]: value}))
    if (field === 'minimumSharedSlots') setArtifactsSynced(false)
    setAcceptance(null)
    setWorkflowError('')
    setNotice('')
  }

  function saveVersion() {
    if (!artifactsSynced) {
      setWorkflowError('Regenerate the requirement and design artifacts before saving this rule version.')
      return
    }
    const next = createNextRequirementVersion(draft, versions)
    const updated = [...versions, next]
    try {
      storage.setItem(STORAGE_KEY, JSON.stringify(updated))
    } catch (failure) {
      setWorkflowError(`Could not save this requirement version: ${failure.message}`)
      return
    }
    setVersions(updated)
    setDraft(next)
    setArtifactsSynced(true)
    setAcceptance(null)
    setWorkflowError('')
    setNotice(`Saved version ${next.version} in this browser.`)
  }

  function selectVersion(versionNumber) {
    const selected = versions.find(version => version.version === Number(versionNumber))
    if (!selected) return
    setDraft({...selected})
    setArtifactsSynced(true)
    setAcceptance(null)
    setWorkflowError('')
    setNotice(`Viewing saved version ${selected.version}.`)
  }

  function regenerateArtifacts() {
    setDraft(current => syncRuleArtifacts(current))
    setArtifactsSynced(true)
    setAcceptance(null)
    setWorkflowError('')
    setNotice('Requirement, algorithm, and diagram were regenerated from the selected minimum.')
  }

  async function runAcceptanceTest() {
    if (!artifactsSynced) {
      setWorkflowError('Regenerate the requirement and design artifacts before running the acceptance test.')
      return
    }
    setChecking(true)
    setWorkflowError('')
    setAcceptance(null)
    try {
      const response = await api('/api/work/schema-test', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          requirement_version: draft.version,
          minimum_shared_slots: draft.minimumSharedSlots,
          team_slots: teamSchedule,
          candidates: exampleCandidates.map(candidate => ({name: candidate.name, slots: candidate.schedule})),
        }),
      })
      const result = await response.json()
      if (!response.ok) throw Error(typeof result.detail === 'string' ? result.detail : 'The schema test failed.')
      const expected = eligible.map(candidate => candidate.name)
      const passed = result.constraint_enforced
        && JSON.stringify(result.eligible_candidates) === JSON.stringify(expected)
      setAcceptance({...result, expected_candidates: expected, passed})
      if (!passed) setWorkflowError('The JavaScript rule and database rule disagree.')
    } catch (failure) {
      setWorkflowError(failure.message)
    } finally {
      setChecking(false)
    }
  }

  async function download() {
    setWorkflowError('')
    const rendered = diagram.current?.querySelector('svg')
    if (!rendered) {
      setWorkflowError('Render a valid diagram before exporting it.')
      return
    }
    const svg = rendered.cloneNode(true)
    const {width, height} = svg.viewBox.baseVal
    svg.setAttribute('width', width)
    svg.setAttribute('height', height)
    const source = new XMLSerializer().serializeToString(svg)
    const sourceUrl = URL.createObjectURL(new Blob([source], {type: 'image/svg+xml;charset=utf-8'}))
    let imageUrl
    try {
      const image = new Image()
      image.src = sourceUrl
      await image.decode()
      const canvas = document.createElement('canvas')
      const scale = 3, padding = 24
      canvas.width = Math.ceil((width + 2 * padding) * scale)
      canvas.height = Math.ceil((height + 2 * padding) * scale)
      const context = canvas.getContext('2d')
      if (!context) throw Error('Could not create an image canvas.')
      context.scale(scale, scale)
      context.fillStyle = '#faf8ef'
      context.fillRect(0, 0, canvas.width / scale, canvas.height / scale)
      context.drawImage(image, padding, padding, width, height)
      const png = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'))
      if (!png) throw Error('PNG export failed.')
      imageUrl = URL.createObjectURL(png)
      const link = document.createElement('a')
      link.href = imageUrl
      link.download = `shared-availability-v${draft.version}.png`
      link.click()
      setTimeout(() => URL.revokeObjectURL(imageUrl), 30000)
    } catch (failure) {
      setWorkflowError(`Could not export the PNG: ${failure.message}`)
    } finally {
      URL.revokeObjectURL(sourceUrl)
    }
  }

  return <main className="work-mode">
    <h1>Work</h1>
    {children}
    <section aria-labelledby="requirement-heading">
      <h2 id="requirement-heading">Versioned requirement</h2>
      <label>Load a saved version
        <select value={draft.version} onChange={event => selectVersion(event.target.value)}>
          {versions.map(version =>
            <option key={version.version} value={version.version}>
              v{version.version} · minimum {version.minimumSharedSlots} shared slots
            </option>
          )}
        </select>
      </label>
      <p>Editing version {draft.version}. Saving creates a new immutable snapshot in this browser.</p>
      <label>Requirement
        <textarea value={draft.requirement} onChange={event => updateDraft('requirement', event.target.value)} />
      </label>
      <label>Minimum shared slots
        <select value={draft.minimumSharedSlots}
          onChange={event => updateDraft('minimumSharedSlots', Number(event.target.value))}>
          {[1, 2, 3, 4].map(value => <option key={value} value={value}>{value}</option>)}
        </select>
      </label>
      <div className="controls">
        <button type="button" onClick={regenerateArtifacts}>Regenerate artifacts from minimum</button>
        <button type="button" disabled={!artifactsSynced} onClick={saveVersion}>Save as new version</button>
      </div>
      {!artifactsSynced && <p role="status">The minimum changed. Regenerate artifacts before saving or testing.</p>}
      {notice && <p role="status">{notice}</p>}
    </section>

    <section aria-labelledby="algorithm-heading">
      <h2 id="algorithm-heading">Algorithm document</h2>
      <label htmlFor="work-algorithm">Editable algorithm</label>
      <textarea id="work-algorithm" value={draft.algorithm}
        onChange={event => updateDraft('algorithm', event.target.value)} />
    </section>

    <section aria-labelledby="diagram-heading">
      <h2 id="diagram-heading">Editable diagram</h2>
      <label htmlFor="work-diagram-source">Mermaid source</label>
      <textarea id="work-diagram-source" spellCheck="false" value={draft.diagram}
        onChange={event => updateDraft('diagram', event.target.value)} />
      {diagramError && <p role="alert">{diagramError}</p>}
      <div className="flowchart" ref={diagram} role="img"
        aria-label="Diagram generated from the editable Mermaid source." />
      <div className="controls export">
        <button type="button" disabled={!!diagramError} onClick={download}>Download PNG</button>
      </div>
    </section>

    <section aria-labelledby="schema-heading">
      <h2 id="schema-heading">Relational schema and acceptance test</h2>
      <p>
        The test creates a fresh in-memory SQLite database, applies this version's minimum, and checks its
        eligible candidates against the JavaScript rule.
      </p>
      <div className="controls">
        <button type="button" disabled={checking || !artifactsSynced} onClick={runAcceptanceTest}>
          {checking ? 'Running schema test…' : 'Run schema and acceptance test'}
        </button>
      </div>
      {acceptance && <>
        <p role="status">
          {acceptance.passed ? 'PASS' : 'FAIL'} · version {acceptance.requirement_version} · minimum{' '}
          {acceptance.minimum_shared_slots} · eligible: {acceptance.eligible_candidates.join(', ') || 'None'}
        </p>
        <p>JavaScript expected: {acceptance.expected_candidates.join(', ') || 'None'}</p>
        <pre>{acceptance.schema_sql}</pre>
        <details>
          <summary>Candidate overlap results</summary>
          <ul>{acceptance.candidates.map(candidate =>
            <li key={candidate.name}>{candidate.name}: {candidate.shared_slots} shared slots</li>
          )}</ul>
        </details>
      </>}
    </section>

    <section aria-labelledby="example-heading">
      <h2 id="example-heading">Try the requirement</h2>
      <p>Team availability: {teamSchedule.join(', ')}</p>
      <ul>{exampleCandidates.map(candidate =>
        <li key={candidate.name}>
          {candidate.name} shares {candidate.sharedSlots} of the team's slots ({candidate.overlap.join(', ')}).
        </li>
      )}</ul>
      <p aria-live="polite">
        Eligible candidates at minimum {draft.minimumSharedSlots}: {eligible.map(candidate => candidate.name).join(', ') || 'None'}
      </p>
    </section>
    {workflowError && <p role="alert">{workflowError}</p>}
  </main>
}
