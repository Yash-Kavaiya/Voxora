"use client";
import * as React from "react";
import * as RDialog from "@radix-ui/react-dialog";
import { cn } from "@/lib/cn";

export const Modal = RDialog.Root;
export const ModalTrigger = RDialog.Trigger;
export const ModalClose = RDialog.Close;

export const ModalContent = React.forwardRef<
  HTMLDivElement,
  React.ComponentPropsWithoutRef<typeof RDialog.Content>
>(({ className, children, ...props }, ref) => (
  <RDialog.Portal>
    <RDialog.Overlay className="fixed inset-0 z-40 bg-black/60" />
    <RDialog.Content
      ref={ref}
      className={cn(
        "fixed left-1/2 top-1/2 z-50 w-full max-w-lg -translate-x-1/2 -translate-y-1/2",
        "rounded-lg border border-muted bg-bg-elevated p-6 text-fg shadow-xl",
        className,
      )}
      {...props}
    >
      {children}
    </RDialog.Content>
  </RDialog.Portal>
));
ModalContent.displayName = "ModalContent";

export function ModalTitle({
  className,
  ...props
}: React.ComponentPropsWithoutRef<typeof RDialog.Title>) {
  return (
    <RDialog.Title
      className={cn("mb-2 text-lg font-semibold text-fg", className)}
      {...props}
    />
  );
}

export function ModalDescription({
  className,
  ...props
}: React.ComponentPropsWithoutRef<typeof RDialog.Description>) {
  return (
    <RDialog.Description
      className={cn("text-sm text-fg-muted", className)}
      {...props}
    />
  );
}
