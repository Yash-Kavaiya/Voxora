"use client";
import * as React from "react";
import * as RToast from "@radix-ui/react-toast";
import { cn } from "@/lib/cn";

type ToastItem = { id: number; title: string; description?: string };
type ToastContextValue = { toast: (opts: { title: string; description?: string }) => void };

const ToastContext = React.createContext<ToastContextValue | null>(null);

export function useToast(): ToastContextValue {
  const ctx = React.useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used within <Toaster>");
  return ctx;
}

export function Toaster({ children }: { children?: React.ReactNode }) {
  const [items, setItems] = React.useState<ToastItem[]>([]);
  const toast = React.useCallback(
    (opts: { title: string; description?: string }) => {
      setItems((prev) => [...prev, { id: Date.now() + Math.random(), ...opts }]);
    },
    [],
  );
  const value = React.useMemo(() => ({ toast }), [toast]);

  return (
    <ToastContext.Provider value={value}>
      <RToast.Provider swipeDirection="right">
        {children}
        {items.map((it) => (
          <RToast.Root
            key={it.id}
            className={cn(
              "rounded-md border border-muted bg-bg-elevated p-4 text-sm text-fg shadow-lg",
            )}
            onOpenChange={(open) => {
              if (!open) setItems((prev) => prev.filter((x) => x.id !== it.id));
            }}
          >
            <RToast.Title className="font-semibold text-fg">{it.title}</RToast.Title>
            {it.description && (
              <RToast.Description className="text-fg-muted">
                {it.description}
              </RToast.Description>
            )}
          </RToast.Root>
        ))}
        <RToast.Viewport className="fixed bottom-4 right-4 z-50 flex w-96 flex-col gap-2" />
      </RToast.Provider>
    </ToastContext.Provider>
  );
}
