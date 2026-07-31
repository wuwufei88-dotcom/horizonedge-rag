import { useRef, useState, useCallback } from 'react';
import { useStore } from '@/hooks/store';
import { useDocuments } from '@/hooks/useApi';
import { useUploadProgress, hoverScale } from '@/animations/gsap';

function formatSize(bytes: number): string {
  if (bytes === 0) return '—';
  if (bytes < 1024) return `${bytes}B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)}KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)}MB`;
}

export default function DocSidebar() {
  const { documents, fetchDocuments, uploadDocument, deleteDocument } = useDocuments();
  const openCitation = useStore((s) => s.openCitation);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const barRef = useRef<HTMLDivElement>(null);
  const checkRef = useRef<HTMLDivElement>(null);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadComplete, setUploadComplete] = useState(false);
  const [uploading, setUploading] = useState(false);

  useUploadProgress(barRef, checkRef, uploadProgress, uploadComplete);

  // Load docs on mount
  useState(() => { fetchDocuments(); });

  const handleUpload = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadProgress(0);
    setUploadComplete(false);
    try {
      await uploadDocument(file, setUploadProgress);
      setUploadComplete(true);
      setTimeout(() => {
        setUploadProgress(0);
        setUploadComplete(false);
        setUploading(false);
        fetchDocuments();
      }, 1500);
    } catch {
      setUploading(false);
    }
  }, [uploadDocument, fetchDocuments]);

  const handleDrop = useCallback(async (e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (!file) return;
    setUploading(true);
    setUploadProgress(0);
    try {
      await uploadDocument(file, setUploadProgress);
      setUploadComplete(true);
      setTimeout(() => { setUploading(false); fetchDocuments(); }, 1500);
    } catch { setUploading(false); }
  }, [uploadDocument, fetchDocuments]);

  return (
    <aside className="sidebar-left w-[240px] shrink-0 border-r border-twilight bg-eclipse/40 flex flex-col h-full">
      {/* Upload */}
      <div className="p-4 border-b border-twilight">
        <h3 className="text-xs text-stone font-semibold uppercase tracking-wider mb-3">知识库文档</h3>
        <div
          onDrop={handleDrop}
          onDragOver={(e) => e.preventDefault()}
          className="border border-dashed border-twilight rounded-lg p-3 text-center cursor-pointer hover:border-dawn/30 transition-colors mb-2"
          onClick={() => fileInputRef.current?.click()}
        >
          <input ref={fileInputRef} type="file" className="hidden" accept=".pdf,.docx,.txt,.md,.json" onChange={handleUpload} />
          {uploading ? (
            <div className="space-y-2">
              <div className="h-1 bg-twilight rounded-full overflow-hidden">
                <div ref={barRef} className="h-full bg-dawn rounded-full" style={{ width: '0%' }} />
              </div>
              <div ref={checkRef} className="text-dawn text-lg opacity-0 scale-0">✓</div>
              <span className="text-xs text-stone">{uploadProgress}%</span>
            </div>
          ) : (
            <span className="text-xs text-stone">拖拽上传 / 点击选择<br />PDF · DOCX · TXT · MD</span>
          )}
        </div>
        <button
          onClick={async () => {
            if (!window.confirm('确定要全量重新索引吗？\n\n此操作将：\n  - 清空 Milvus 中全部现有向量\n  - 重新解析所有文档\n  - 重新分块和向量化\n\n预计耗时 15-20 分钟，期间可正常使用。')) return;
            try {
              await fetch('/api/ingest', { method: 'POST' });
              fetchDocuments();
            } catch { /* offline */ }
          }}
          className="w-full text-[10px] text-stone/50 hover:text-stone/70 transition-colors py-1"
        >
          全量重新索引
        </button>
      </div>

      {/* Knowledge base switcher */}
      <div className="px-4 py-2 border-b border-twilight">
        <select className="w-full bg-twilight/30 text-xs text-mist rounded-lg px-2 py-1.5 border border-twilight/50 outline-none">
          <option>主知识库 (knowledge_rag)</option>
          <option disabled>产品知识库 (即将上线)</option>
          <option disabled>HR知识库 (即将上线)</option>
        </select>
      </div>

      {/* Document list */}
      <div className="flex-1 overflow-y-auto p-3 space-y-1">
        {documents.length === 0 && (
          <p className="text-xs text-stone/50 text-center py-8">
            点击上方区域上传文档<br />或拖拽文件到此处
          </p>
        )}
        {documents.map((doc) => (
          <div
            key={doc.name}
            onClick={async () => {
              try {
                const res = await fetch(`/api/documents/${encodeURIComponent(doc.name)}/content`);
                const data = await res.json();
                openCitation({ source: doc.name, text: data.content, score: 0 });
              } catch { /* offline */ }
            }}
            className="flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-twilight/30 transition-colors group cursor-pointer"
            {...hoverScale}
          >
            <span className="text-xs flex-1 truncate text-stone group-hover:text-mist transition-colors">{doc.name}</span>
            <span className="text-[10px] text-stone/50 font-mono shrink-0">{formatSize(doc.size)}</span>
            <button
              onClick={(e) => {
                e.stopPropagation();
                if (window.confirm(`确定删除「${doc.name}」？\n\n此操作将同时删除：\n  - 磁盘上的原始文件\n  - Milvus 中的全部向量数据\n\n删除后不可恢复。`)) {
                  deleteDocument(doc.name);
                }
              }}
              className="text-stone/30 hover:text-red-400 text-xs opacity-0 group-hover:opacity-100 transition-all shrink-0"
              title="删除"
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </aside>
  );
}
