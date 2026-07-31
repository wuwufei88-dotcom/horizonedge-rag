import { useRef } from 'react';
import { useStore } from '@/hooks/store';
import { useEntranceAnimation } from '@/animations/gsap';
import StatusBar from '@/components/StatusBar';
import DocSidebar from '@/components/DocSidebar';
import ChatArea from '@/components/ChatArea';
import DebugPanel from '@/components/DebugPanel';
import CitationPanel from '@/components/CitationPanel';

export default function App() {
  const appRef = useRef<HTMLDivElement>(null);
  useEntranceAnimation(appRef);

  return (
    <div ref={appRef} className="h-screen flex flex-col bg-void overflow-hidden">
      <StatusBar />
      <div className="flex-1 flex overflow-hidden">
        <DocSidebar />
        <ChatArea />
        <DebugPanel />
      </div>
      <CitationPanel />
    </div>
  );
}
