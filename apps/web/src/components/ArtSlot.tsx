import { LivingSky } from './LivingSky';
/**
 * Named illustration slots. Final artwork will replace the placeholder files;
 * swapping art is a one-line change here (or drop a file with the same name
 * into apps/web/public/art). See docs/ART_SLOTS.md for sizes and intent.
 */
export const ART: Record<string, { src: string; alt: string; ratio: string }> = {
  'hero-atlas': { src: '/assets/art/hero-atlas.webp', alt: 'Engraved celestial atlas', ratio: '4 / 3' },
  'onboarding-sky': { src: '/assets/art/onboarding-sky.webp', alt: 'Night sky over an observatory', ratio: '16 / 9' },
  'chart-frame': { src: '/assets/art/chart-frame.webp', alt: '', ratio: '1 / 1' },
  'astrologer-portrait': { src: '/assets/art/astrologer-portrait.webp', alt: 'The astrologer', ratio: '1 / 1' },
  'compat-emblem': { src: '/assets/art/compat-emblem.webp', alt: 'Two interlocking orbits', ratio: '1 / 1' },
  'empty-state': { src: '/assets/art/empty-state.webp', alt: '', ratio: '3 / 2' },
};

export function ArtSlot({ slot, className, decorative }: { slot: keyof typeof ART | string; className?: string; decorative?: boolean }) {
  const art = ART[slot];
  if (!art) return null;
  return (
    <figure className={`art-slot ${className ?? ''}`} style={{ aspectRatio: art.ratio }} data-slot={slot}>
      <img src={art.src} alt={decorative ? '' : art.alt} loading="lazy" />
      {(slot === "hero-atlas" || slot === "onboarding-sky") && <LivingSky />}
    </figure>
  );
}
