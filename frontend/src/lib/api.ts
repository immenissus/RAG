const BASE = '/api'

export async function uploadDocuments(files: File[]): Promise<{ id: string; filename: string }[]> {
  const form = new FormData()
  files.forEach((f) => form.append('files', f))
  const res = await fetch(`${BASE}/documents/upload`, { method: 'POST', body: form })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function listDocuments() {
  const res = await fetch(`${BASE}/documents`)
  return res.json()
}

export async function deleteDocument(id: string) {
  const res = await fetch(`${BASE}/documents/${id}`, { method: 'DELETE' })
  return res.json()
}

export async function chatStream(
  query: string,
  conversationId: string | null,
  documentIds: string[],
  onToken: (token: string) => void,
  onDone: (sources: string | null) => void
): Promise<string> {
  const res = await fetch(`${BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, conversation_id: conversationId, document_ids: documentIds }),
  })
  if (!res.ok) throw new Error(await res.text())

  const sourcesHeader = res.headers.get('X-Sources')
  const reader = res.body!.getReader()
  const decoder = new TextDecoder()
  let full = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    const text = decoder.decode(value)
    full += text
    onToken(text)
  }

  onDone(sourcesHeader)
  return full
}
