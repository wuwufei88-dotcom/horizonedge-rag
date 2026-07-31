import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { DocumentInfo, SystemStatus, Citation } from '@/types';

// ------------------------------------------------------------------
// Types
// ------------------------------------------------------------------
export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  sources?: string[];
  timings?: { retrieval: number; rerank: number; generation: number; total: number };
}

export interface Conversation {
  id: string;
  title: string;
  createdAt: number;
  messages: ChatMessage[];
}

function uid(): string {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
}

/** Keep localStorage from growing forever: drop the oldest conversations. */
const MAX_CONVERSATIONS = 50;

// ------------------------------------------------------------------
// Store
// ------------------------------------------------------------------
interface AppState {
  // Conversations (persisted to localStorage)
  conversations: Conversation[];
  currentConvId: string;

  // Current streaming state
  isStreaming: boolean;
  totalTokens: number;

  // UI state
  citationOpen: boolean;
  selectedCitation: Citation | null;

  // Data
  documents: DocumentInfo[];
  status: SystemStatus | null;
  quickAsks: string[];

  // Actions — conversation
  newConversation: () => void;
  switchConversation: (id: string) => void;
  deleteConversation: (id: string) => void;
  addUserMessage: (content: string) => void;
  startAssistantMessage: () => string; // returns message id
  appendToAssistant: (msgId: string, token: string) => void;
  finishAssistant: (msgId: string, citations: Citation[], sources: string[], timings: { retrieval: number; rerank: number; generation: number; total: number }) => void;

  // Actions — streaming
  setStreaming: (v: boolean) => void;
  setTotalTokens: (n: number) => void;

  // Actions — UI
  openCitation: (c: Citation) => void;
  closeCitation: () => void;

  // Actions — data
  setDocuments: (d: DocumentInfo[]) => void;
  setStatus: (s: SystemStatus) => void;
}

// Current conversation helpers
function updateCurrentConv(state: AppState, fn: (conv: Conversation) => Conversation): Conversation[] {
  return state.conversations.map((c) => (c.id === state.currentConvId ? fn(c) : c));
}

function ensureConversation(state: AppState): AppState {
  if (state.conversations.find((c) => c.id === state.currentConvId)) return state;
  const id = uid();
  return {
    ...state,
    conversations: [
      { id, title: '新对话', createdAt: Date.now(), messages: [] },
      ...state.conversations,
    ],
    currentConvId: id,
  };
}

export const useStore = create<AppState>()(
  persist(
    (set) => {
      const initialId = uid();
      const initialConv: Conversation = { id: initialId, title: '新对话', createdAt: Date.now(), messages: [] };

      return {
        conversations: [initialConv],
        currentConvId: initialId,

        isStreaming: false,
        totalTokens: 0,

        citationOpen: false,
        selectedCitation: null,

        documents: [],
        status: null,
        quickAsks: [
          '2024年公司营收目标是多少？',
          '2025年公司营收是多少？',
          '2024年净利润是多少？',
          '2025年智能手机收入是多少？',
          'D轮融资什么时候完成的？融资金额是多少？',
          '公司计划什么时候IPO？目标估值多少？',
          '公司高管有谁？',
          '公司的主要竞争对手是谁？',
          '东南亚市场策略是什么？',
          '公司员工福利有哪些？',
          'NAND Flash价格上涨对公司有什么影响？',
          '2026年产品规划有哪些？',
        ],

        // ------------------------------------------------------------
        newConversation: () => {
          const id = uid();
          set((s) => ({
            conversations: [
              { id, title: '新对话', createdAt: Date.now(), messages: [] },
              ...s.conversations,
            ].slice(0, MAX_CONVERSATIONS),
            currentConvId: id,
          }));
        },

        switchConversation: (id) => set({ currentConvId: id }),

        deleteConversation: (id) =>
          set((s) => {
            const filtered = s.conversations.filter((c) => c.id !== id);
            if (filtered.length === 0) {
              const newConv: Conversation = { id: uid(), title: '新对话', createdAt: Date.now(), messages: [] };
              return { conversations: [newConv], currentConvId: newConv.id };
            }
            return {
              conversations: filtered,
              currentConvId: s.currentConvId === id ? filtered[0].id : s.currentConvId,
            };
          }),

        addUserMessage: (content) =>
          set((s) => {
            const ss = ensureConversation(s);
            const msg: ChatMessage = { id: uid(), role: 'user', content };
            const updated = updateCurrentConv(ss, (c) => {
              const title = c.messages.length === 0 ? (content.length > 30 ? content.slice(0, 30) + '...' : content) : c.title;
              return { ...c, title, messages: [...c.messages, msg] };
            });
            return { conversations: updated.slice(0, MAX_CONVERSATIONS) };
          }),

        startAssistantMessage: () => {
          const msgId = uid();
          set((s) => {
            const ss = ensureConversation(s);
            const msg: ChatMessage = { id: msgId, role: 'assistant', content: '' };
            return { conversations: updateCurrentConv(ss, (c) => ({ ...c, messages: [...c.messages, msg] })) };
          });
          return msgId;
        },

        appendToAssistant: (msgId, token) =>
          set((s) => ({
            conversations: updateCurrentConv(s, (c) => ({
              ...c,
              messages: c.messages.map((m) => (m.id === msgId ? { ...m, content: m.content + token } : m)),
            })),
          })),

        finishAssistant: (msgId, citations, sources, timings) =>
          set((s) => ({
            conversations: updateCurrentConv(s, (c) => ({
              ...c,
              messages: c.messages.map((m) =>
                m.id === msgId ? { ...m, citations, sources, timings } : m,
              ),
            })),
          })),

        // ------------------------------------------------------------
        setStreaming: (v) => set({ isStreaming: v }),
        setTotalTokens: (n) => set({ totalTokens: n }),
        openCitation: (c) => set({ citationOpen: true, selectedCitation: c }),
        closeCitation: () => set({ citationOpen: false, selectedCitation: null }),
        setDocuments: (d) => set({ documents: d }),
        setStatus: (s) => set({ status: s }),
      };
    },
    {
      name: 'horizonedge-chat-history',
      // Persist only conversations — never transient streaming/UI state
      partialize: (s) => ({ conversations: s.conversations, currentConvId: s.currentConvId }),
      version: 1,
    },
  ),
);
