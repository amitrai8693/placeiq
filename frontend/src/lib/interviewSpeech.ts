/**
 * Speech recognition, deduplication, MIME selection, and error mapping utilities
 * for PlaceIQ Mock Interview Voice Input.
 */

export interface InterviewLanguageOption {
  code: 'auto' | 'en' | 'hi' | 'mr' | 'hinglish';
  label: string;
  speechLang: string;
}

export const INTERVIEW_LANGUAGES: InterviewLanguageOption[] = [
  { code: 'auto', label: 'Auto Detect (EN / HI / MR / Hinglish)', speechLang: 'en-IN' },
  { code: 'en', label: 'English', speechLang: 'en-IN' },
  { code: 'hi', label: 'Hindi (हिन्दी)', speechLang: 'hi-IN' },
  { code: 'mr', label: 'Marathi (मराठी)', speechLang: 'mr-IN' },
  { code: 'hinglish', label: 'Hinglish', speechLang: 'en-IN' },
];

export function getSpeechLocaleForLanguage(code: string): string {
  const found = INTERVIEW_LANGUAGES.find((l) => l.code === code);
  return found ? found.speechLang : 'en-IN';
}

export interface SpeechRecognitionAlternativeLike {
  transcript: string;
  confidence?: number;
}

export interface SpeechRecognitionResultLike {
  isFinal: boolean;
  length: number;
  [index: number]: SpeechRecognitionAlternativeLike;
}

export interface SpeechRecognitionEventLike {
  resultIndex?: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}

export interface SpeechRecognitionInstance {
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  lang: string;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error?: string; message?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

export function getSpeechRecognitionConstructor(): (new () => SpeechRecognitionInstance) | null {
  if (typeof window === 'undefined') return null;
  const win = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionInstance;
    webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
  };
  return win.SpeechRecognition || win.webkitSpeechRecognition || null;
}

/**
 * Append incoming transcript segment cleanly while eliminating duplicate overlap
 * caused by continuous speech engine restarts.
 */
export function mergeTranscriptSegment(existing: string, incoming: string): string {
  const cleanExisting = existing.trim();
  const cleanIncoming = incoming.replace(/\s+/g, ' ').trim();
  if (!cleanIncoming) return existing;
  if (!cleanExisting) return cleanIncoming;

  const existingWords = cleanExisting.split(' ');
  const incomingWords = cleanIncoming.split(' ');
  const maxOverlap = Math.min(existingWords.length, incomingWords.length, 12);

  let overlapCount = 0;
  for (let k = maxOverlap; k >= 1; k -= 1) {
    const tail = existingWords.slice(-k).join(' ').toLowerCase();
    const head = incomingWords.slice(0, k).join(' ').toLowerCase();
    if (tail === head) {
      overlapCount = k;
      break;
    }
  }

  const remaining = incomingWords.slice(overlapCount).join(' ').trim();
  if (!remaining) return cleanExisting;
  return `${cleanExisting} ${remaining}`.trim();
}

/**
 * Extract separated finalized text and live interim text from SpeechRecognitionResultList.
 */
export function extractRecognitionSegments(results: ArrayLike<SpeechRecognitionResultLike>): {
  finalText: string;
  interimText: string;
} {
  const finals: string[] = [];
  const interims: string[] = [];
  for (let i = 0; i < results.length; i += 1) {
    const res = results[i];
    const transcript = (res?.[0]?.transcript || '').replace(/\s+/g, ' ').trim();
    if (!transcript) continue;
    if (res.isFinal) {
      finals.push(transcript);
    } else {
      interims.push(transcript);
    }
  }
  return {
    finalText: finals.join(' ').trim(),
    interimText: interims.join(' ').trim(),
  };
}

export function pickSupportedAudioMimeType(): string {
  if (typeof MediaRecorder === 'undefined' || typeof MediaRecorder.isTypeSupported !== 'function') {
    return 'audio/webm';
  }
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/mp4',
    'audio/ogg;codecs=opus',
    'audio/ogg',
  ];
  return candidates.find((m) => MediaRecorder.isTypeSupported(m)) || 'audio/webm';
}

export function mapMicrophoneError(err: unknown): string {
  const name = err && typeof err === 'object' && 'name' in err ? String((err as { name: string }).name) : '';
  const msg = err instanceof Error ? err.message : '';
  if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
    return 'Microphone permission denied. Please allow microphone access in your browser settings and click Retry, or type your answer below.';
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return 'No microphone detected. Please connect a microphone and click Retry, or type your answer.';
  }
  if (name === 'NotReadableError' || name === 'TrackStartError') {
    return 'Your microphone is busy or unreadable by another app. Close other apps using the mic and click Retry.';
  }
  if (name === 'SecurityError') {
    return 'Microphone access requires HTTPS or localhost. Please check your browser permissions.';
  }
  return msg || 'Unable to access your microphone. Please check permissions or type your answer.';
}

export function mapSpeechError(code: string): {
  message: string;
  useAudioFallback: boolean;
  fatal: boolean;
  ignore: boolean;
} {
  switch (code) {
    case 'no-speech':
      return {
        message: 'Listening... speak naturally into your microphone.',
        useAudioFallback: false,
        fatal: false,
        ignore: true,
      };
    case 'aborted':
      return {
        message: '',
        useAudioFallback: false,
        fatal: false,
        ignore: true,
      };
    case 'network':
    case 'service-not-allowed':
    case 'language-not-supported':
      return {
        message: 'Browser speech service unavailable — capturing audio for Gemini transcription when you stop.',
        useAudioFallback: true,
        fatal: false,
        ignore: false,
      };
    case 'not-allowed':
      return {
        message: 'Microphone permission denied. Allow microphone access and click Retry.',
        useAudioFallback: false,
        fatal: true,
        ignore: false,
      };
    case 'audio-capture':
      return {
        message: 'Microphone audio capture failed. Check your mic connection and click Retry.',
        useAudioFallback: false,
        fatal: true,
        ignore: false,
      };
    default:
      return {
        message: `Speech recognition notice (${code || 'unknown'}). Audio fallback active.`,
        useAudioFallback: true,
        fatal: false,
        ignore: false,
      };
  }
}
