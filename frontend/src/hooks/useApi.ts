import { useCallback, useRef } from 'react';
import { useStore } from './store';
import type { DocumentInfo, SystemStatus, StreamEvent } from '@/types';

const BASE = '/api';

// ------------------------------------------------------------------
// Streaming query
// ------------------------------------------------------------------
export function useQuery() {
  const store = useStore();
  const abortRef = useRef<AbortController | null>(null);

  const ask = useCallback(async (question: string, useReranker = true) => {
    store.addUserMessage(question);
    const assistantId = store.startAssistantMessage();
    store.setStreaming(true);

    // Collect previous user questions — use getState() for fresh state
    const state = useStore.getState();
    const currentConv = state.conversations.find((c) => c.id === state.currentConvId);
    const history = (currentConv?.messages ?? [])
      .filter((m) => m.role === 'user')
      .slice(0, -1)  // exclude the current question just added
      .map((m) => m.content);
    // Previous assistant answers — generation needs them for follow-ups like "还有呢？"
    const historyAnswers = (currentConv?.messages ?? [])
      .filter((m) => m.role === 'assistant')
      .slice(0, -1)  // exclude the just-started empty assistant message
      .map((m) => m.content);

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const res = await fetch(`${BASE}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, use_reranker: useReranker, history, history_answers: historyAnswers }),
        signal: controller.signal,
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const reader = res.body?.getReader();
      if (!reader) throw new Error('No response body');

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (!line.startsWith('data: ') || line === 'data: [DONE]') continue;
          try {
            const event = JSON.parse(line.slice(6));
            if (event.type === 'token') {
              store.appendToAssistant(assistantId, event.content as string);
            } else if (event.type === 'notice') {
              // Backend notices (e.g. empty-response retry) — show inline so the
              // user knows what's happening instead of staring at a blank bubble
              store.appendToAssistant(assistantId, `\n\n> ${event.content}`);
            } else if (event.type === 'metadata') {
              const meta = event as any;
              store.finishAssistant(
                assistantId,
                meta.contexts || [],
                meta.sources || [],
                meta.timings || { retrieval: 0, rerank: 0, generation: 0, total: 0 },
              );
              store.setTotalTokens(meta.tokens || 0);
            }
          } catch { /* partial JSON */ }
        }
      }
    } catch (err: any) {
      if (err.name !== 'AbortError') {
        store.appendToAssistant(assistantId, `\n\n> ❌ 请求失败: ${err.message}`);
      }
    } finally {
      store.setStreaming(false);
    }
  }, [store]);

  const abort = useCallback(() => abortRef.current?.abort(), []);

  return { ask, abort, isStreaming: store.isStreaming };
}

// ------------------------------------------------------------------
// Document management
// ------------------------------------------------------------------
export function useDocuments() {
  const setDocuments = useStore((s) => s.setDocuments);

  const fetchDocuments = useCallback(async () => {
    try {
      const res = await fetch(`${BASE}/documents`);
      const data = await res.json();
      setDocuments(data.documents || []);
    } catch { /* offline */ }
  }, [setDocuments]);

  const uploadDocument = useCallback(async (file: File, onProgress?: (pct: number) => void) => {
    const form = new FormData();
    form.append('file', file);
    const xhr = new XMLHttpRequest();
    return new Promise((resolve, reject) => {
      xhr.upload.addEventListener('progress', (e) => {
        if (e.lengthComputable) onProgress?.(Math.round((e.loaded / e.total) * 100));
      });
      xhr.addEventListener('load', () => {
        if (xhr.status >= 200 && xhr.status < 300) resolve(JSON.parse(xhr.responseText));
        else reject(new Error(`Upload failed: ${xhr.status}`));
      });
      xhr.addEventListener('error', () => reject(new Error('Upload failed')));
      xhr.open('POST', `${BASE}/documents/upload`);
      xhr.send(form);
    });
  }, []);

  const deleteDocument = useCallback(async (filename: string) => {
    await fetch(`${BASE}/documents/${encodeURIComponent(filename)}`, { method: 'DELETE' });
    await fetchDocuments();
  }, [fetchDocuments]);

  return { documents: useStore((s) => s.documents), fetchDocuments, uploadDocument, deleteDocument };
}

// ------------------------------------------------------------------
// Debug
// ------------------------------------------------------------------
export function useDebug() {
  const setDebugChunks = useStore((s) => s.setDebugChunks);

  const fetchDebug = useCallback(async (question: string) => {
    try {
      const res = await fetch(`${BASE}/debug/retrieval`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();
      setDebugChunks(data.chunks || []);
    } catch { /* offline */ }
  }, [setDebugChunks]);

  return { debugChunks: useStore((s) => s.debugChunks), fetchDebug };
}

// ------------------------------------------------------------------
// System status
// ------------------------------------------------------------------
export function useSystemStatus() {
  const setStatus = useStore((s) => s.setStatus);
  const status = useStore((s) => s.status);

  const fetchStatus = useCallback(async () => {
    try {
      const res = await fetch(`${BASE}/system/status`);
      const data: SystemStatus = await res.json();
      setStatus(data);
    } catch { /* offline */ }
  }, [setStatus]);

  return { status, fetchStatus };
}
