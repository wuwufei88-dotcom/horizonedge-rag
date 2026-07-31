import { useRef, useState, useMemo } from 'react';
import { useStore } from '@/hooks/store';
import { useDebugPanelToggle } from '@/animations/gsap';

export default function DebugPanel() {
  const debugOpen = useStore((s) => s.debugOpen);
  const debugChunks = useStore((s) => s.debugChunks);
  const showPrompt = useStore((s) => s.showPrompt);
  const setShowPrompt = useStore((s) => s.setShowPrompt);
  const conversations = useStore((s) => s.conversations);
  const currentConvId = useStore((s) => s.currentConvId);

  const panelRef = useRef<HTMLDivElement>(null);
  useDebugPanelToggle(panelRef, debugOpen);

  // Get citations and user question from the last assistant message
  const lastAssistantData = useMemo(() => {
    const conv = conversations.find((c) => c.id === currentConvId);
    if (!conv) return { citations: null, question: '' };
    const lastUser = [...conv.messages].reverse().find((m) => m.role === 'user');
    const lastAssistant = [...conv.messages].reverse().find((m) => m.role === 'assistant');
    return {
      citations: lastAssistant?.citations ?? [],
      question: lastUser?.content ?? '',
    };
  }, [conversations, currentConvId]);

  const { citations, question } = lastAssistantData;
  const safeCitations = citations ?? [];

  const promptPreview = safeCitations.length > 0
    ? `System: 你是一个企业知识库问答助手。请严格基于以下检索到的上下文回答问题...\n\n上下文：\n${safeCitations.map((c, i) => `[文档${i + 1}] 来源: ${c.source}\n${c.text.slice(0, 200)}...`).join('\n\n')}\n\nUser: ${question}`
    : '';

  return (
    <aside
      ref={panelRef}
      className="border-l border-twilight bg-eclipse/60 overflow-hidden"
      style={{ width: debugOpen ? 320 : 0, opacity: 0 }}
    >
      <div className="w-[320px] h-full flex flex-col">
        <div className="p-4 border-b border-twilight">
          <h3 className="font-display text-sm text-mist">检索调试</h3>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {/* Top chunks */}
          <section>
            <h4 className="text-xs text-stone font-semibold mb-2 uppercase tracking-wider">Top 检索结果</h4>
            {debugChunks.length === 0 && (
              <p className="text-xs text-stone/50">提问后显示检索中间结果</p>
            )}
            <div className="space-y-2">
              {debugChunks.slice(0, 5).map((chunk) => (
                <div key={chunk.rank} className="bg-twilight/30 rounded-lg p-3 text-xs">
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="font-mono text-dawn">#{chunk.rank}</span>
                    <div className="flex gap-2 text-[10px] font-mono text-stone/60">
                      <span title="Dense">D: {chunk.dense_score.toFixed(3)}</span>
                      <span title="Sparse">S: {chunk.sparse_score.toFixed(3)}</span>
                      <span title="RRF" className="text-dawn/70">R: {chunk.rrf_score.toFixed(3)}</span>
                    </div>
                  </div>
                  <p className="text-stone/80 leading-relaxed line-clamp-4 mb-1">{chunk.text}</p>
                  <p className="text-[10px] text-stone/50 truncate">{chunk.source}</p>
                </div>
              ))}
            </div>
          </section>

          {/* Prompt preview */}
          <section>
            <button
              onClick={() => setShowPrompt(!showPrompt)}
              className="flex items-center gap-1.5 text-xs text-stone hover:text-mist transition-colors w-full text-left"
            >
              <span className={`transform transition-transform ${showPrompt ? 'rotate-90' : ''}`}>▸</span>
              <h4 className="font-semibold uppercase tracking-wider">完整 Prompt</h4>
            </button>
            {showPrompt && (
              <pre className="mt-2 bg-twilight/40 rounded-lg p-3 text-[10px] font-mono text-stone/70 whitespace-pre-wrap break-all max-h-80 overflow-y-auto leading-relaxed">
                {promptPreview || '提问后显示完整 Prompt'}
              </pre>
            )}
          </section>

          {/* Citation details */}
          {safeCitations.length > 0 && (
            <section>
              <h4 className="text-xs text-stone font-semibold mb-2 uppercase tracking-wider">引用上下文</h4>
              <div className="space-y-2">
                {safeCitations.map((c, i) => (
                  <div key={i} className="bg-twilight/30 rounded-lg p-3 text-xs">
                    <div className="flex justify-between mb-1">
                      <span className="text-mist font-medium text-[11px]">文档 {i + 1}</span>
                      <span className="font-mono text-dawn text-[10px]">{(c.score * 100).toFixed(0)}%</span>
                    </div>
                    <p className="text-stone/70 leading-relaxed line-clamp-3">{c.text}</p>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      </div>
    </aside>
  );
}
