import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Bot, Loader2, Mic, RotateCcw, Send, Sparkles, Square, Volume2 } from 'lucide-react';
import { Badge, Button, Card, Input, Select, Textarea } from '../../components/ui';
import { apiFetch, getApiBase } from '../../lib/api';
import { useToast } from '../../context/ToastContext';
import {
  extractRecognitionSegments,
  getSpeechLocaleForLanguage,
  getSpeechRecognitionConstructor,
  INTERVIEW_LANGUAGES,
  mapMicrophoneError,
  mapSpeechError,
  mergeTranscriptSegment,
  pickSupportedAudioMimeType,
  SpeechRecognitionInstance,
} from '../../lib/interviewSpeech';

interface TranscriptTurn {
  index: number;
  category: string;
  question: string;
  answer: string | null;
  evaluation: {
    score: number;
    strengths: string[];
    improvements: string[];
    sample_answer: string;
    follow_up_question?: string;
    engine: string;
  } | null;
}

interface InterviewSession {
  id: number;
  role: string;
  difficulty: string;
  transcript: TranscriptTurn[];
  score: number;
  feedback: {
    status: string;
    language?: string;
    category_scores: Array<{ category: string; score: number }>;
    summary?: string;
  };
  created_at?: string;
}

type VoiceStatus = 'idle' | 'listening' | 'transcribing' | 'error';

