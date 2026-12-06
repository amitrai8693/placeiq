import React, { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Badge, Card, Skeleton } from '../ui';
import { apiFetch, getApiBase } from '../../lib/api';

export interface AlumniVideoItem {
  id: number;
  alumni_name: string;
  batch_label: string;
  current_company: string;
  current_designation: string;
  video_type: 'mp4' | 'uploaded' | 'youtube' | 'vimeo';
  video_url: string;
  embed_url: string;
  poster_url: string;
  background_image_url: string;
  display_order: number;
  is_featured: boolean;
  is_active: boolean;
  source_url: string;
  source_title: string;
}

interface AlumniVideosResponse {
  campus_background_url: string;
  items: AlumniVideoItem[];
}

const DEFAULT_CAMPUS_BG = 'https://www.timscdrmumbai.in/Infra/Image.jpg.jpeg';
const SLIDE_INTERVAL_MS = 14_000;

function resolveVideoSrc(rawUrl: string): string {
  if (!rawUrl) return '';
  if (rawUrl.startsWith('/api/')) {
    const origin = getApiBase().replace(/\/api\/v1\/?$/, '');
    return `${origin}${rawUrl}`;
  }
  return rawUrl;
}

export const MeetOurAlumniShowcase: React.FC = () => {
  const { data, isLoading } = useQuery<AlumniVideosResponse>({
    queryKey: ['timscdr-alumni-videos'],
    queryFn: () => apiFetch<AlumniVideosResponse>('/timscdr/alumni-videos'),
  });

  const videos = data?.items ?? [];
  const [activeIndex, setActiveIndex] = useState(0);
  const [fading, setFading] = useState(false);
  const [isVisible, setIsVisible] = useState(true);

  const sectionRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (activeIndex >= videos.length && videos.length > 0) {
      setActiveIndex(0);
    }
  }, [videos.length, activeIndex]);

  // Pause outside visible viewport and resume automatically when visible
  useEffect(() => {
    const el = sectionRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') {
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        if (entry) {
          setIsVisible(entry.isIntersecting);
        }
      },
      { threshold: 0.2 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const activeVideo = videos[activeIndex] ?? null;

  // Enforce muted inline autoplay & viewport pause/resume on HTML5 <video>
  useEffect(() => {
    const vid = videoRef.current;
    if (!vid) return;
    vid.muted = true;
    vid.defaultMuted = true;
    try {
      if (isVisible) {
        const res = vid.play();
        if (res && typeof res.catch === 'function') {
          void res.catch(() => {
            // Autoplay may be deferred in headless/restricted environments
          });
        }
      } else if (typeof vid.pause === 'function') {
        vid.pause();
      }
    } catch {
      // jsdom or restricted media environment
    }
  }, [isVisible, activeVideo?.id]);

  // Automatic smooth fade transition between multiple alumni videos
  useEffect(() => {
    if (!isVisible || videos.length <= 1) return;
    const timer = window.setInterval(() => {
      setFading(true);
      window.setTimeout(() => {
        setActiveIndex((prev) => (prev + 1) % videos.length);
        setFading(false);
      }, 320);
    }, SLIDE_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [isVisible, videos.length]);

  if (isLoading) {
    return <Skeleton className="h-[460px] w-full rounded-panel" />;
  }

  if (!activeVideo) {
    return (
      <Card className="p-6 text-center">
        <h2 className="text-xl font-display font-extrabold">Meet Our Alumni</h2>
        <p className="text-xs text-muted mt-1">
          No verified alumni videos are currently published. Authorized administrators can add official alumni videos in the Admin Control Panel.
        </p>
      </Card>
    );
  }

  const bgImage = activeVideo.background_image_url || data?.campus_background_url || DEFAULT_CAMPUS_BG;
  const isIframe = activeVideo.video_type === 'youtube' || activeVideo.video_type === 'vimeo';

  return (
    <section
      ref={sectionRef}
      aria-label="Meet Our Alumni"
      className="relative rounded-panel nb-border nb-shadow-md overflow-hidden bg-surface"
    >
      {/* Campus background presentation behind the framed alumni video */}
      <div
        className="relative px-4 py-7 sm:px-8 sm:py-10 bg-cover bg-center"
        style={{ backgroundImage: `url("${bgImage}")` }}
      >
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-gradient-to-b from-white/55 via-black/15 to-black/40 backdrop-blur-[1px]"
        />

        <div className="relative z-10 flex flex-col items-center gap-5">
          {/* Subtle section title */}
          <div className="w-full max-w-[660px] flex flex-wrap items-center justify-between gap-2">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-pill bg-surface/95 nb-border nb-shadow-sm">
              <span className="font-display font-extrabold text-sm sm:text-base text-ink">
                Meet Our Alumni
              </span>
            </div>
            <Badge variant="highlight">TIMSCDR Official Showcase</Badge>
          </div>

          {/* Centered thick white rounded frame matching TIMSCDR visual reference */}
          <div
            className={`w-full max-w-[660px] aspect-[16/10] rounded-[28px] sm:rounded-[34px] border-[8px] sm:border-[10px] border-white bg-white shadow-[0_28px_65px_rgba(0,0,0,0.42)] overflow-hidden relative transition-opacity duration-300 ${
              fading ? 'opacity-25' : 'opacity-100'
            }`}
          >
            <div className="w-full h-full rounded-[20px] sm:rounded-[24px] overflow-hidden bg-[#f1f5f9] relative">
              {isIframe ? (
                isVisible ? (
                  <iframe
                    key={activeVideo.id}
                    src={activeVideo.embed_url}
                    title={`${activeVideo.alumni_name} — Alumni Video`}
                    allow="autoplay; encrypted-media; picture-in-picture"
                    referrerPolicy="strict-origin-when-cross-origin"
                    className="w-full h-full border-0 pointer-events-none scale-[1.03]"
                  />
                ) : (
                  <img
                    src={activeVideo.poster_url || bgImage}
                    alt={activeVideo.alumni_name}
                    className="w-full h-full object-cover object-top"
                  />
                )
              ) : (
                <video
                  key={activeVideo.id}
                  ref={videoRef}
                  src={resolveVideoSrc(activeVideo.video_url)}
                  poster={activeVideo.poster_url || undefined}
                  autoPlay
                  muted
                  loop
                  playsInline
                  preload="metadata"
                  aria-label={`${activeVideo.alumni_name} alumni video`}
                  className="w-full h-full object-cover object-top block"
                />
              )}
            </div>
          </div>

          {/* Subtle Alumni Metadata cleanly below frame (never covering face) */}
          <div
            className={`w-full max-w-[660px] rounded-[18px] bg-surface/95 backdrop-blur-sm nb-border nb-shadow-sm px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 transition-opacity duration-300 ${
              fading ? 'opacity-40' : 'opacity-100'
            }`}
          >
            <div className="min-w-0 flex-1">
              <div className="font-display font-extrabold text-base sm:text-lg text-ink truncate">
                {activeVideo.alumni_name}
              </div>
              <div className="text-xs sm:text-sm text-muted font-semibold truncate">
                {[activeVideo.current_designation, activeVideo.current_company].filter(Boolean).join(' · ') ||
                  'TIMSCDR Alumni'}
              </div>
            </div>

            <div className="flex items-center gap-2.5 shrink-0">
              <Badge variant="highlight">{activeVideo.batch_label}</Badge>
              {videos.length > 1 && (
                <div className="flex items-center gap-1.5" aria-hidden="true">
                  {videos.map((v, idx) => (
                    <span
                      key={v.id}
                      className={`h-2 rounded-full transition-all duration-300 ${
                        idx === activeIndex ? 'w-5 bg-accent' : 'w-2 bg-ink/25'
                      }`}
                    />
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
