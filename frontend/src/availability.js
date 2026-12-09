export function sharedSlots(teamSchedule, candidateSchedule) {
  const available = new Set(candidateSchedule)
  return [...new Set(teamSchedule)].filter(slot => available.has(slot))
}

export function eligibleCandidates(candidates, minimum) {
  return candidates.filter(candidate => candidate.sharedSlots >= minimum)
}
