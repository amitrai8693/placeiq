import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  Bot,
  Globe,
  MessageSquare,
  Mic,
  MicOff,
  PhoneOff,
  Send,
  Sparkles,
  Trash2,
  Volume2,
  X,
} from 'lucide-react';
import { Badge, Button } from '../ui';
import { apiFetch, getApiBase } from '../../lib/api';
import { downsampleFloat32ToInt16, PcmPlayer } from '../../lib/voiceAudio';

interface ChatMsg {
  id?: number;
  role: 'user' | 'assistant';
  content: string;
  isPartial?: boolean;
}

interface LanguageOption {
  code: string;
  label: string;
  native_label?: string;
}

interface ChatStatus {
  configured: boolean;
  text_model: string;
  live_model: string;
  voice_supported: boolean;
  supported_languages: LanguageOption[];
  free_tier_notes: string[];
}

interface LiveSessionResponse {
  ws_path: string;
  session_token: string;
  expires_in_seconds: number;
  max_session_seconds: number;
  model: string;
  language: string;
  voice_name: string;
  sample_rate_in: number;
  sample_rate_out: number;
}

type VoiceState = 'idle' | 'connecting' | 'listening' | 'processing' | 'speaking' | 'muted' | 'error';

const DEFAULT_LANGUAGES: LanguageOption[] = [
  { code: 'auto', label: 'Auto Detect', native_label: 'Auto Detect' },
  { code: 'en', label: 'English', native_label: 'English' },
  { code: 'hi', label: 'Hindi', native_label: 'हिन्दी' },
  { code: 'mr', label: 'Marathi', native_label: 'मराठी' },
  { code: 'hinglish', label: 'Hinglish', native_label: 'Hinglish' },
  { code: 'ta', label: 'Tamil', native_label: 'தமிழ்' },
  { code: 'te', label: 'Telugu', native_label: 'తెలుగు' },
  { code: 'gu', label: 'Gujarati', native_label: 'ગુજરાતી' },
  { code: 'bn', label: 'Bengali', native_label: 'বাংলা' },
];

const STARTER_PROMPTS = [
  'Explain my Placement Prob.',
  'Review my resume & ATS fit',
  'Suggest my next skill-gap roadmap',
  'Ask me a mock interview question',
];

const WELCOME_MESSAGE: ChatMsg = {
  role: 'assistant',
  content:
    "Hi! I'm your **PlaceIQ Career Coach** powered by Google Gemini. I know your profile, skills, projects, applications, and placement prediction context. Type or switch to **Voice Live** in English, Hindi, Marathi, Hinglish, or Auto Detect!",
};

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

