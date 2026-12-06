import type { HTMLAttributes } from "react";

export interface BadgeProps
  extends HTMLAttributes<HTMLSpanElement> {
  tone?: "amber" | "green" | "teal" | "red" | "gray";
}

const toneClasses: Record<NonNullable<BadgeProps["tone"]>, string> = {
  amber: "bg-amber-50 text-amber-800 ring-amber-200",
  green: "bg-green-50 text-green-800 ring-green-200",
  teal: "bg-primary-50 text-primary-800 ring-primary-200",
  red: "bg-red-50 text-red-700 ring-red-200",
  gray: "bg-slate-100 text-slate-700 ring-slate-200",
};

export function Badge({ tone = "gray", className = "", children, ...props }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${toneClasses[tone]} ${className}`}
      {...props}
    >
      {children}
    </span>
  );
}

export default Badge;
