import { useEffect, useMemo } from 'react';
import { useStore } from '@/hooks/store';
import { useSystemStatus } from '@/hooks/useApi';

function Dot({ ok, label }: { ok: boolean; label: string }) {
  return (
    <div className="flex items-center gap-2 text-xs text-stone">
      <span className={`status-dot w-2 h-2 rounded-full ${ok ? 'bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.5)]' : 'bg-red-400 shadow-[0_0_6px_rgba(248,113,113,0.5)]'}`} />
      {label}
    </div>
  );
}

export default function StatusBar() {
  const { status, fetchStatus } = useSystemStatus();
  const totalTokens = useStore((s) => s.totalTokens);
  const debugOpen = useStore((s) => s.debugOpen);
  const toggleDebug = useStore((s) => s.toggleDebug);
  const conversations = useStore((s) => s.conversations);
  const currentConvId = useStore((s) => s.currentConvId);

  // Get timings from the last assistant message in current conversation
  const lastTimings = useMemo(() => {
    const conv = conversations.find((c) => c.id === currentConvId);
    if (!conv) return null;
    const lastAssistant = [...conv.messages].reverse().find((m) => m.role === 'assistant' && m.timings);
    return lastAssistant?.timings ?? null;
  }, [conversations, currentConvId]);

  useEffect(() => {
    fetchStatus();
    const id = setInterval(fetchStatus, 30000);
    return () => clearInterval(id);
  }, [fetchStatus]);

  return (
    <header className="h-11 border-b border-twilight bg-eclipse/60 backdrop-blur-sm flex items-center justify-between px-5 shrink-0 z-20">
      <div className="flex items-center gap-1.5">
        <span className="text-dawn text-lg leading-none mr-1">⬡</span>
        <h1 className="app-title font-display text-mist text-sm tracking-wide">
          晖境科技 <span className="text-stone font-body font-light mx-0.5">·</span> 企业知识库 RAG
        </h1>
      </div>

      <div className="flex items-center gap-5">
        <Dot ok={status?.milvus_connected ?? false} label="Milvus" />
        <Dot ok={status?.llm_available ?? false} label="LLM API" />

        {totalTokens > 0 && (
          <span className="text-xs text-stone font-mono tabular-nums">
            Tokens: {totalTokens.toLocaleString()}
          </span>
        )}

        {lastTimings && lastTimings.total > 0 && (
          <span className="text-xs text-stone font-mono tabular-nums">
            检索 {Math.round(lastTimings.retrieval)}ms · 生成 {Math.round(lastTimings.generation)}ms
          </span>
        )}

        <button
          onClick={toggleDebug}
          className={`btn-ghost text-xs ${debugOpen ? 'text-dawn bg-dawn/10' : ''}`}
        >
          {debugOpen ? '关闭调试' : '调试面板'}
        </button>
      </div>
    </header>
  );
}
