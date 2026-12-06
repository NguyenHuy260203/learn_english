import { forwardRef } from "react";
import type { HTMLAttributes } from "react";

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  hover?: boolean;
}

export const Card = forwardRef<HTMLDivElement, CardProps>(
  ({ className = "", hover = false, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={`rounded-2xl border border-slate-200 bg-white shadow-sm ${hover ? "card-hover" : ""} ${className}`}
        {...props}
      />
    );
  },
);

Card.displayName = "Card";

export default Card;
