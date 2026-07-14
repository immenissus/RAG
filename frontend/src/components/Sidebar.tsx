import { Document } from '../types'

interface Props {
  documents: Document[]
  selectedIds: string[]
  onToggle: (id: string) => void
  onRefresh: () => void
}

export default function Sidebar({ documents, selectedIds, onToggle, onRefresh }: Props) {
  return (
    <aside className="w-64 bg-gray-50 border-r border-gray-200 flex flex-col h-full">
      <div className="p-4 border-b border-gray-200">
        <h2 className="text-sm font-semibold text-gray-600 uppercase tracking-wide">Documents</h2>
        <button onClick={onRefresh} className="mt-2 text-xs text-blue-600 hover:underline">
          Refresh
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {documents.length === 0 && (
          <p className="text-sm text-gray-400 p-2">No documents uploaded</p>
        )}
        {documents.map((doc) => (
          <label
            key={doc.id}
            className="flex items-start gap-2 p-2 rounded hover:bg-gray-100 cursor-pointer"
          >
            <input
              type="checkbox"
              checked={selectedIds.includes(doc.id)}
              onChange={() => onToggle(doc.id)}
              className="mt-1"
            />
            <div className="min-w-0">
              <p className="text-sm font-medium text-gray-800 truncate">{doc.filename}</p>
              <p className="text-xs text-gray-400">{doc.status}</p>
            </div>
          </label>
        ))}
      </div>
    </aside>
  )
}
