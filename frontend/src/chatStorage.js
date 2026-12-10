export const CHAT_STORAGE_KEY = 'loki.chat.turns'

export function loadChatTurns(storage) {
  try {
    const saved = JSON.parse(storage.getItem(CHAT_STORAGE_KEY) || '[]')
    return Array.isArray(saved) ? saved : []
  } catch {
    return []
  }
}

export function saveChatTurns(storage, turns) {
  try {
    storage.setItem(CHAT_STORAGE_KEY, JSON.stringify(turns.slice(-100)))
  } catch {
    // Chat remains usable when browser storage is unavailable or full.
  }
}
