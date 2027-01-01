"use client";

import { motion } from "motion/react";
import { useId, useRef, type KeyboardEvent } from "react";
import { cn } from "@/lib/cn";

export interface SegmentedOption<T extends string> {
  id: T;
  label: string;
}

function moveRadio<T extends string>(
  event: KeyboardEvent<HTMLButtonElement>,
  options: readonly { id: T }[],
  index: number,
  onChange: (id: T) => void,
  buttons: Array<HTMLButtonElement | null>,
) {
  const last = options.length - 1;
  let next = index;
  if (event.key === "ArrowRight" || event.key === "ArrowDown") next = index === last ? 0 : index + 1;
  else if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = index === 0 ? last : index - 1;
  else if (event.key === "Home") next = 0;
  else if (event.key === "End") next = last;
  else return;
  event.preventDefault();
  const option = options[next];
  if (!option) return;
  onChange(option.id);
  buttons[next]?.focus();
}

/** Pill toggle with a sliding highlight. */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
  className,
  size = "md",
}: {
  options: readonly SegmentedOption<T>[];
  value: T;
  onChange: (id: T) => void;
  label: string;
  className?: string;
  size?: "sm" | "md";
}) {
  const group = useId();
  const buttons = useRef<Array<HTMLButtonElement | null>>([]);
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={cn(
        "inline-flex max-w-full flex-wrap items-center gap-0.5 rounded-[1.75rem] bg-stone/80 p-1 shadow-[inset_0_1px_2px_rgba(64,57,38,0.08)]",
        className,
      )}
    >
      {options.map((option, index) => {
        const selected = option.id === value;
        return (
          <button
            key={option.id}
            ref={(node) => {
              buttons.current[index] = node;
            }}
            type="button"
            role="radio"
            aria-checked={selected}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(option.id)}
            onKeyDown={(event) => moveRadio(event, options, index, onChange, buttons.current)}
            className={cn(
              "relative inline-flex min-h-11 shrink-0 items-center rounded-full font-medium transition-colors duration-300",
              size === "md" ? "px-4 text-[0.85rem]" : "px-3 text-[0.78rem]",
              selected ? "text-cream" : "text-olive hover:text-ink",
            )}
          >
            {selected && (
              <motion.span
                layoutId={`${group}-pill`}
                className="absolute inset-0 rounded-full bg-ink shadow-[0_6px_16px_-6px_rgba(42,34,28,0.6)]"
                transition={{ type: "spring", stiffness: 380, damping: 32 }}
              />
            )}
            <span className="relative">{option.label}</span>
          </button>
        );
      })}
    </div>
  );
}