function buildVoiceWsUrl(wsPath: string, token: string): string {
  const apiBase = getApiBase();
  const originBase = apiBase.replace(/\/api\/v1\/?$/, '');
  const wsBase = originBase.replace(/^http:\/\//i, 'ws://').replace(/^https:\/\//i, 'wss://');
  return `${wsBase}${wsPath}?token=${encodeURIComponent(token)}`;
}

export const CareerChatbotWidget: React.FC = () => {
  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState<'text' | 'voice'>('text');
  const [language, setLanguage] = useState<string>('auto');
  const [status, setStatus] = useState<ChatStatus | null>(null);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  // Voice Live state
  const [voiceState, setVoiceState] = useState<VoiceState>('idle');
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [muted, setMuted] = useState(false);
  const [voiceTranscripts, setVoiceTranscripts] = useState<ChatMsg[]>([]);

  const bottomRef = useRef<HTMLDivElement>(null);
  const voiceBottomRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const micCtxRef = useRef<AudioContext | null>(null);
  const micAnalyserRef = useRef<AnalyserNode | null>(null);
  const micProcessorRef = useRef<ScriptProcessorNode | null>(null);
  const playerRef = useRef<PcmPlayer | null>(null);
  const mutedRef = useRef(false);
  const voiceStateRef = useRef<VoiceState>('idle');
  const animFrameRef = useRef<number | null>(null);

  useEffect(() => {
    mutedRef.current = muted;
  }, [muted]);

  useEffect(() => {
    voiceStateRef.current = voiceState;
  }, [voiceState]);

  const loadHistory = useCallback(() => {
    apiFetch<ChatMsg[]>('/chat/history')
      .then((hist) => {
        setMessages(hist.length > 0 ? hist : [WELCOME_MESSAGE]);
      })
      .catch(() => {
        setMessages((prev) => (prev.length > 0 ? prev : [WELCOME_MESSAGE]));
      });
  }, []);

  useEffect(() => {
    if (!open) return;
    apiFetch<ChatStatus>('/chat/status')
      .then((st) => setStatus(st))
      .catch(() => {});
    if (messages.length === 0) {
      loadHistory();
    }
  }, [open, messages.length, loadHistory]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => {
    voiceBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [voiceTranscripts]);

  const stopVoiceSession = useCallback(
    async (keepError = false) => {
      if (animFrameRef.current !== null) {
        cancelAnimationFrame(animFrameRef.current);
        animFrameRef.current = null;
      }

      if (wsRef.current) {
        try {
          if (wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify({ type: 'stop' }));
          }
          wsRef.current.close();
        } catch {
          // ignore
        }
        wsRef.current = null;
      }

      if (micProcessorRef.current) {
        try {
          micProcessorRef.current.disconnect();
        } catch {
          // ignore
        }
        micProcessorRef.current = null;
      }
      if (micCtxRef.current) {
        try {
          await micCtxRef.current.close();
        } catch {
          // ignore
        }
        micCtxRef.current = null;
      }
      if (micStreamRef.current) {
        micStreamRef.current.getTracks().forEach((t) => t.stop());
        micStreamRef.current = null;
      }
      micAnalyserRef.current = null;

      if (playerRef.current) {
        await playerRef.current.close();
        playerRef.current = null;
      }

      setMuted(false);
      if (!keepError) {
        setVoiceState('idle');
      }
      loadHistory();
    },
    [loadHistory]
  );

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      void stopVoiceSession();
    };
  }, [stopVoiceSession]);

  // Live audio waveform renderer
  useEffect(() => {
    if (mode !== 'voice' || !open) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx2d = canvas.getContext('2d');
    if (!ctx2d) return;

    const bars = 28;
    const freqData = new Uint8Array(64);

    const draw = () => {
      const { width, height } = canvas;
      ctx2d.clearRect(0, 0, width, height);

      const st = voiceStateRef.current;
      const activeAnalyser =
        st === 'speaking'
          ? playerRef.current?.getAnalyser() || micAnalyserRef.current
          : micAnalyserRef.current;

      if (activeAnalyser && st !== 'idle' && st !== 'muted' && st !== 'error') {
        activeAnalyser.getByteFrequencyData(freqData);
      } else {
        freqData.fill(0);
      }

      const barW = Math.max(4, Math.floor((width - (bars - 1) * 3) / bars));
      const step = Math.max(1, Math.floor(freqData.length / bars));

      for (let i = 0; i < bars; i += 1) {
        const val = freqData[i * step] || 0;
        const norm = val / 255;
        const barH = Math.max(6, Math.round(norm * (height - 12)) + (st === 'listening' ? 4 : 0));
        const x = i * (barW + 3);
        const y = Math.round((height - barH) / 2);

        ctx2d.fillStyle = st === 'speaking' ? '#FF5C00' : st === 'listening' ? '#111111' : '#9CA3AF';
        ctx2d.fillRect(x, y, barW, barH);
      }

      animFrameRef.current = requestAnimationFrame(draw);
    };

    animFrameRef.current = requestAnimationFrame(draw);
    return () => {
      if (animFrameRef.current !== null) {
        cancelAnimationFrame(animFrameRef.current);
        animFrameRef.current = null;
      }
    };
  }, [mode, open, voiceState]);

  const handleLanguageChange = (nextLang: string) => {
    setLanguage(nextLang);
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'language', language: nextLang }));
    }
  };

  const clearConversation = async () => {
    try {
      await apiFetch('/chat/history', { method: 'DELETE' });
      setMessages([WELCOME_MESSAGE]);
      setVoiceTranscripts([]);
    } catch {
      // ignore
    }
  };

  const sendMessage = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || sending) return;
    if (!textOverride) setInput('');
    setMessages((prev) => [...prev, { role: 'user', content: text }, { role: 'assistant', content: '' }]);
    setSending(true);

    try {
      const token = localStorage.getItem('placeiq_access_token');
      const res = await fetch(`${getApiBase()}/chat/stream`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ message: text, language }),
      });

      if (!res.ok || !res.body) {
        if (res.status === 401 || res.status >= 500 || !res.body) {
          const fallback = await apiFetch<{ reply: string }>('/chat/message', {
            method: 'POST',
            body: JSON.stringify({ message: text, language }),
          });
          setMessages((prev) => {
            const next = [...prev];
            next[next.length - 1] = { role: 'assistant', content: fallback.reply };
            return next;
          });
          return;
        }
        let errMessage = 'Failed to reach PlaceIQ Career Coach.';
        try {
          const parsed = await res.json();
          if (parsed?.message) errMessage = parsed.message;
        } catch {
          // fallback
        }
        throw new Error(errMessage);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let accumulated = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        accumulated += decoder.decode(value, { stream: true });
        if (accumulated.trim()) {
          setMessages((prev) => {
            const next = [...prev];
            next[next.length - 1] = { role: 'assistant', content: accumulated.trim() };
            return next;
          });
        }
      }
      if (!accumulated.trim()) {
        const fallback = await apiFetch<{ reply: string }>('/chat/message', {
          method: 'POST',
          body: JSON.stringify({ message: text, language }),
        });
        setMessages((prev) => {
          const next = [...prev];
          next[next.length - 1] = { role: 'assistant', content: fallback.reply };
          return next;
        });
      }
    } catch (err) {
      const msg = err instanceof Error && err.message ? err.message : 'Unable to send message right now.';
      setMessages((prev) => {
        const next = [...prev];
        next[next.length - 1] = {
          role: 'assistant',
          content: msg,
        };
        return next;
      });
    } finally {
      setSending(false);
    }
  };

  const upsertTranscript = (role: 'user' | 'assistant', chunk: string, finished: boolean) => {
    setVoiceTranscripts((prev) => {
      const next = [...prev];
      const last = next[next.length - 1];
      if (last && last.role === role && last.isPartial) {
        next[next.length - 1] = {
          role,
          content: `${last.content}${chunk}`,
          isPartial: !finished,
        };
      } else {
        next.push({ role, content: chunk, isPartial: !finished });
      }
      return next;
    });
  };

  const startVoiceSession = async () => {
    if (voiceState !== 'idle' && voiceState !== 'error') return;
    setVoiceError(null);
    setVoiceState('connecting');

    try {
      const sessionInfo = await apiFetch<LiveSessionResponse>('/chat/live/session', {
        method: 'POST',
        body: JSON.stringify({ language }),
      });

      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error('Browser microphone capture is not supported in this context.');
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      micStreamRef.current = stream;

      const player = new PcmPlayer(sessionInfo.sample_rate_out || 24000, (playing) => {
        if (voiceStateRef.current === 'idle' || voiceStateRef.current === 'error') return;
        if (playing) {
          setVoiceState('speaking');
        } else if (mutedRef.current) {
          setVoiceState('muted');
        } else {
          setVoiceState('listening');
        }
      });
      player.ensureContext();
      playerRef.current = player;

      const wsUrl = buildVoiceWsUrl(sessionInfo.ws_path, sessionInfo.session_token);
      const ws = new WebSocket(wsUrl);
      ws.binaryType = 'arraybuffer';
      wsRef.current = ws;

      ws.onopen = () => {
        const AudioCtx =
          window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        const micCtx = new AudioCtx();
        micCtxRef.current = micCtx;
        const src = micCtx.createMediaStreamSource(stream);
        const analyser = micCtx.createAnalyser();
        analyser.fftSize = 128;
        src.connect(analyser);
        micAnalyserRef.current = analyser;

        const processor = micCtx.createScriptProcessor(4096, 1, 1);
        micProcessorRef.current = processor;
        processor.onaudioprocess = (ev) => {
          if (mutedRef.current || ws.readyState !== WebSocket.OPEN) return;
          const samples = ev.inputBuffer.getChannelData(0);
          const pcm16 = downsampleFloat32ToInt16(samples, micCtx.sampleRate, sessionInfo.sample_rate_in || 16000);
          ws.send(pcm16);
        };
        analyser.connect(processor);
        processor.connect(micCtx.destination);
      };

      ws.onmessage = (event) => {
        if (event.data instanceof ArrayBuffer) {
          player.enqueue(event.data);
          return;
        }
        try {
          const payload = JSON.parse(String(event.data));
          if (payload.type === 'ready') {
            setVoiceState(mutedRef.current ? 'muted' : 'listening');
          } else if (payload.type === 'input_transcript') {
            upsertTranscript('user', payload.text || '', Boolean(payload.finished));
            if (payload.finished) {
              setVoiceState('processing');
            }
          } else if (payload.type === 'output_transcript') {
            upsertTranscript('assistant', payload.text || '', Boolean(payload.finished));
          } else if (payload.type === 'interrupted') {
            player.stop();
            setVoiceState(mutedRef.current ? 'muted' : 'listening');
          } else if (payload.type === 'turn_complete') {
            if (!mutedRef.current && voiceStateRef.current !== 'speaking') {
              setVoiceState('listening');
            }
          } else if (payload.type === 'error') {
            setVoiceError(payload.message || 'Voice session error.');
            setVoiceState('error');
            void stopVoiceSession(true);
          }
        } catch {
          // ignore malformed control frame
        }
      };

      ws.onerror = () => {
        setVoiceError('Unable to connect to real-time Gemini Voice service.');
        setVoiceState('error');
        void stopVoiceSession(true);
      };

      ws.onclose = () => {
        if (voiceStateRef.current !== 'error' && voiceStateRef.current !== 'idle') {
          void stopVoiceSession();
        }
      };
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to start voice conversation.';
      setVoiceError(msg);
      setVoiceState('error');
      await stopVoiceSession(true);
    }
  };

  const toggleMute = () => {
    const nextMuted = !muted;
    setMuted(nextMuted);
    mutedRef.current = nextMuted;
    if (nextMuted) {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'audio_end' }));
      }
      if (voiceState !== 'speaking') {
        setVoiceState('muted');
      }
    } else if (voiceState !== 'speaking') {
      setVoiceState('listening');
    }
  };

  const languages = status?.supported_languages?.length ? status.supported_languages : DEFAULT_LANGUAGES;
  const voiceStatusLabel: Record<VoiceState, string> = {
    idle: 'Ready',
    connecting: 'Connecting...',
    listening: 'Listening',
    processing: 'Thinking...',
    speaking: 'Speaking',
    muted: 'Mic Muted',
    error: 'Disconnected',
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
        <div className="w-[calc(100vw-24px)] sm:w-[420px] h-[560px] max-h-[82vh] rounded-panel bg-surface text-ink nb-border nb-shadow-md flex flex-col overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 bg-highlight text-[#111111] border-b-2 border-ink">
            <div className="flex items-center gap-2 min-w-0">
              <Bot className="w-5 h-5 shrink-0" />
              <span className="font-display font-extrabold text-sm truncate">PlaceIQ Career Coach</span>
              <Badge variant={status?.configured === false ? 'danger' : 'neutral'}>
                {status?.configured === false ? 'Key Needed' : 'Gemini AI'}
              </Badge>
            </div>
            <div className="flex items-center gap-1 shrink-0">
              <button
                type="button"
                onClick={clearConversation}
                aria-label="Clear chat history"
                title="Clear conversation"
                className="p-1.5 rounded-lg hover:bg-black/10"
              >
                <Trash2 className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => {
                  if (wsRef.current) void stopVoiceSession();
                  setOpen(false);
                }}
                aria-label="Close career chatbot"
                className="p-1.5 rounded-lg hover:bg-black/10"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Mode Tabs + Language Selector */}
          <div className="px-3 py-2 bg-surface-warm border-b-2 border-ink flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5" role="tablist" aria-label="Coach interaction mode">
              <button
                type="button"
                role="tab"
                aria-selected={mode === 'text'}
                onClick={() => setMode('text')}
                className={`px-2.5 py-1.5 rounded-[10px] nb-border text-xs font-display font-bold inline-flex items-center gap-1.5 ${
                  mode === 'text' ? 'bg-highlight text-[#111111]' : 'bg-surface text-ink'
                }`}
              >
                <MessageSquare className="w-3.5 h-3.5" />
                Text Chat
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === 'voice'}
                onClick={() => setMode('voice')}
                className={`px-2.5 py-1.5 rounded-[10px] nb-border text-xs font-display font-bold inline-flex items-center gap-1.5 ${
                  mode === 'voice' ? 'bg-accent text-white' : 'bg-surface text-ink'
                }`}
              >
                <Mic className="w-3.5 h-3.5" />
                Voice Live
              </button>
            </div>

            <label className="inline-flex items-center gap-1 text-xs font-bold">
              <Globe className="w-3.5 h-3.5 text-muted shrink-0" />
              <select
                aria-label="Coach language"
                value={language}
                onChange={(e) => handleLanguageChange(e.target.value)}
                className="px-2 py-1 rounded-[10px] bg-surface text-ink nb-border text-xs font-semibold max-w-[140px]"
              >
                {languages.map((opt) => (
                  <option key={opt.code} value={opt.code}>
                    {opt.native_label && opt.native_label !== opt.label
                      ? `${opt.label} (${opt.native_label})`
                      : opt.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {status && !status.configured && (
            <div className="px-3 py-2 bg-[#FEF3C7] text-[#78350F] border-b-2 border-ink text-[11px] font-semibold flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>
                Gemini API key is not configured in <code>backend/.env</code> (<code>GEMINI_API_KEY</code>). Add your free-tier key to enable live AI responses.
              </span>
            </div>
          )}

          {mode === 'text' ? (
            <>
              <div className="flex-1 overflow-y-auto p-3 flex flex-col gap-2.5">
                {messages.map((m, idx) => (
                  <div
                    key={idx}
                    className={`max-w-[85%] p-3 rounded-[14px] nb-border text-xs leading-relaxed whitespace-pre-wrap ${
                      m.role === 'user' ? 'self-end bg-accent text-white' : 'self-start bg-surface-warm text-ink'
                    }`}
                  >
                    {renderFormattedReply(m.content || '...')}
                  </div>
                ))}

                {messages.length <= 1 && !sending && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {STARTER_PROMPTS.map((prompt) => (
                      <button
                        key={prompt}
                        type="button"
                        onClick={() => void sendMessage(prompt)}
                        className="px-2.5 py-1 rounded-pill bg-surface-warm text-ink nb-border text-[11px] font-semibold hover:bg-highlight hover:text-[#111111] inline-flex items-center gap-1"
                      >
                        <Sparkles className="w-3 h-3" />
                        {prompt}
                      </button>
                    ))}
                  </div>
                )}
                <div ref={bottomRef} />
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void sendMessage();
                }}
                className="p-3 border-t-2 border-ink bg-surface-warm flex gap-2"
              >
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask in English, Hindi, Marathi, Hinglish..."
                  className="flex-1 min-h-[44px] px-3 rounded-[12px] bg-surface text-ink nb-border text-xs"
                />
                <Button
                  type="submit"
                  size="sm"
                  loading={sending}
                  aria-label="Send chat message"
                  icon={<Send className="w-4 h-4" />}
                >
                  Send
                </Button>
              </form>
            </>
          ) : (
            <div className="flex-1 flex flex-col overflow-hidden">
              <div className="p-3 bg-surface-warm border-b-2 border-ink flex flex-col gap-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="inline-flex items-center gap-1.5 text-xs font-display font-bold">
                    <Volume2 className="w-4 h-4 text-accent" />
                    <span>Gemini Live Voice</span>
                  </div>
                  <Badge
                    variant={
                      voiceState === 'listening'
                        ? 'success'
                        : voiceState === 'speaking'
                        ? 'accent'
                        : voiceState === 'error'
                        ? 'danger'
                        : 'highlight'
                    }
                  >
                    {voiceStatusLabel[voiceState]}
                  </Badge>
                </div>

                <canvas
                  ref={canvasRef}
                  width={360}
                  height={56}
                  aria-label="Live audio waveform"
                  className="w-full h-[56px] rounded-[12px] bg-surface nb-border"
                />

                {voiceError && (
                  <div className="p-2 rounded-[10px] bg-[#FEE2E2] text-[#7F1D1D] nb-border text-[11px] font-semibold">
                    {voiceError}
                  </div>
                )}

                <div className="flex items-center justify-center gap-2 pt-1">
                  {voiceState === 'idle' || voiceState === 'error' ? (
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() => void startVoiceSession()}
                      icon={<Mic className="w-4 h-4" />}
                    >
                      Start Voice Conversation
                    </Button>
                  ) : (
                    <>
                      <Button
                        size="sm"
                        variant={muted ? 'highlight' : 'secondary'}
                        onClick={toggleMute}
                        icon={muted ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                      >
                        {muted ? 'Unmute Mic' : 'Mute Mic'}
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={() => void stopVoiceSession()}
                        icon={<PhoneOff className="w-4 h-4" />}
                      >
                        End Call
                      </Button>
                    </>
                  )}
                </div>
              </div>

              <div className="flex-1 overflow-y-auto p-3 flex flex-col gap-2">
                {voiceTranscripts.length === 0 ? (
                  <div className="text-xs text-muted text-center py-6 px-3">
                    Speak directly with your PlaceIQ Career Coach in English, Hindi, Marathi, or Hinglish. You can interrupt the AI naturally anytime while it speaks. Live transcripts appear here.
                  </div>
                ) : (
                  voiceTranscripts.map((t, idx) => (
                    <div
                      key={idx}
                      className={`max-w-[85%] p-2.5 rounded-[12px] nb-border text-xs leading-relaxed ${
                        t.role === 'user' ? 'self-end bg-accent text-white' : 'self-start bg-surface-warm text-ink'
                      }`}
                    >
                      {t.content}
                    </div>
                  ))
                )}
                <div ref={voiceBottomRef} />
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
