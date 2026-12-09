import React, {useEffect, useRef, useState} from 'react'
import mermaid from 'mermaid'
import {eligibleCandidates, sharedSlots} from './availability.js'

const teamSchedule = ['Mon 10:00', 'Tue 14:00', 'Thu 11:00']
const exampleCandidates = [
  {name: 'Asha', schedule: ['Mon 10:00', 'Wed 09:00']},
  {name: 'Ravi', schedule: ['Tue 14:00', 'Thu 11:00']},
  {name: 'Mira', schedule: ['Mon 10:00', 'Tue 14:00', 'Thu 11:00']},
].map(candidate => {
  const overlap = sharedSlots(teamSchedule, candidate.schedule)
  return {...candidate, overlap, sharedSlots: overlap.length}
})

const availability = `flowchart TD
  count["Count shared availability slots"] --> check{"Enough shared availability?"}
  check -->|Yes| keep["Keep candidate"]
  check -->|No| exclude["Exclude candidate"]`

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

export default function Work({children, minimum, setMinimum, reviewed, setReviewed}) {
  const eligible = eligibleCandidates(exampleCandidates, minimum)
  const excluded = exampleCandidates.filter(candidate => !eligible.includes(candidate))
  const diagram = useRef(null)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    mermaid.render('availability-chart', availability).then(({svg}) => {
      if (!active) return
      diagram.current.innerHTML = svg
      setReady(true)
    }).catch(() => { if (active) setError('Could not render the flowchart.') })
    return () => { active = false }
  }, [])

  async function download() {
    setError('')
    const svg = diagram.current.querySelector('svg').cloneNode(true)
    const {width, height} = svg.viewBox.baseVal
    svg.setAttribute('width', width)
    svg.setAttribute('height', height)
    const source = new XMLSerializer().serializeToString(svg)
    const url = URL.createObjectURL(new Blob([source], {type:'image/svg+xml;charset=utf-8'}))
    try {
      const image = new Image()
      image.src = url
      await image.decode()
      const canvas = document.createElement('canvas')
      const scale = 3, padding = 24
      canvas.width = Math.ceil((width + 2 * padding) * scale)
      canvas.height = Math.ceil((height + 2 * padding) * scale)
      const ctx = canvas.getContext('2d')
      ctx.scale(scale, scale)
      ctx.fillStyle = '#faf8ef'
      ctx.fillRect(0, 0, canvas.width / scale, canvas.height / scale)
      ctx.drawImage(image, padding, padding, width, height)
      const png = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'))
      if (!png) throw Error('PNG export failed')
      const link = document.createElement('a')
      link.href = URL.createObjectURL(png)
      link.download = 'shared-availability.png'
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 30000)
    } catch {
      setError('Could not export the PNG. Try downloading it again.')
    } finally {
      URL.revokeObjectURL(url)
    }
  }

  return <main>
    <h1>Work</h1>
    {children}
    <h2>Shared availability</h2>
    <p>Keep a candidate when the number of shared slots meets the required minimum.</p>
    <div className="flowchart" ref={diagram} role="img" aria-label="Enough shared availability? Yes: keep candidate. No: exclude candidate." />
    <div className="controls export"><button disabled={!ready} onClick={download}>Download PNG</button></div>
    {error && <p role="alert">{error}</p>}
    <section aria-labelledby="example-heading">
      <h2 id="example-heading">Try the requirement</h2>
      <p>Team availability: {teamSchedule.join(', ')}</p>
      <ul>{exampleCandidates.map(candidate =>
        <li key={candidate.name}>{candidate.name} shares {candidate.sharedSlots} of the team's slots ({candidate.overlap.join(', ')}).</li>
      )}</ul>
      <label>Minimum shared slots
        <select value={minimum} onChange={event => {
          setMinimum(Number(event.target.value))
          setReviewed(false)
        }}>
          {[1, 2, 3, 4].map(value => <option key={value}>{value}</option>)}
        </select>
      </label>
      <p aria-live="polite">Eligible candidates: {eligible.map(candidate => candidate.name).join(', ') || 'None'}</p>
      <div className="minutes-review">
        <h3>Miss Minutes · Requirement review</h3>
        <div className="controls"><button onClick={() => setReviewed(true)}>Review this minimum</button></div>
        <div role="status">{reviewed && <ul>
          {excluded.map(candidate => {
            const shortfall = minimum - candidate.sharedSlots
            return <li key={candidate.name}>{candidate.name} needs {shortfall} more shared {shortfall === 1 ? 'slot' : 'slots'} to qualify.</li>
          })}
          {excluded.length === 0 && <li>Every candidate meets the minimum of {minimum}.</li>}
        </ul>}</div>
      </div>
    </section>
  </main>
}
