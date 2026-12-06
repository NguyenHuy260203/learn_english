export interface SkeletonProps {
  className?: string;
}

export function Skeleton({ className = "" }: SkeletonProps) {
  return (
    <div
      className={`relative overflow-hidden rounded-md bg-slate-200 ${className}`}
      role="status"
      aria-label="Đang tải"
      aria-live="polite"
    >
      <span
        className="absolute inset-0 -translate-x-full animate-shimmer bg-gradient-to-r from-transparent via-white/60 to-transparent"
        aria-hidden="true"
      />
    </div>
  );
}

export default Skeleton;
