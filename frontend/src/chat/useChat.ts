import { useContext } from 'react'
import { ChatContextInstance } from './chatState'
import type { ChatState } from './chatState'

export function useChat(): ChatState {
  const context = useContext(ChatContextInstance)
  if (!context) {
    throw new Error('useChat must be used within a ChatProvider')
  }
  return context
}
