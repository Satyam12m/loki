import assert from 'node:assert/strict'
import test from 'node:test'
import {eligibleCandidates, sharedSlots} from '../src/availability.js'

test('only distinct slots on both schedules count toward the minimum', () => {
  const team = ['Mon 10:00', 'Tue 14:00', 'Mon 10:00']
  const overlap = sharedSlots(team, ['Mon 10:00', 'Mon 10:00', 'Tue 10:00'])
  assert.deepEqual(overlap, ['Mon 10:00'])
  assert.deepEqual(sharedSlots(team, ['Wed 09:00']), [])
})

test('raising the shared-slot minimum keeps candidates at the new boundary', () => {
  const candidates = [1, 2, 3].map(sharedSlots => ({sharedSlots}))
  assert.deepEqual(eligibleCandidates(candidates, 2), candidates.slice(1))
  assert.deepEqual(eligibleCandidates(candidates, 3), candidates.slice(2))
  assert.deepEqual(eligibleCandidates(candidates, 4), [])
})
