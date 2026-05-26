"use client";
import * as React from "react";
import * as RTabs from "@radix-ui/react-tabs";
import { cn } from "@/lib/cn";

export const Tabs = RTabs.Root;

export const TabsList = React.forwardRef<
  HTMLDivElement,
  React.ComponentPropsWithoutRef<typeof RTabs.List>
>(({ className, ...props }, ref) => (
  <RTabs.List
    ref={ref}
    className={cn(
      "inline-flex gap-1 rounded-md border border-muted bg-bg-surface p-1",
      className,
    )}
    {...props}
  />
));
TabsList.displayName = "TabsList";

export const TabsTrigger = React.forwardRef<
  HTMLButtonElement,
  React.ComponentPropsWithoutRef<typeof RTabs.Trigger>
>(({ className, ...props }, ref) => (
  <RTabs.Trigger
    ref={ref}
    className={cn(
      "rounded px-3 py-1.5 text-sm font-medium text-fg-muted",
      "data-[state=active]:bg-accent data-[state=active]:text-fg",
      "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
      className,
    )}
    {...props}
  />
));
TabsTrigger.displayName = "TabsTrigger";

export const TabsContent = React.forwardRef<
  HTMLDivElement,
  React.ComponentPropsWithoutRef<typeof RTabs.Content>
>(({ className, ...props }, ref) => (
  <RTabs.Content
    ref={ref}
    className={cn("mt-4 text-fg", className)}
    {...props}
  />
));
TabsContent.displayName = "TabsContent";