function formatElapsed(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, '0')}`;
}

export const MockInterviewPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();

  const [role, setRole] = useState('Software Development Engineer');
  const [difficulty, setDifficulty] = useState('Medium');
  const [language, setLanguage] = useState<'auto' | 'en' | 'hi' | 'mr' | 'hinglish'>('auto');
  const [session, setSession] = useState<InterviewSession | null>(null);
  const [answerText, setAnswerText] = useState('');

  // Voice recording & transcription state
  const [voiceStatus, setVoiceStatus] = useState<VoiceStatus>('idle');
  const [interimText, setInterimText] = useState('');
  const [voiceNotice, setVoiceNotice] = useState<string | null>(null);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [hasRetryableAttempt, setHasRetryableAttempt] = useState(false);

  // Refs for clean async lifecycle (no stale closures or duplicate listeners)
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const animFrameRef = useRef<number | null>(null);
  const timerRef = useRef<number | null>(null);
  const restartTimeoutRef = useRef<number | null>(null);

  const userStoppedRef = useRef(true);
  const useAudioFallbackRef = useRef(false);
  const hadSpeechAudioRef = useRef(false);
  const preAttemptAnswerRef = useRef('');
  const committedBaseRef = useRef('');
  const cycleFinalRef = useRef('');
  const interimTextRef = useRef('');
  const answerTextRef = useRef('');

  useEffect(() => {
    answerTextRef.current = answerText;
  }, [answerText]);

  useEffect(() => {
    interimTextRef.current = interimText;
  }, [interimText]);

  const { data: history = [] } = useQuery<InterviewSession[]>({
    queryKey: ['interview-history'],
    queryFn: () => apiFetch<InterviewSession[]>('/interviews/history'),
  });

  const currentIdx = session ? session.transcript.findIndex((t) => t.answer === null) : -1;

  const cleanupHardware = useCallback(() => {
    if (restartTimeoutRef.current !== null) {
      window.clearTimeout(restartTimeoutRef.current);
      restartTimeoutRef.current = null;
    }
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (animFrameRef.current !== null) {
      cancelAnimationFrame(animFrameRef.current);
      animFrameRef.current = null;
    }
    if (recognitionRef.current) {
      const rec = recognitionRef.current;
      rec.onresult = null;
      rec.onerror = null;
      rec.onend = null;
      try {
        rec.abort();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    if (mediaRecorderRef.current) {
      const mr = mediaRecorderRef.current;
      mr.ondataavailable = null;
      mr.onstop = null;
      if (mr.state !== 'inactive') {
        try {
          mr.stop();
        } catch {
          // ignore
        }
      }
      mediaRecorderRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((tr) => {
        tr.onended = null;
        tr.stop();
      });
      mediaStreamRef.current = null;
    }
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    analyserRef.current = null;
  }, []);

  const transcribeRecordedBlob = useCallback(
    async (blob: Blob, questionPrompt: string) => {
      if (blob.size < 400) {
        setVoiceStatus('idle');
        return;
      }
      setVoiceStatus('transcribing');
      setVoiceError(null);
      setVoiceNotice('Transcribing spoken answer with Gemini...');
      try {
        const form = new FormData();
        form.append('audio', blob, 'interview-answer.webm');
        form.append('language', language);
        form.append('question', questionPrompt);

        const token = localStorage.getItem('placeiq_access_token');
        const res = await fetch(`${getApiBase()}/interviews/transcribe`, {
          method: 'POST',
          headers: {
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          body: form,
        });

        if (!res.ok) {
          let errMsg = 'Unable to transcribe recorded audio.';
          try {
            const parsed = await res.json();
            if (parsed?.message) errMsg = parsed.message;
          } catch {
            // fallback
          }
          throw new Error(errMsg);
        }

        const data = (await res.json()) as { transcript?: string; detected_language?: string };
        const transcribed = (data.transcript || '').trim();
        if (transcribed) {
          const merged = mergeTranscriptSegment(preAttemptAnswerRef.current, transcribed);
          committedBaseRef.current = merged;
          setAnswerText(merged);
          setVoiceNotice('Audio transcribed cleanly. Review or edit before submitting.');
        } else {
          setVoiceNotice('No clear speech detected in recording. Please speak closer to your mic and retry.');
        }
        setVoiceStatus('idle');
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Transcription failed.';
        setVoiceError(msg);
        setVoiceStatus('error');
      }
    },
    [language]
  );

  const stopRecording = useCallback(
    (transcribeFallback = true) => {
      userStoppedRef.current = true;
      if (restartTimeoutRef.current !== null) {
        window.clearTimeout(restartTimeoutRef.current);
        restartTimeoutRef.current = null;
      }
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
      if (animFrameRef.current !== null) {
        cancelAnimationFrame(animFrameRef.current);
        animFrameRef.current = null;
      }

      // Flush any finalized or tail interim text captured so far
      const pendingTail = interimTextRef.current.trim();
      if (recognitionRef.current) {
        const rec = recognitionRef.current;
        rec.onresult = null;
        rec.onerror = null;
        rec.onend = null;
        try {
          rec.stop();
        } catch {
          // ignore
        }
        recognitionRef.current = null;
      }
      if (cycleFinalRef.current) {
        committedBaseRef.current = mergeTranscriptSegment(committedBaseRef.current, cycleFinalRef.current);
        cycleFinalRef.current = '';
      }
      if (pendingTail && !useAudioFallbackRef.current) {
        const withTail = mergeTranscriptSegment(committedBaseRef.current, pendingTail);
        committedBaseRef.current = withTail;
        setAnswerText(withTail);
      }
      setInterimText('');

      const recorder = mediaRecorderRef.current;
      const micActiveOrNoAnalyser = hadSpeechAudioRef.current || !analyserRef.current;
      const shouldTranscribe =
        transcribeFallback &&
        micActiveOrNoAnalyser &&
        (useAudioFallbackRef.current ||
          committedBaseRef.current.trim() === preAttemptAnswerRef.current.trim());
      const questionPrompt = session && currentIdx >= 0 ? session.transcript[currentIdx].question : '';

      const finalizeTracks = () => {
        if (mediaStreamRef.current) {
          mediaStreamRef.current.getTracks().forEach((tr) => {
            tr.onended = null;
            tr.stop();
          });
          mediaStreamRef.current = null;
        }
        if (audioCtxRef.current) {
          void audioCtxRef.current.close().catch(() => {});
          audioCtxRef.current = null;
        }
        analyserRef.current = null;
      };

      if (recorder && recorder.state !== 'inactive') {
        const mimeType = recorder.mimeType || 'audio/webm';
        recorder.onstop = () => {
          const blob = new Blob(audioChunksRef.current, { type: mimeType });
          audioChunksRef.current = [];
          mediaRecorderRef.current = null;
          finalizeTracks();
          if (shouldTranscribe) {
            void transcribeRecordedBlob(blob, questionPrompt);
          } else {
            setVoiceStatus('idle');
          }
        };
        try {
          recorder.stop();
          return;
        } catch {
          mediaRecorderRef.current = null;
        }
      }

      finalizeTracks();
      setVoiceStatus('idle');
    },
    [currentIdx, session, transcribeRecordedBlob]
  );

  // Stop active recording whenever leaving page, starting new session, advancing question, or completing interview
  useEffect(() => {
    return () => {
      userStoppedRef.current = true;
      cleanupHardware();
    };
  }, [cleanupHardware]);

  useEffect(() => {
    if (voiceStatus === 'listening') {
      stopRecording(false);
    }
    setInterimText('');
    setVoiceNotice(null);
    setVoiceError(null);
    setHasRetryableAttempt(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentIdx, session?.id]);

  // Waveform canvas renderer while listening
  useEffect(() => {
    if (voiceStatus !== 'listening') return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    let ctx2d: CanvasRenderingContext2D | null = null;
    try {
      ctx2d = canvas.getContext('2d');
    } catch {
      ctx2d = null;
    }
    if (!ctx2d) return;

    const bars = 26;
    const freqData = new Uint8Array(64);
    const timeData = new Uint8Array(64);

    const draw = () => {
      const { width, height } = canvas;
      ctx2d!.clearRect(0, 0, width, height);
      const analyser = analyserRef.current;
      if (analyser) {
        analyser.getByteFrequencyData(freqData);
        analyser.getByteTimeDomainData(timeData);
        let sumSq = 0;
        for (let i = 0; i < timeData.length; i += 1) {
          const norm = (timeData[i] - 128) / 128;
          sumSq += norm * norm;
        }
        const rms = Math.sqrt(sumSq / timeData.length);
        if (rms > 0.025) {
          hadSpeechAudioRef.current = true;
        }
      }

      const barW = Math.max(4, Math.floor((width - (bars - 1) * 3) / bars));
      const step = Math.max(1, Math.floor(freqData.length / bars));
      for (let i = 0; i < bars; i += 1) {
        const val = freqData[i * step] || 0;
        const barH = Math.max(5, Math.round((val / 255) * (height - 10)) + 3);
        const x = i * (barW + 3);
        const y = Math.round((height - barH) / 2);
        ctx2d!.fillStyle = val > 90 ? '#C8173F' : '#111111';
        ctx2d!.fillRect(x, y, barW, barH);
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
  }, [voiceStatus]);

  const startRecording = async (baseOverride?: string) => {
    if (voiceStatus === 'listening' || voiceStatus === 'transcribing') return;
    setVoiceError(null);
    setVoiceNotice(null);
    setInterimText('');
    setElapsedSec(0);

    const startingText = baseOverride !== undefined ? baseOverride : answerTextRef.current;
    preAttemptAnswerRef.current = startingText;
    committedBaseRef.current = startingText;
    cycleFinalRef.current = '';
    hadSpeechAudioRef.current = false;
    useAudioFallbackRef.current = false;
    setHasRetryableAttempt(true);

    if (!navigator.mediaDevices?.getUserMedia) {
      setVoiceError('Microphone capture is not supported in this browser. Please type your answer below.');
      setVoiceStatus('error');
      return;
    }

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
    } catch (err) {
      const msg = mapMicrophoneError(err);
      setVoiceError(msg);
      setVoiceStatus('error');
      showToast(msg, 'error');
      return;
    }

    mediaStreamRef.current = stream;
    userStoppedRef.current = false;
    setVoiceStatus('listening');

    // Monitor hardware mic disconnection
    stream.getAudioTracks().forEach((track) => {
      track.onended = () => {
        if (!userStoppedRef.current) {
          setVoiceError('Microphone was disconnected. Your captured text was preserved — reconnect and click Retry.');
          stopRecording(false);
          setVoiceStatus('error');
        }
      };
    });

    // AudioContext analyser for real-time waveform
    try {
      const AudioCtx =
        window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const audioCtx = new AudioCtx();
      audioCtxRef.current = audioCtx;
      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 128;
      source.connect(analyser);
      analyserRef.current = analyser;
    } catch {
      // Waveform unavailable; recording still works
    }

    // Simultaneous MediaRecorder for universal Gemini Audio fallback
    audioChunksRef.current = [];
    if (typeof MediaRecorder !== 'undefined') {
      try {
        const mimeType = pickSupportedAudioMimeType();
        const mr = new MediaRecorder(stream, { mimeType });
        mr.ondataavailable = (ev) => {
          if (ev.data && ev.data.size > 0) {
            audioChunksRef.current.push(ev.data);
          }
        };
        mr.start(500);
        mediaRecorderRef.current = mr;
      } catch {
        mediaRecorderRef.current = null;
      }
    }

    timerRef.current = window.setInterval(() => {
      setElapsedSec((s) => s + 1);
    }, 1000);

    const SpeechRecCtor = getSpeechRecognitionConstructor();
    if (!SpeechRecCtor) {
      useAudioFallbackRef.current = true;
      setVoiceNotice('Recording audio for Gemini transcription — speak clearly and click Stop Recording when finished.');
      return;
    }

    const launchRecognitionCycle = () => {
      if (userStoppedRef.current || useAudioFallbackRef.current) return;
      const rec = new SpeechRecCtor();
      rec.continuous = true;
      rec.interimResults = true;
      rec.maxAlternatives = 1;
      rec.lang = getSpeechLocaleForLanguage(language);
      cycleFinalRef.current = '';

      rec.onresult = (event) => {
        if (userStoppedRef.current) return;
        const { finalText, interimText: partial } = extractRecognitionSegments(event.results);
        cycleFinalRef.current = finalText;
        const combined = mergeTranscriptSegment(committedBaseRef.current, finalText);
        setAnswerText(combined);
        setInterimText(partial);
      };

      rec.onerror = (ev) => {
        const mapped = mapSpeechError(ev?.error || 'unknown');
        if (mapped.ignore) return;
        if (mapped.fatal) {
          setVoiceError(mapped.message);
          stopRecording(false);
          setVoiceStatus('error');
          return;
        }
        if (mapped.useAudioFallback) {
          useAudioFallbackRef.current = true;
          setVoiceNotice(mapped.message);
          if (recognitionRef.current === rec) {
            rec.onresult = null;
            rec.onerror = null;
            rec.onend = null;
            try {
              rec.stop();
            } catch {
              // ignore
            }
            recognitionRef.current = null;
          }
        }
      };

      rec.onend = () => {
        if (recognitionRef.current === rec) {
          recognitionRef.current = null;
        }
        if (cycleFinalRef.current) {
          committedBaseRef.current = mergeTranscriptSegment(committedBaseRef.current, cycleFinalRef.current);
          cycleFinalRef.current = '';
          setAnswerText(committedBaseRef.current);
        }
        setInterimText('');
        // Restart seamlessly if user merely paused and hasn't clicked Stop
        if (!userStoppedRef.current && !useAudioFallbackRef.current) {
          restartTimeoutRef.current = window.setTimeout(() => {
            launchRecognitionCycle();
          }, 150);
        }
      };

      recognitionRef.current = rec;
      try {
        rec.start();
      } catch {
        useAudioFallbackRef.current = true;
        setVoiceNotice('Browser speech restarted into Gemini Audio fallback mode.');
      }
    };

    launchRecognitionCycle();
  };

  const retryVoiceInput = () => {
    const restored = preAttemptAnswerRef.current;
    if (voiceStatus === 'listening') {
      stopRecording(false);
    }
    setAnswerText(restored);
    committedBaseRef.current = restored;
    setVoiceError(null);
    setInterimText('');
    window.setTimeout(() => {
      void startRecording(restored);
    }, 120);
  };

  const startMut = useMutation({
    mutationFn: () =>
      apiFetch<InterviewSession>('/interviews/start', {
        method: 'POST',
        body: JSON.stringify({ role, difficulty, language }),
      }),
    onSuccess: (data) => {
      if (voiceStatus === 'listening') stopRecording(false);
      setSession(data);
      setAnswerText('');
      preAttemptAnswerRef.current = '';
      committedBaseRef.current = '';
      setVoiceError(null);
      setVoiceNotice(null);
      showToast('Mock interview started! Answer Question 1 below.', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const answerMut = useMutation({
    mutationFn: (submittedAnswer: string) =>
      apiFetch<InterviewSession>(`/interviews/${session!.id}/answer`, {
        method: 'POST',
        body: JSON.stringify({
          question_index: currentIdx,
          answer: submittedAnswer,
          language,
        }),
      }),
    onSuccess: (updated) => {
      setSession(updated);
      setAnswerText('');
      preAttemptAnswerRef.current = '';
      committedBaseRef.current = '';
      setHasRetryableAttempt(false);
      setVoiceNotice(null);
      setVoiceError(null);
      qc.invalidateQueries({ queryKey: ['interview-history'] });
      if (updated.feedback.status === 'completed') {
        showToast(`Interview completed! Final Score: ${updated.score}/10`, 'success');
      }
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const handleAnswerChange = (val: string) => {
    setAnswerText(val);
    if (voiceStatus !== 'listening') {
      committedBaseRef.current = val;
    }
  };

  const handleSubmitAnswer = () => {
    if (voiceStatus === 'listening' || voiceStatus === 'transcribing' || answerMut.isPending) return;
    const clean = answerText.trim();
    if (clean.length < 5) {
      showToast('Please provide a complete spoken or typed answer before submitting.', 'error');
      return;
    }
    answerMut.mutate(clean);
  };

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">AI Mock Interview Studio</h1>
          <p className="text-sm text-muted mt-1">
            Role-specific Technical, Behavioral &amp; HR rounds with multilingual voice input, instant scoring (1–10), and follow-up probes.
          </p>
        </div>
        <Badge variant="highlight">Gemini AI Interview Engine</Badge>
      </div>

      <Card warm className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-end">
        <div className="sm:col-span-4">
          <Input label="Target Role" value={role} onChange={(e) => setRole(e.target.value)} />
        </div>
        <div className="sm:col-span-3">
          <Select
            label="Difficulty"
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            options={[
              { value: 'Easy', label: 'Easy (Foundations)' },
              { value: 'Medium', label: 'Medium (Campus Standard)' },
              { value: 'Hard', label: 'Hard (Product / SDE-1)' },
            ]}
          />
        </div>
        <div className="sm:col-span-3">
          <Select
            label="Interview Language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as typeof language)}
            options={INTERVIEW_LANGUAGES.map((l) => ({ value: l.code, label: l.label }))}
          />
        </div>
        <div className="sm:col-span-2">
          <Button
            variant="primary"
            className="w-full"
            loading={startMut.isPending}
            onClick={() => startMut.mutate()}
            icon={<Bot className="w-4 h-4" />}
          >
            Start
          </Button>
        </div>
      </Card>

      {session && (
        <div className="flex flex-col gap-5">
          {/* Active Question */}
          {currentIdx >= 0 ? (
            <Card className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Badge variant="accent">
                  Question {currentIdx + 1} of {session.transcript.length} ·{' '}
                  {session.transcript[currentIdx].category}
                </Badge>
                <div className="flex items-center gap-2">
                  <Badge variant="neutral">
                    {INTERVIEW_LANGUAGES.find((l) => l.code === language)?.code.toUpperCase() || 'AUTO'}
                  </Badge>
                  <Badge variant="neutral">Current Avg: {session.score}/10</Badge>
                </div>
              </div>

              <h2 className="text-xl font-display font-extrabold">
                {session.transcript[currentIdx].question}
              </h2>

              <Textarea
                label="Your Response (Speak or Type — Editable Before Submit)"
                value={answerText}
                onChange={(e) => handleAnswerChange(e.target.value)}
                placeholder="Click Start Recording to speak your answer, or type directly here..."
                rows={4}
              />

              {/* Live Voice Status, Waveform & Interim vs Final Differentiation */}
              {(voiceStatus !== 'idle' || interimText || voiceNotice || voiceError) && (
                <div className="p-3 rounded-[14px] bg-surface-warm nb-border flex flex-col gap-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="inline-flex items-center gap-2 text-xs font-display font-bold">
                      {voiceStatus === 'listening' ? (
                        <>
                          <Volume2 className="w-4 h-4 text-accent animate-pulse" />
                          <span>Listening ({formatElapsed(elapsedSec)})</span>
                        </>
                      ) : voiceStatus === 'transcribing' ? (
                        <>
                          <Loader2 className="w-4 h-4 text-accent animate-spin" />
                          <span>Processing Audio...</span>
                        </>
                      ) : voiceStatus === 'error' ? (
                        <span className="text-danger">Voice Input Issue</span>
                      ) : (
                        <span>Voice Status</span>
                      )}
                    </div>
                    <Badge
                      variant={
                        voiceStatus === 'listening'
                          ? 'accent'
                          : voiceStatus === 'transcribing'
                          ? 'highlight'
                          : voiceStatus === 'error'
                          ? 'danger'
                          : 'neutral'
                      }
                    >
                      {voiceStatus === 'listening'
                        ? 'LIVE MIC'
                        : voiceStatus === 'transcribing'
                        ? 'TRANSCRIBING'
                        : voiceStatus === 'error'
                        ? 'ERROR'
                        : 'READY'}
                    </Badge>
                  </div>

                  {voiceStatus === 'listening' && (
                    <canvas
                      ref={canvasRef}
                      width={420}
                      height={44}
                      aria-label="Mock interview live audio waveform"
                      className="w-full h-[44px] rounded-[10px] bg-surface nb-border"
                    />
                  )}

                  {interimText && (
                    <div className="text-xs px-2.5 py-1.5 rounded-[10px] bg-surface nb-border text-muted italic">
                      <strong>Hearing (Interim):</strong> {interimText}
                    </div>
                  )}

                  {voiceNotice && !voiceError && (
                    <div className="text-xs text-muted font-semibold">{voiceNotice}</div>
                  )}

                  {voiceError && (
                    <div className="text-xs px-2.5 py-2 rounded-[10px] bg-[#FEE2E2] text-[#7F1D1D] nb-border font-semibold">
                      {voiceError}
                    </div>
                  )}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  {voiceStatus === 'listening' ? (
                    <Button
                      type="button"
                      variant="danger"
                      size="sm"
                      onClick={() => stopRecording(true)}
                      icon={<Square className="w-4 h-4" />}
                    >
                      Stop Recording
                    </Button>
                  ) : (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      disabled={voiceStatus === 'transcribing' || answerMut.isPending}
                      onClick={() => void startRecording()}
                      icon={<Mic className="w-4 h-4" />}
                    >
                      Start Recording
                    </Button>
                  )}

                  {(hasRetryableAttempt || voiceStatus === 'error') && voiceStatus !== 'transcribing' && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={retryVoiceInput}
                      icon={<RotateCcw className="w-4 h-4" />}
                    >
                      Retry
                    </Button>
                  )}
                </div>

                <Button
                  type="button"
                  variant="primary"
                  disabled={
                    answerText.trim().length < 5 ||
                    voiceStatus === 'listening' ||
                    voiceStatus === 'transcribing' ||
                    answerMut.isPending
                  }
                  loading={answerMut.isPending}
                  onClick={handleSubmitAnswer}
                  icon={<Send className="w-4 h-4" />}
                >
                  {voiceStatus === 'listening'
                    ? 'Stop Recording to Submit'
                    : voiceStatus === 'transcribing'
                    ? 'Transcribing...'
                    : 'Submit & Evaluate Answer'}
                </Button>
              </div>
            </Card>
          ) : (
            <Card warm className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <Badge variant="success">Interview Complete</Badge>
                  <h2 className="text-2xl font-display font-extrabold mt-2">
                    Overall Score: {session.score} / 10
                  </h2>
                  <p className="text-sm text-muted">{session.feedback.summary}</p>
                </div>
              </div>
              {session.feedback.category_scores.length > 0 && (
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={session.feedback.category_scores}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                      <XAxis dataKey="category" />
                      <YAxis domain={[0, 10]} />
                      <Tooltip />
                      <Bar dataKey="score" name="Score / 10" fill="#C8173F" stroke="#111111" strokeWidth={2} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          )}

          {/* Evaluated Turns */}
          {session.transcript
            .filter((t) => t.evaluation)
            .map((t) => (
              <Card key={t.index} className="flex flex-col gap-2.5">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="highlight">
                    Q{t.index + 1} · {t.category}
                  </Badge>
                  <Badge variant={t.evaluation!.score >= 7 ? 'success' : 'warning'}>
                    Score: {t.evaluation!.score} / 10
                  </Badge>
                </div>
                <div className="font-display font-bold text-sm">{t.question}</div>
                <div className="text-xs bg-surface-warm p-3 rounded-[12px] nb-border">
                  <strong>Your Answer:</strong> {t.answer}
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-[12px] bg-[#DCFCE7] text-[#14532D] nb-border">
                    <strong>Strengths:</strong> {t.evaluation!.strengths.join(' ')}
                  </div>
                  <div className="p-3 rounded-[12px] bg-[#FEF3C7] text-[#78350F] nb-border">
                    <strong>Improvements:</strong> {t.evaluation!.improvements.join(' ')}
                  </div>
                </div>
                <div className="text-xs p-3 rounded-[12px] bg-surface-warm nb-border flex flex-col gap-1.5">
                  <div>
                    <strong className="inline-flex items-center gap-1">
                      <Sparkles className="w-3.5 h-3.5 text-accent" /> Better Sample Answer:
                    </strong>{' '}
                    {t.evaluation!.sample_answer}
                  </div>
                  {t.evaluation!.follow_up_question && (
                    <div>
                      <strong>Follow-Up Question:</strong> {t.evaluation!.follow_up_question}
                    </div>
                  )}
                  <div className="text-[11px] text-muted">Engine: {t.evaluation!.engine}</div>
                </div>
              </Card>
            ))}
        </div>
      )}

      {/* History */}
      {history.length > 0 && (
        <Card>
          <h2 className="text-lg font-display font-extrabold mb-3">Past Mock Interview Reports</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {history.map((h) => (
              <button
                key={h.id}
                type="button"
                onClick={() => setSession(h)}
                className="text-left p-3.5 rounded-card bg-surface-warm nb-interactive flex flex-col gap-1"
              >
                <div className="flex items-center justify-between">
                  <span className="font-display font-bold text-sm truncate">{h.role}</span>
                  <Badge variant="highlight">{h.score}/10</Badge>
                </div>
                <span className="text-xs text-muted">
                  {h.difficulty} · {h.feedback?.status || 'saved'}
                </span>
              </button>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};
