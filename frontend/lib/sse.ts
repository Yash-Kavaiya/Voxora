"use client";
import * as React from "react";

export function useSSE<T>(url: string, parse: (data: string) => T | null) {
  const [items, setItems] = React.useState<T[]>([]);
  React.useEffect(() => {
    if (!url) return;
    const es = new EventSource(url);
    es.addEventListener("turn", (e) => {
      const parsed = parse((e as MessageEvent).data);
      if (parsed) setItems((prev) => [...prev, parsed]);
    });
    es.onerror = () => es.close();
    return () => es.close();
  }, [url, parse]);
  return items;
}
