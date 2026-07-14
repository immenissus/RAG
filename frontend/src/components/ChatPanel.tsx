import { useRef, useState } from 'react'
import { Source } from '../types'

interface Props {
  onSend: (query: string) => Promise<void>
  onSelectSource: (source: Source) => void
}

export default function ChatPanel({ onSend, onSelectSource }: Props) {
  const [input, setInput] = useState('')
  const [messages, setMessages] = useState<{ role: 'user' | 'assistant'; content: string; sources?: Source[] }[]>([])
  const [streaming, setStreaming] = useState(false)
  const [streamText, setStreamText] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  const handleSubmit = async () => {
    const q = input.trim()
    if (!q || streaming) return
    setInput('')
    setMessages((prev) => [...prev, { role: 'user', content: q }])
    setStreaming(true)
    setStreamText('')

    const form = new FormData()
    form.append('files', new Blob([]), '')

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: q }),
      })
      const reader = res.body!.getReader()
      const decoder = new TextDecoder()
      let full = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        const token = decoder.decode(value)
        full += token
        setStreamText(full)
      }
      const sourcesHeader = res.headers.get('X-Sources')
      const sources = sourcesHeader ? JSON.parse(sourcesHeader) : []
      setMessages((prev) => [...prev, { role: 'assistant', content: full, sources }])
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: 'Error: failed to get response' },
      ])
    } finally {
      setStreaming(false)
      setStreamText('')
    }
  }

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {messages.length === 0 && (
          <div className="flex items-center justify-center h-full text-gray-400">
            <p>Ask a question about your documents</p>
          </div>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`max-w-3xl ${msg.role === 'user' ? 'ml-auto' : ''}`}>
            <div
              className={`rounded-lg p-4 ${
                msg.role === 'user'
                  ? 'bg-blue-600 text-white ml-auto max-w-md'
                  : 'bg-gray-100 text-gray-800'
              }`}
            >
              <div className="whitespace-pre-wrap text-sm leading-relaxed">{msg.content}</div>
            </div>
            {msg.sources && msg.sources.length > 0 && (
              <div className="flex gap-1 mt-2 flex-wrap">
                {msg.sources.map((src, j) => (
                  <button
                    key={j}
                    onClick={() => onSelectSource(src)}
                    className="text-xs bg-gray-200 hover:bg-gray-300 rounded px-2 py-1"
                  >
                    [{j + 1}] {src.filename} p.{src.page}
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
        {streaming && streamText && (
          <div className="max-w-3xl">
            <div className="rounded-lg p-4 bg-gray-100 text-gray-800">
              <div className="whitespace-pre-wrap text-sm leading-relaxed">{streamText}</div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
      <div className="border-t border-gray-200 p-4">
        <div className="flex gap-2 max-w-3xl mx-auto">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && handleSubmit()}
            placeholder="Ask a question..."
            disabled={streaming}
            className="flex-1 border border-gray-300 rounded-lg px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50"
          />
          <button
            onClick={handleSubmit}
            disabled={streaming || !input.trim()}
            className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  )
}
