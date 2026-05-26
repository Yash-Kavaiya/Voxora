import type { Metadata } from "next";
import "./globals.css";
import { AuthBoundary } from "@/components/auth/AuthBoundary";
import { Nav } from "@/components/Nav";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "Voxora — Admin",
  description: "Phase 0 admin console",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-bg text-fg">
        <Providers>
          <AuthBoundary>
            <Nav />
            <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
          </AuthBoundary>
        </Providers>
      </body>
    </html>
  );
}
