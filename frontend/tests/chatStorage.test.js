import assert from 'node:assert/strict'
import test from 'node:test'
import {CHAT_STORAGE_KEY, loadChatTurns, saveChatTurns} from '../src/chatStorage.js'

function memoryStorage(initial = {}) {
  const values = new Map(Object.entries(initial))
  return {
    getItem(key) {
      return values.has(key) ? values.get(key) : null
    },
    setItem(key, value) {
      values.set(key, String(value))
    },
  }
}

test('chat turns survive browser storage and invalid data falls back safely', () => {
  const storage = memoryStorage()
  const turns = [{question: 'What is a composite key?', provider: 'Ollama', repository: null}]

  saveChatTurns(storage, turns)
  assert.deepEqual(loadChatTurns(storage), turns)
  assert.ok(storage.getItem(CHAT_STORAGE_KEY))

  storage.setItem(CHAT_STORAGE_KEY, '{bad json')
  assert.deepEqual(loadChatTurns(storage), [])
})

test('chat storage keeps only the latest 100 turns', () => {
  const storage = memoryStorage()
  const turns = Array.from({length: 105}, (_, index) => ({question: String(index)}))

  saveChatTurns(storage, turns)
  const saved = loadChatTurns(storage)
  assert.equal(saved.length, 100)
  assert.equal(saved[0].question, '5')
  assert.equal(saved[99].question, '104')
})
