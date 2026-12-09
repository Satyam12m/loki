import assert from 'node:assert/strict'
import test from 'node:test'
import {
  createNextRequirementVersion,
  createRequirementVersion,
  isRequirementVersion,
  syncRuleArtifacts,
} from '../src/workArtifacts.js'

test('changing the threshold updates requirement, algorithm, and diagram artifacts', () => {
  const draft = syncRuleArtifacts(createRequirementVersion(3))

  assert.match(draft.requirement, /at least 3 distinct/)
  assert.match(draft.algorithm, /count\(shared_slots\) >= 3/)
  assert.match(draft.diagram, /At least 3\?/)
  assert.equal(isRequirementVersion(draft), true)
})

test('saved requirement versions increment without mutating earlier snapshots', () => {
  const first = syncRuleArtifacts(createRequirementVersion(2))
  const changed = syncRuleArtifacts({...first, minimumSharedSlots: 3})
  const second = createNextRequirementVersion(changed, [first])

  assert.equal(second.version, 2)
  assert.equal(second.minimumSharedSlots, 3)
  assert.equal(first.version, 1)
  assert.equal(first.minimumSharedSlots, 2)
  assert.equal(isRequirementVersion({...second, version: 0}), false)
})
