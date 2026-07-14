import { Source } from '../types'

interface Props {
  source: Source | null
  onClose: () => void
}

export default function SourcePanel({ source, onClose }: Props) {
  if (!source) return null

  return (
    <div className="w-80 border-l border-gray-200 bg-white flex flex-col h-full">
      <div className="p-4 border-b border-gray-200 flex justify-between items-center">
        <h3 className="text-sm font-semibold text-gray-700">Source</h3>
        <button onClick={onClose} className="text-gray-400 hover:text-gray-600">
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>
      <div className="p-4 flex-1 overflow-y-auto">
        <p className="text-xs text-gray-500 mb-1">
          {source.filename} — Page {source.page}
        </p>
        <p className="text-xs text-gray-400 mb-3">
          Relevance: {(source.score * 100).toFixed(1)}%
        </p>
        <p className="text-sm text-gray-800 leading-relaxed whitespace-pre-wrap">
          {source.chunk_text}
        </p>
      </div>
    </div>
  )
}
