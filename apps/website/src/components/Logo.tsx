import { cn } from './ui';

export function Logo({ className, light }: { className?: string; light?: boolean }) {
  return (
    <span className={cn('inline-flex items-center gap-2 font-bold tracking-tight', className)}>
      <svg viewBox="0 0 64 64" className="size-8" aria-hidden>
        <rect width="64" height="64" rx="16" fill={light ? '#ffffff' : '#0A1F44'} />
        <path
          d="M20 40c3 4 7 6 12 6 7 0 12-4 12-10 0-5-3-8-10-9l-5-1c-3-1-4-2-4-4 0-2 2-4 6-4 3 0 6 1 8 4l5-4c-3-4-8-6-13-6-7 0-12 4-12 10 0 5 3 8 9 9l5 1c4 1 5 2 5 4 0 3-3 4-6 4-4 0-7-2-9-5z"
          fill="#00B8F0"
        />
      </svg>
      <span className={cn('text-xl', light ? 'text-white' : 'text-navy')}>Saathi</span>
    </span>
  );
}
