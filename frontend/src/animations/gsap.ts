import gsap from 'gsap';
import { useGSAP } from '@gsap/react';
import { RefObject, useRef } from 'react';

gsap.registerPlugin(useGSAP);

// ------------------------------------------------------------------
// Page load entrance sequence
// ------------------------------------------------------------------
export function useEntranceAnimation(scope: RefObject<HTMLElement | null>) {
  useGSAP(() => {
    const tl = gsap.timeline({ defaults: { ease: 'power2.out' } });
    tl.from('.status-dot', { opacity: 0, scale: 0.5, stagger: 0.1, duration: 0.3 })
      .from('.sidebar-left', { x: -240, duration: 0.5 }, '-=0.2')
      .from('.app-title', { opacity: 0, y: 20, duration: 0.6 }, '-=0.3')
      .from('.chat-input-area', { opacity: 0, y: 16, duration: 0.4 }, '-=0.2')
      .from('.quick-asks', { opacity: 0, y: 8, stagger: 0.06, duration: 0.3 }, '-=0.1');
  }, { scope });
}

// ------------------------------------------------------------------
// Streaming golden line animation
// ------------------------------------------------------------------
export function useStreamingLine(lineRef: RefObject<HTMLDivElement | null>, progress: number) {
  const prevProgress = useRef(0);

  useGSAP(() => {
    if (!lineRef.current) return;
    gsap.to(lineRef.current, {
      width: `${Math.min(progress, 100)}%`,
      duration: 0.3,
      ease: 'power2.out',
      overwrite: 'auto',
    });
    prevProgress.current = progress;
  }, { dependencies: [progress], scope: lineRef as RefObject<HTMLElement> });
}

// ------------------------------------------------------------------
// Paragraph stagger fade-in
// ------------------------------------------------------------------
export function useParagraphReveal(scope: RefObject<HTMLElement | null>, content: string) {
  useGSAP(() => {
    if (!scope.current || !content) return;
    const paras = scope.current.querySelectorAll('.md-paragraph');
    if (paras.length === 0) return;
    gsap.fromTo(paras, { opacity: 0, y: 12 }, {
      opacity: 1, y: 0, stagger: 0.12, duration: 0.35, ease: 'power2.out',
      overwrite: 'auto',
    });
  }, { dependencies: [content], scope });
}

// ------------------------------------------------------------------
// Citation panel slide-in
// ------------------------------------------------------------------
export function useCitationPanel(ref: RefObject<HTMLDivElement | null>, isOpen: boolean) {
  useGSAP(() => {
    if (!ref.current) return;
    if (isOpen) {
      gsap.fromTo(ref.current, { x: '100%' }, { x: '0%', duration: 0.4, ease: 'back.out(1.2)' });
    }
  }, { dependencies: [isOpen], scope: ref as RefObject<HTMLElement> });
}

// ------------------------------------------------------------------
// Debug panel toggle
// ------------------------------------------------------------------
export function useDebugPanelToggle(ref: RefObject<HTMLDivElement | null>, isOpen: boolean) {
  useGSAP(() => {
    if (!ref.current) return;
    gsap.to(ref.current, {
      width: isOpen ? 320 : 0,
      opacity: isOpen ? 1 : 0,
      duration: 0.35,
      ease: 'power2.inOut',
      overwrite: 'auto',
    });
  }, { dependencies: [isOpen], scope: ref as RefObject<HTMLElement> });
}

// ------------------------------------------------------------------
// Upload progress bar
// ------------------------------------------------------------------
export function useUploadProgress(
  barRef: RefObject<HTMLDivElement | null>,
  checkRef: RefObject<HTMLDivElement | null>,
  progress: number,
  isComplete: boolean,
) {
  useGSAP(() => {
    if (!barRef.current) return;
    gsap.to(barRef.current, {
      width: `${progress}%`,
      duration: 0.3,
      ease: 'power2.out',
      overwrite: 'auto',
    });
  }, { dependencies: [progress], scope: barRef as RefObject<HTMLElement> });

  useGSAP(() => {
    if (!checkRef.current || !isComplete) return;
    gsap.fromTo(checkRef.current, { scale: 0, opacity: 0 }, {
      scale: 1, opacity: 1, duration: 0.5, ease: 'elastic.out(1, 0.3)',
    });
  }, { dependencies: [isComplete], scope: checkRef as RefObject<HTMLElement> });
}

// ------------------------------------------------------------------
// Hover micro-interactions via CSS (no GSAP needed for simple scale)
// ------------------------------------------------------------------
export const hoverScale = {
  onMouseEnter: (e: React.MouseEvent) => {
    gsap.to(e.currentTarget, { scale: 1.02, boxShadow: '0 0 20px rgba(240,168,58,0.08)', duration: 0.2 });
  },
  onMouseLeave: (e: React.MouseEvent) => {
    gsap.to(e.currentTarget, { scale: 1, boxShadow: 'none', duration: 0.2 });
  },
};
