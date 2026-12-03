import React, { useEffect, useRef, useState } from 'react';
import { Bot, MessageSquare, Send, X } from 'lucide-react';
import { Badge, Button } from '../ui';
import { apiFetch, getApiBase } from '../../lib/api';

interface ChatMsg {
  id?: number;
  role: 'user' | 'assistant';
  content: string;
}

function renderFormattedReply(text: string) {
  const parts = (text || '...').split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) =>
    part.startsWith('**') && part.endsWith('**') ? (
      <strong key={i}>{part.slice(2, -2)}</strong>
    ) : (
      <React.Fragment key={i}>{part}</React.Fragment>
    )
  );
}

export const CareerChatbotWidget: React.FC = () => {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open && messages.length === 0) {
      apiFetch<ChatMsg[]>('/chat/history')
        .then((hist) => {
          if (hist.length > 0) {
            setMessages(hist);
          } else {
            setMessages([
              {
                role: 'assistant',
                content:
                  "Hi! I'm your PlaceIQ Career Coach. I have your profile, skills, and placement prediction context. Ask me about resumes, skill gaps, drives, or interview prep!",
              },
            ]);
          }
        })
        .catch(() => {});
    }
  }, [open, messages.length]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', content: text }, { role: 'assistant', content: '' }]);
    setSending(true);

    try {
      const token = localStorage.getItem('placeiq_access_token');
      const res = await fetch(`${getApiBase()}/chat/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ message: text }),
      });
      if (!res.ok || !res.body) {
        throw new Error('Failed to reach career assistant');
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let accumulated = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        accumulated += decoder.decode(value, { stream: true });
        setMessages((prev) => {
          const next = [...prev];
          next[next.length - 1] = { role: 'assistant', content: accumulated.trim() };
          return next;
        });
      }
    } catch {
      setMessages((prev) => {
        const next = [...prev];
        next[next.length - 1] = {
          role: 'assistant',
          content: 'Unable to send message right now. Please try again.',
        };
        return next;
      });
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="fixed bottom-5 right-5 z-40 no-print">
      {!open ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Open PlaceIQ Career Chatbot"
          className="min-h-[52px] px-4 py-3 rounded-pill bg-accent text-white font-display font-extrabold text-sm nb-interactive flex items-center gap-2"
        >
          <MessageSquare className="w-5 h-5" />
          <span>Career AI</span>
        </button>
      ) : (
        <div className="w-[340px] sm:w-[390px] h-[480px] rounded-panel bg-surface text-ink nb-border nb-shadow-md flex flex-col overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 bg-highlight text-[#111111] border-b-2 border-ink">
            <div className="flex items-center gap-2">
              <Bot className="w-5 h-5" />
              <span className="font-display font-extrabold text-sm">PlaceIQ Career Coach</span>
              <Badge variant="neutral">Context-Aware</Badge>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close career chatbot"
              className="p-1.5 rounded-lg hover:bg-black/10"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-3 flex flex-col gap-2.5">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`max-w-[85%] p-3 rounded-[14px] nb-border text-xs leading-relaxed ${
                  m.role === 'user'
                    ? 'self-end bg-accent text-white'
                    : 'self-start bg-surface-warm text-ink'
                }`}
              >
                {renderFormattedReply(m.content || '...')}
              </div>
            ))}
            <div ref={bottomRef} />
          </div>

          <form onSubmit={sendMessage} className="p-3 border-t-2 border-ink bg-surface-warm flex gap-2">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about resume, DSA, drives..."
              className="flex-1 min-h-[44px] px-3 rounded-[12px] bg-surface text-ink nb-border text-xs"
            />
            <Button type="submit" size="sm" loading={sending} aria-label="Send chat message" icon={<Send className="w-4 h-4" />}>
              Send
            </Button>
          </form>
        </div>
      )}
    </div>
  );
};
