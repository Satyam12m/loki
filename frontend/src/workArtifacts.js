export function createRequirementVersion(minimumSharedSlots, version = 1) {
  return {
    id: 'shared-availability',
    version,
    title: 'Shared availability minimum',
    minimumSharedSlots,
    requirement: '',
    algorithm: '',
    diagram: '',
  }
}

export function syncRuleArtifacts(draft) {
  const minimum = draft.minimumSharedSlots
  return {
    ...draft,
    requirement: `A candidate is eligible only when they share at least ${minimum} distinct availability slots with the team.`,
    algorithm: `For each candidate:\n  shared_slots = distinct(team_slots ∩ candidate_slots)\n  if count(shared_slots) >= ${minimum}:\n    include candidate\n  else:\n    exclude candidate`,
    diagram: `flowchart TD\n  count["Count distinct shared slots"] --> decision{"At least ${minimum}?"}\n  decision -->|Yes| keep["Keep candidate"]\n  decision -->|No| exclude["Exclude candidate"]`,
  }
}

export function createNextRequirementVersion(draft, versions) {
  const version = Math.max(0, ...versions.map(item => item.version)) + 1
  return {...draft, version, savedAt: new Date().toISOString()}
}

export function isRequirementVersion(value) {
  return value !== null
    && typeof value === 'object'
    && value.id === 'shared-availability'
    && Number.isInteger(value.version)
    && value.version > 0
    && Number.isInteger(value.minimumSharedSlots)
    && value.minimumSharedSlots >= 1
    && value.minimumSharedSlots <= 4
    && ['title', 'requirement', 'algorithm', 'diagram'].every(key => typeof value[key] === 'string')
}
