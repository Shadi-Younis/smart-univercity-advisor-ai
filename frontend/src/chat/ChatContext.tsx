import {
  useEffect,
  useMemo,
  useState,
} from 'react'
import type { ReactNode } from 'react'
import { useAuth } from '../auth/AuthContext'
import {
  ChatContextInstance,
  initialMessages,
} from './chatState'
import type { ChatMessage, ChatState } from './chatState'

export function ChatProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated } = useAuth()
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages)

  useEffect(() => {
    if (!isAuthenticated) {
      setMessages(initialMessages)
    }
  }, [isAuthenticated])

  const value = useMemo<ChatState>(
    () => ({
      messages,
      appendExchange: (userContent, assistantMessage) => {
        setMessages((currentMessages) => {
          const nextId =
            currentMessages.reduce(
              (largestId, message) => Math.max(largestId, message.id),
              0,
            ) + 1
          return [
            ...currentMessages,
            { id: nextId, role: 'user', content: userContent },
            {
              id: nextId + 1,
              role: 'assistant',
              ...assistantMessage,
            },
          ]
        })
      },
    }),
    [messages],
  )

  return (
    <ChatContextInstance.Provider value={value}>
      {children}
    </ChatContextInstance.Provider>
  )
}
