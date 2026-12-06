import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Card, Skeleton } from '../ui';
import { apiFetch, getApiBase } from '../../lib/api';

export interface AlumniVideoItem {
  id: number;
  alumni_name: string;
  batch_label: string;
  current_company: string;
  current_designation: string;
  video_type: 'mp4' | 'uploaded';
  video_url: string;
  poster_url: string;
  background_image_url?: string;
  display_order: number;
  is_featured: boolean;
  is_active: boolean;
  source_url: string;
  source_title: string;
}

interface AlumniVideosResponse {
  items: AlumniVideoItem[];
}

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
  const { data, isLoading, isError } = useQuery<AlumniVideosResponse>({
    queryKey: ['timscdr-alumni-videos'],
    queryFn: () => apiFetch<AlumniVideosResponse>('/timscdr/alumni-videos'),
  });

  const directVideos = useMemo(
    () =>
      (data?.items ?? []).filter(
        (item) => (item.video_type === 'mp4' || item.video_type === 'uploaded') && Boolean(item.video_url)
      ),
    [data?.items]
  );

  const [failedIds, setFailedIds] = useState<number[]>([]);
  const playableVideos = useMemo(
    () => directVideos.filter((item) => !failedIds.includes(item.id)),
    [directVideos, failedIds]
  );

  const [activeIndex, setActiveIndex] = useState(0);
  const [fading, setFading] = useState(false);
  const [isVisible, setIsVisible] = useState(true);
  const [isBuffering, setIsBuffering] = useState(false);

  const sectionRef = useRef<HTMLElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (activeIndex >= playableVideos.length && playableVideos.length > 0) {
      setActiveIndex(0);
    }
  }, [playableVideos.length, activeIndex]);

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

  const activeVideo = playableVideos[activeIndex] ?? null;

  // Enforce muted inline autoplay and viewport pause/resume on HTML5 <video>
  useEffect(() => {
    const vid = videoRef.current;
    if (!vid || !activeVideo) return;
    vid.muted = true;
    vid.defaultMuted = true;
    try {
      if (isVisible) {
        const res = vid.play();
        if (res && typeof res.catch === 'function') {
          void res.catch(() => {
            // Autoplay may be restricted in non-interactive headless browsers
          });
        }
      } else if (typeof vid.pause === 'function') {
        vid.pause();
      }
    } catch {
      // Safe fallback in test/restricted media runtimes
    }
  }, [isVisible, activeVideo?.id]);

  // Automatically transition smoothly between multiple direct alumni videos
  useEffect(() => {
    if (!isVisible || playableVideos.length <= 1) return;
    const timer = window.setInterval(() => {
      setFading(true);
      window.setTimeout(() => {
        setActiveIndex((prev) => (prev + 1) % playableVideos.length);
        setFading(false);
      }, 300);
    }, SLIDE_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [isVisible, playableVideos.length]);

  if (isLoading) {
    return (
      <section aria-label="Meet Our Alumni" className="flex flex-col gap-3">
        <h2 className="text-xl font-display font-extrabold text-ink">Meet Our Alumni</h2>
        <Skeleton className="w-full max-w-[820px] mx-auto aspect-video rounded-[32px]" />
      </section>
    );
  }

  if (isError || directVideos.length === 0) {
    return (
      <section aria-label="Meet Our Alumni" className="flex flex-col gap-3">
        <h2 className="text-xl font-display font-extrabold text-ink">Meet Our Alumni</h2>
        <Card className="p-6 text-center">
          <p className="text-sm text-muted">
            {isError
              ? 'Unable to load alumni videos right now. Please try refreshing the page.'
              : 'No alumni videos are currently published. Authorized administrators can upload MP4 videos in the Admin Control Panel.'}
          </p>
        </Card>
      </section>
    );
  }

  const handleVideoError = () => {
    if (!activeVideo) return;
    setIsBuffering(false);
    setFailedIds((prev) => (prev.includes(activeVideo.id) ? prev : [...prev, activeVideo.id]));
    setActiveIndex(0);
  };

  return (
    <section ref={sectionRef} aria-label="Meet Our Alumni" className="flex flex-col gap-3">
      <h2 className="text-xl font-display font-extrabold text-ink">Meet Our Alumni</h2>

      {/* Centered central video frame with thick white rounded border, black sides, and subtle shadow */}
      <div
        className={`w-full max-w-[820px] mx-auto aspect-video rounded-[28px] sm:rounded-[34px] border-[8px] sm:border-[10px] border-white bg-white shadow-[0_20px_50px_rgba(15,23,42,0.18)] overflow-hidden transition-opacity duration-300 ${
          fading ? 'opacity-25' : 'opacity-100'
        }`}
      >
        <div className="w-full h-full rounded-[20px] sm:rounded-[24px] overflow-hidden bg-black flex items-center justify-center relative">
          {activeVideo ? (
            <>
              {isBuffering && (
                <div
                  aria-live="polite"
                  className="pointer-events-none absolute inset-0 flex items-center justify-center bg-black/50 text-xs font-medium text-white/80 z-10"
                >
                  Loading alumni video...
                </div>
              )}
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
                onLoadStart={() => setIsBuffering(true)}
                onLoadedData={() => setIsBuffering(false)}
                onCanPlay={() => setIsBuffering(false)}
                onError={handleVideoError}
                className="w-full h-full object-contain block bg-black"
              />
            </>
          ) : (
            <div className="px-6 text-center text-sm text-white/80">
              Alumni video could not be played in this browser or is temporarily unavailable.
            </div>
          )}
        </div>
      </div>
    </section>
  );
};
