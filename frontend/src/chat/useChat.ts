import { useCallback, useState } from 'react';

import { ChatMessage } from '../api/client';

// Limits enforced by the backend (backend/app/chat/schemas.py)
export const MAX_MESSAGES = 40;
export const MAX_CHARS = 2000;

/**
 * Conversation state for the intake chatbots. The backend keeps no chat state,
 * so every turn sends the whole conversation, including the local greeting
 * (the server drops leading assistant messages before calling Claude).
 */
export function useChat<R extends { reply: string }>(
  send: (messages: ChatMessage[]) => Promise<R>,
  greeting: string,
) {
  const [messages, setMessages] = useState<ChatMessage[]>([{ role: 'assistant', content: greeting }]);
  const [latest, setLatest] = useState<R | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const request = useCallback(
    async (history: ChatMessage[]) => {
      setLoading(true);
      setError(null);
      try {
        const response = await send(history);
        setLatest(response);
        setMessages([...history, { role: 'assistant', content: response.reply }]);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setLoading(false);
      }
    },
    [send],
  );

  // No room for another user message within the backend's limit
  const full = messages.length + 1 > MAX_MESSAGES;

  const sendText = useCallback(
    (text: string) => {
      const content = text.trim().slice(0, MAX_CHARS);
      if (!content || loading || full) return;
      const history: ChatMessage[] = [...messages, { role: 'user', content }];
      setMessages(history);
      request(history);
    },
    [messages, loading, full, request],
  );

  /** After a failed request the last message is still the user's, so resend as-is. */
  const retry = useCallback(() => request(messages), [messages, request]);

  const restart = useCallback(() => {
    setMessages([{ role: 'assistant', content: greeting }]);
    setLatest(null);
    setError(null);
  }, [greeting]);

  const started = messages.some((m) => m.role === 'user');

  return { messages, latest, loading, error, full, started, sendText, retry, restart };
}
