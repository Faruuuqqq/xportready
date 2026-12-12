import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "XportReady | Trade Intelligence",
  description: "Evidence-first export preparation workspace.",
};
export default function RootLayout({children}: Readonly<{children: React.ReactNode}>) {
  return <html lang="id"><body>{children}</body></html>;
}
