import type { FormEvent, KeyboardEvent } from 'react'
import { useMemo, useState } from 'react'
import './App.css'

type ChatMessage = {
  id: number
  role: 'assistant' | 'user'
  content: string
  status?: string
  toolsUsed?: string[]
}

type AgentResponse = {
  answer?: unknown
  status?: unknown
  tools_used?: unknown
  error?: unknown
}

const fallbackError = 'Unable to contact the advisor. Please try again.'
const initialAssistantMessage =
  'Hello! How can I help with your academic planning?'

function App() {
  const [studentId, setStudentId] = useState('1')
  const [draftMessage, setDraftMessage] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 1,
      role: 'assistant',
      content: initialAssistantMessage,
    },
  ])
  const [isSending, setIsSending] = useState(false)
  const [formError, setFormError] = useState('')

  const trimmedDraft = draftMessage.trim()
  const parsedStudentId = Number(studentId)
  const isStudentIdValid =
    Number.isInteger(parsedStudentId) && parsedStudentId > 0
  const isMessageEmpty = trimmedDraft.length === 0
  const nextMessageId = useMemo(
    () => Math.max(...messages.map((message) => message.id)) + 1,
    [messages],
  )

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!isStudentIdValid) {
      setFormError('Student ID must be a positive integer.')
      return
    }

    if (isMessageEmpty) {
      setFormError('Enter a message before sending.')
      return
    }

    setIsSending(true)
    setFormError('')

    try {
      const response = await fetch('/agent/query', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          student_id: parsedStudentId,
          message: trimmedDraft,
        }),
      })
      const responseBody = (await readJson(response)) as AgentResponse

      if (!response.ok) {
        throw new Error(readErrorMessage(responseBody))
      }

      setMessages((currentMessages) => [
        ...currentMessages,
        {
          id: nextMessageId,
          role: 'user',
          content: trimmedDraft,
        },
        {
          id: nextMessageId + 1,
          role: 'assistant',
          content:
            typeof responseBody.answer === 'string'
              ? responseBody.answer
              : fallbackError,
          status:
            typeof responseBody.status === 'string'
              ? responseBody.status
              : undefined,
          toolsUsed: normalizeToolsUsed(responseBody.tools_used),
        },
      ])
      setDraftMessage('')
    } catch (error) {
      setFormError(error instanceof Error ? error.message : fallbackError)
    } finally {
      setIsSending(false)
    }
  }

  function handleTextareaKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }

  return (
    <main className="app-shell">
      <section className="chat-panel" aria-labelledby="page-title">
        <header className="chat-header">
          <h1 id="page-title">Smart University Advisor</h1>
          <p>
            Ask questions about courses, semester planning, recommendations, and
            academic risk.
          </p>
        </header>

        <form className="chat-form" onSubmit={handleSubmit}>
          <div className="student-field">
            <label htmlFor="student-id">Student ID</label>
            <input
              id="student-id"
              name="student-id"
              type="number"
              inputMode="numeric"
              min="1"
              step="1"
              value={studentId}
              onChange={(event) => setStudentId(event.target.value)}
              aria-describedby={
                isStudentIdValid ? undefined : 'student-id-error'
              }
            />
            {!isStudentIdValid && (
              <p className="field-error" id="student-id-error">
                Student ID must be a positive integer.
              </p>
            )}
          </div>

          <section
            className="conversation"
            aria-label="Conversation with advisor"
          >
            {messages.map((message) => (
              <article
                className={`message message-${message.role}`}
                key={message.id}
              >
                <p className="message-label">
                  {message.role === 'assistant' ? 'Advisor' : 'You'}
                </p>
                <p className="message-content">{message.content}</p>
                {message.status && (
                  <p className="message-status">Status: {message.status}</p>
                )}
                {message.toolsUsed && message.toolsUsed.length > 0 && (
                  <div className="tools-used">
                    <p>Tools used</p>
                    <ul>
                      {message.toolsUsed.map((toolName) => (
                        <li key={toolName}>{toolName}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </article>
            ))}
          </section>

          <div className="message-field">
            <label htmlFor="message">Message</label>
            <textarea
              id="message"
              name="message"
              rows={4}
              value={draftMessage}
              onChange={(event) => setDraftMessage(event.target.value)}
              onKeyDown={handleTextareaKeyDown}
              placeholder="Build me a light semester plan"
            />
          </div>

          {formError && (
            <p className="form-error" role="alert">
              {formError}
            </p>
          )}

          <div className="actions">
            <button
              type="submit"
              disabled={isSending || isMessageEmpty || !isStudentIdValid}
            >
              {isSending ? 'Sending...' : 'Send'}
            </button>
          </div>
        </form>
      </section>
    </main>
  )
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json()
  } catch {
    return {}
  }
}

function readErrorMessage(responseBody: AgentResponse): string {
  return typeof responseBody.error === 'string' ? responseBody.error : fallbackError
}

function normalizeToolsUsed(toolsUsed: unknown): string[] | undefined {
  if (!Array.isArray(toolsUsed)) {
    return undefined
  }

  return toolsUsed.filter((toolName) => typeof toolName === 'string')
}

export default App
