import { useEffect, useState } from 'react'
import ChatPanel from './components/ChatPanel'
import Sidebar from './components/Sidebar'
import SourcePanel from './components/SourcePanel'
import UploadPanel from './components/UploadPanel'
import { Document, Source } from './types'

export default function App() {
  const [documents, setDocuments] = useState<Document[]>([])
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [activeSource, setActiveSource] = useState<Source | null>(null)

  const fetchDocs = async () => {
    try {
      const res = await fetch('/api/documents')
      setDocuments(await res.json())
    } catch (e) {
      console.error(e)
    }
  }

  useEffect(() => {
    fetchDocs()
  }, [])

  const toggleDoc = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]
    )
  }

  return (
    <div className="h-screen flex">
      <Sidebar
        documents={documents}
        selectedIds={selectedIds}
        onToggle={toggleDoc}
        onRefresh={fetchDocs}
      />
      <div className="flex-1 flex flex-col h-full">
        <div className="p-4 border-b border-gray-200">
          <UploadPanel onUploaded={fetchDocs} />
        </div>
        <div className="flex-1 min-h-0">
          <ChatPanel onSend={async () => {}} onSelectSource={setActiveSource} />
        </div>
      </div>
      {activeSource && (
        <SourcePanel source={activeSource} onClose={() => setActiveSource(null)} />
      )}
    </div>
  )
}
