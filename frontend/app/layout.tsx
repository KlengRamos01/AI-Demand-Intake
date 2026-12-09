import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Demand Intake — Next.js Demo",
  description:
    "Next.js host for the AI Demand Intake web component: turn a natural-language request into a Clarity-ready payload.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
