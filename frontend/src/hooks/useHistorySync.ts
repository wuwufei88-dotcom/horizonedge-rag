import { useEffect } from 'react';
import { useStore } from './store';

const SYNC_DELAY = 600;

/**
 * Conversation history durability — dual store:
 * - localStorage (zustand persist) = primary, written synchronously on every change
 * - data/conversations.json on the backend = durable backup in the project folder
 *   (survives browser cache clears and back-end restarts)
 *
 * On mount: if localStorage already has conversations, push them to the file as a
 * backup; otherwise pull from the backend file (e.g. first run in a new browser).
 * On every change: debounced PUT keeps the file backup fresh.
 */
export function useHistorySync() {
  const conversations = useStore((s) => s.conversations);

  // Debounced backup to the project folder
  useEffect(() => {
    const t = setTimeout(() => {
      fetch('/api/conversations', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ conversations }),
      }).catch(() => { /* backend offline — backup skipped */ });
    }, SYNC_DELAY);
    return () => clearTimeout(t);
  }, [conversations]);

  // Initial load: prefer localStorage; fall back to the backend file
  useEffect(() => {
    const state = useStore.getState();
    const hasLocal = state.conversations.some((c) => c.messages.length > 0);
    if (hasLocal) {
      // localStorage is freshest — make sure the file backup exists too
      fetch('/api/conversations', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ conversations: state.conversations }),
      }).catch(() => {});
      return;
    }
    fetch('/api/conversations')
      .then((r) => r.json())
      .then((d) => {
        if (d.conversations?.length) {
          useStore.setState({
            conversations: d.conversations,
            currentConvId: d.conversations[0].id,
          });
        }
      })
      .catch(() => {});
  }, []);
}
