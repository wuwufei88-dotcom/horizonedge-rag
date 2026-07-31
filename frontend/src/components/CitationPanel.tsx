import { useRef } from 'react';
import { useStore } from '@/hooks/store';
import { useCitationPanel } from '@/animations/gsap';

export default function CitationPanel() {
  const isOpen = useStore((s) => s.citationOpen);
  const citation = useStore((s) => s.selectedCitation);
  const close = useStore((s) => s.closeCitation);
  const panelRef = useRef<HTMLDivElement>(null);

  useCitationPanel(panelRef, isOpen);

  if (!citation) return null;

  return (
    <>
      {/* Backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 bg-black/40 z-30 transition-opacity duration-300"
          onClick={close}
        />
      )}

      {/* Panel */}
      <div
        ref={panelRef}
        className="fixed right-0 top-0 h-full w-[420px] bg-eclipse border-l border-twilight z-40 shadow-2xl"
        style={{ transform: 'translateX(100%)' }}
      >
        <div className="flex items-center justify-between p-5 border-b border-twilight">
          <h3 className="font-display text-sm text-mist">
            {citation.score === 0 ? '文档预览' : '引用原文'}
          </h3>
          <button onClick={close} className="btn-ghost text-sm">✕</button>
        </div>

        <div className="p-5 overflow-y-auto h-[calc(100%-60px)]">
          <div className="mb-4">
            <span className="text-xs text-stone">来源文件</span>
            <p className="text-sm text-mist mt-1 font-medium">{citation.source}</p>
          </div>

          <div className="bg-twilight/30 rounded-xl p-4">
            <pre className="text-sm text-mist/90 whitespace-pre-wrap font-body leading-relaxed">
              {citation.text}
            </pre>
          </div>
        </div>
      </div>
    </>
  );
}
