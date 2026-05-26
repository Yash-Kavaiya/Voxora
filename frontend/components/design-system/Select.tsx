"use client";
import * as React from "react";
import * as RSelect from "@radix-ui/react-select";
import { cn } from "@/lib/cn";

export interface SelectProps {
  value?: string;
  defaultValue?: string;
  onValueChange?: (value: string) => void;
  placeholder?: string;
  children: React.ReactNode;
  className?: string;
}

export function Select({
  value,
  defaultValue,
  onValueChange,
  placeholder,
  children,
  className,
}: SelectProps) {
  return (
    <RSelect.Root
      {...(value !== undefined ? { value } : {})}
      {...(defaultValue !== undefined ? { defaultValue } : {})}
      {...(onValueChange !== undefined ? { onValueChange } : {})}
    >
      <RSelect.Trigger
        className={cn(
          "inline-flex h-10 w-full items-center justify-between rounded-md border border-muted bg-bg-surface px-3 text-base text-fg",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
          className,
        )}
      >
        <RSelect.Value placeholder={placeholder} />
        <RSelect.Icon className="ml-2 text-fg-muted">▾</RSelect.Icon>
      </RSelect.Trigger>
      <RSelect.Portal>
        <RSelect.Content
          position="popper"
          className="z-50 mt-1 overflow-hidden rounded-md border border-muted bg-bg-elevated text-fg shadow-lg"
        >
          <RSelect.Viewport className="p-1">{children}</RSelect.Viewport>
        </RSelect.Content>
      </RSelect.Portal>
    </RSelect.Root>
  );
}

export const SelectItem = React.forwardRef<
  HTMLDivElement,
  { value: string; children: React.ReactNode; className?: string }
>(({ value, children, className }, ref) => (
  <RSelect.Item
    ref={ref}
    value={value}
    className={cn(
      "relative flex cursor-pointer select-none items-center rounded px-3 py-2 text-sm text-fg outline-none",
      "data-[highlighted]:bg-muted-hover",
      className,
    )}
  >
    <RSelect.ItemText>{children}</RSelect.ItemText>
  </RSelect.Item>
));
SelectItem.displayName = "SelectItem";
