import { createContext } from 'react'

export type ChatMessage = {
  id: number
  role: 'assistant' | 'user'
  content: string
  status?: string
  toolsUsed?: string[]
}

export type ChatState = {
  messages: ChatMessage[]
  appendExchange: (
    userContent: string,
    assistantMessage: Omit<ChatMessage, 'id' | 'role'>,
  ) => void
}

export const initialMessages: ChatMessage[] = [
  {
    id: 1,
    role: 'assistant',
    content: 'Hello! How can I help with your academic planning?',
  },
]

export const ChatContextInstance = createContext<ChatState | null>(null)
