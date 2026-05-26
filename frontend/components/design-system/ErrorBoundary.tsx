"use client";
import * as React from "react";
import { Card, CardBody, CardHeader, CardTitle } from "./Card";
import { Button } from "./Button";

interface ErrorBoundaryProps {
  children: React.ReactNode;
  fallback?: React.ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends React.Component<
  ErrorBoundaryProps,
  ErrorBoundaryState
> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }

  override componentDidCatch(error: Error, info: React.ErrorInfo): void {
    console.error("ErrorBoundary caught:", error, info);
  }

  private handleReload = () => {
    if (typeof window !== "undefined") window.location.reload();
  };

  override render(): React.ReactNode {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback;
      return (
        <Card>
          <CardHeader>
            <CardTitle>Something went wrong</CardTitle>
          </CardHeader>
          <CardBody>
            <p className="mb-4 text-sm text-fg-muted">
              {this.state.error?.message ?? "An unexpected error occurred."}
            </p>
            <Button variant="secondary" onClick={this.handleReload}>
              Reload
            </Button>
          </CardBody>
        </Card>
      );
    }
    return this.props.children;
  }
}
