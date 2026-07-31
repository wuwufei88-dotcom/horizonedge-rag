import { useRef, useState, useCallback, useEffect, KeyboardEvent } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism';
import { useStore, type ChatMessage, type Conversation } from '@/hooks/store';
import { useQuery } from '@/hooks/useApi';
import { useStreamingLine, useParagraphReveal, hoverScale } from '@/animations/gsap';
import type { Citation } from '@/types';
import SettingsPanel from '@/components/SettingsPanel';

// ------------------------------------------------------------------
// Citation row — numbers, toggle, proper score display
// ------------------------------------------------------------------
function CitationRow({ citations, answer }: {
  citations: Citation[];
  answer: string;
}) {
  const [showAll, setShowAll] = useState(false);
  const openCitation = useStore((s) => s.openCitation);

  // Hide citations ONLY when answer explicitly says it cannot answer
  const isNonAnswer = /根据现有知识库无法回答该问题/.test(answer);
  if (isNonAnswer || citations.length === 0) return null;

  const visible = showAll ? citations : citations.slice(0, 2);

  return (
    <div className="mt-3 pt-3 border-t border-twilight/50">
      <span className="text-xs text-stone">参考来源：</span>
      <div className="flex flex-wrap gap-1.5 mt-1.5">
        {visible.map((c, i) => (
          <button
            key={i}
            onClick={() => openCitation(c)}
            className="text-xs bg-twilight/40 hover:bg-twilight text-stone hover:text-mist px-2.5 py-1 rounded-md transition-all cursor-pointer"
            {...hoverScale}
          >
            <span className="text-dawn font-mono text-[10px] mr-1">[{showAll ? citations.indexOf(c) + 1 : i + 1}]</span>
            📄 {c.source.split('/').pop()?.replace(/\.(md|docx|pdf|txt|json)$/, '')} · 相关度 {c.score.toFixed(3)}
          </button>
        ))}
        {citations.length > 2 && !showAll && (
          <button
            onClick={() => setShowAll(true)}
            className="text-xs text-dawn/70 hover:text-dawn px-2 py-1 transition-colors"
          >
            + 查看更多来源 ({citations.length - 2})
          </button>
        )}
        {citations.length > 2 && showAll && (
          <button
            onClick={() => setShowAll(false)}
            className="text-xs text-stone/50 hover:text-stone px-2 py-1 transition-colors"
          >
            收起
          </button>
        )}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------
// Single message bubble
// ------------------------------------------------------------------
function MessageBubble({ msg, isStreaming, isLast }: {
  msg: ChatMessage;
  isStreaming: boolean;
  isLast: boolean;
}) {
  const lineRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);

  const progress = msg.role === 'assistant' && isStreaming && isLast
    ? Math.min((msg.content.length / Math.max(msg.content.length + 50, 100)) * 100, 98)
    : 100;

  useStreamingLine(lineRef, isStreaming && isLast ? progress : 100);
  useParagraphReveal(contentRef, msg.content);

  if (msg.role === 'user') {
    return (
      <div className="flex items-start gap-3 mb-5">
        <span className="text-dawn text-xs mt-0.5 shrink-0 font-semibold">Q</span>
        <p className="text-mist text-sm">{msg.content}</p>
      </div>
    );
  }

  return (
    <div className="flex items-start gap-3 mb-5">
      <span className="text-dawn text-xs mt-0.5 shrink-0 font-semibold">A</span>
      <div className="flex-1 min-w-0">
        <div
          ref={contentRef}
          className={`markdown-body text-sm ${isStreaming && isLast ? 'cursor-blink' : ''}`}
        >
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              code({ node, className, children, ...props }) {
                const match = /language-(\w+)/.exec(className || '');
                const inline = !match;
                const { ref, ...rest } = props as any;
                return !inline ? (
                  <SyntaxHighlighter style={oneDark} language={match![1]} PreTag="div" {...rest}>
                    {String(children).replace(/\n$/, '')}
                  </SyntaxHighlighter>
                ) : (
                  <code className={className} {...rest}>{children}</code>
                );
              },
            }}
          >
            {msg.content || (isStreaming && isLast ? ' ' : '')}
          </ReactMarkdown>
        </div>

        {/* Golden line — only for the last streaming message */}
        {isLast && (
          <div className="h-[2px] bg-twilight/30 rounded-full mt-3 overflow-hidden">
            <div
              ref={lineRef}
              className="h-full bg-dawn rounded-full shadow-[0_0_8px_rgba(240,168,58,0.5)]"
              style={{ width: '0%' }}
            />
          </div>
        )}

        {/* Citations — only for non-streaming finished messages that have sources */}
        {!isStreaming && msg.citations && (
          <CitationRow citations={msg.citations} answer={msg.content} />
        )}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------
// Main ChatArea
// ------------------------------------------------------------------
export default function ChatArea() {
  const [input, setInput] = useState('');
  const { ask, abort, isStreaming } = useQuery();

  const conversations = useStore((s) => s.conversations);
  const currentConvId = useStore((s) => s.currentConvId);
  const newConversation = useStore((s) => s.newConversation);
  const switchConversation = useStore((s) => s.switchConversation);
  const deleteConversation = useStore((s) => s.deleteConversation);
  const quickAsks = useStore((s) => s.quickAsks);

  const currentConv = conversations.find((c) => c.id === currentConvId);
  const messages = currentConv?.messages ?? [];

  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, isStreaming]);

  const handleSubmit = useCallback(async () => {
    const q = input.trim();
    if (!q || isStreaming) return;
    setInput('');
    await ask(q);
  }, [input, isStreaming, ask]);

  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  }, [handleSubmit]);

  const handleQuickAsk = useCallback((q: string) => {
    // Append to existing input instead of replacing
    setInput((prev) => {
      const trimmed = prev.trim();
      return trimmed ? `${trimmed} ${q}` : q;
    });
    // Move cursor to end after React re-renders
    setTimeout(() => {
      const el = textareaRef.current;
      if (el) {
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
      }
    }, 50);
  }, []);

  const hasMessages = messages.length > 0;

  return (
    <main className="flex-1 flex flex-col min-w-0 h-full">
      {/* Conversation header */}
      <div className="flex items-center justify-between px-5 py-2 border-b border-twilight/50 shrink-0">
        <div className="flex items-center gap-3">
          <h2 className="text-sm text-mist font-medium truncate max-w-[300px]">
            {currentConv?.title ?? '新对话'}
          </h2>
          {hasMessages && (
            <span className="text-[11px] text-stone/50">{messages.length} 条消息</span>
          )}
        </div>

        {/* Settings + history — side by side on the right */}
        <div className="flex items-center gap-2">
          <SettingsPanel />

          {/* History dropdown */}
          <div className="relative group">
          <button className="btn-ghost text-xs flex items-center gap-1">
            历史对话
            {conversations.length > 0 && (
              <span className="text-[10px] bg-twilight/50 px-1.5 py-0.5 rounded-full text-stone">
                {conversations.length}
              </span>
            )}
          </button>

          {/* Dropdown */}
          <div className="absolute right-0 top-full mt-1 w-72 bg-eclipse border border-twilight rounded-xl shadow-2xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-150 z-30 max-h-80 overflow-y-auto">
            <div className="p-2">
              <button
                onClick={() => newConversation()}
                className="w-full text-left text-xs text-dawn hover:bg-dawn/10 px-3 py-2 rounded-lg transition-colors flex items-center gap-2"
              >
                + 新对话
              </button>
            </div>

            {conversations.length === 0 && (
              <p className="text-xs text-stone/50 text-center py-4">暂无历史对话</p>
            )}

            {conversations.map((conv) => (
              <div
                key={conv.id}
                onClick={() => switchConversation(conv.id)}
                className={`flex items-center justify-between px-3 py-2.5 cursor-pointer hover:bg-twilight/30 transition-colors group/item ${
                  conv.id === currentConvId ? 'bg-dawn/5 border-l-2 border-dawn' : ''
                }`}
              >
                <div className="flex-1 min-w-0">
                  <p className="text-xs text-mist truncate">{conv.title}</p>
                  <p className="text-[10px] text-stone/50 mt-0.5">
                    {new Date(conv.createdAt).toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
                    · {conv.messages.length} 条消息
                  </p>
                </div>
                <button
                  onClick={(e) => { e.stopPropagation(); deleteConversation(conv.id); }}
                  className="text-stone/30 hover:text-red-400 text-xs opacity-0 group-hover/item:opacity-100 transition-all ml-2"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </div>
        </div>
      </div>

      {/* Messages area */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-6 py-5">
        {!hasMessages && !isStreaming && (
          <div className="flex flex-col items-center justify-center h-full text-center space-y-6">
            <div className="text-5xl mb-2">⬡</div>
            <h2 className="font-display text-2xl text-mist">有什么可以帮您的？</h2>
            <p className="text-stone text-sm max-w-md">
              向晖境科技企业知识库提问，获取来自内部文档的精准答案。
              <br />每个回答都会标注信息来源。
            </p>
          </div>
        )}

        {messages.map((msg, i) => (
          <MessageBubble
            key={msg.id}
            msg={msg}
            isStreaming={isStreaming}
            isLast={i === messages.length - 1}
          />
        ))}
      </div>

      {/* Input area */}
      <div className="chat-input-area border-t border-twilight px-6 py-4 bg-eclipse/50">
        <div className="quick-asks flex flex-wrap gap-1.5 mb-3">
          {quickAsks.map((q) => (
            <button
              key={q}
              onClick={() => handleQuickAsk(q)}
              disabled={isStreaming}
              className="btn-ghost text-[11px] text-stone/70 disabled:opacity-30"
              {...hoverScale}
            >
              {q.length > 28 ? q.slice(0, 28) + '...' : q}
            </button>
          ))}
        </div>

        <div className="flex gap-3 items-end">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="输入您的问题，按 Enter 发送，Shift+Enter 换行..."
            rows={2}
            className="glow-input flex-1 resize-none text-sm"
            disabled={isStreaming}
          />
          {isStreaming ? (
            <button onClick={abort} className="btn-gold bg-red-400/10 text-red-400 border-red-400/30 hover:bg-red-400/20">
              停止
            </button>
          ) : (
            <button onClick={handleSubmit} disabled={!input.trim()} className="btn-gold disabled:opacity-30 disabled:cursor-not-allowed">
              发送
            </button>
          )}
        </div>
      </div>
    </main>
  );
}
