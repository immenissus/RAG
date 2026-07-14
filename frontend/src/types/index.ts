export interface Document {
  id: string
  filename: string
  status: 'processing' | 'indexed' | 'failed'
  created_at: string
}

export interface Source {
  document_id: string
  filename: string
  page: number
  chunk_text: string
  score: number
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
}
