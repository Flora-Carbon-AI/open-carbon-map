import type { Metadata, Viewport } from "next";
import "@fontsource-variable/urbanist";
import "./globals.css";

export const metadata: Metadata = {
  title: "Open Carbon Map | Flora Carbon AI",
  description:
    "An open-source map of carbon projects worldwide, across every registry and sector, built from openly licensed data.",
  icons: { icon: "/brand/flora-mark-192.png", apple: "/brand/flora-mark-192.png" },
};

export const viewport: Viewport = {
  themeColor: "#e7f0ee",
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
