import { useRef } from 'react';
import { useStore } from '@/hooks/store';
import { useHistorySync } from '@/hooks/useHistorySync';
import { useEntranceAnimation } from '@/animations/gsap';
import StatusBar from '@/components/StatusBar';
import DocSidebar from '@/components/DocSidebar';
import ChatArea from '@/components/ChatArea';
import CitationPanel from '@/components/CitationPanel';

export default function App() {
  const appRef = useRef<HTMLDivElement>(null);
  useEntranceAnimation(appRef);
  useHistorySync();

  return (
    <div ref={appRef} className="h-screen flex flex-col bg-void overflow-hidden">
      <StatusBar />
      <div className="flex-1 flex overflow-hidden">
        <DocSidebar />
        <ChatArea />
      </div>
      <CitationPanel />
    </div>
  );
}
