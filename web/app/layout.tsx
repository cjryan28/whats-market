import "./globals.css";
import Link from "next/link";
import type { Metadata, Viewport } from "next";

export const metadata: Metadata = {
  title: "What's Market? — material commercial contracts",
  description: "See what is market for material commercial contracts: how 3,500+ signed supply, services and licensing contracts filed with the SEC handled each term.",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="top">
          <Link href="/" className="brand">What&rsquo;s Market?</Link>
          <nav>
            <Link href="/">Explore</Link>
            <Link href="/generate">Generate</Link>
            <Link href="/findings">Findings</Link>
            <Link href="/method">Method</Link>
          </nav>
        </header>
        <main>{children}</main>
        <footer>
          <p>
            Built on the Stanford Material Contracts Corpus (contracts filed with the SEC, 2022–2026).
            Not legal advice. Every figure shows its sample size; every claim links to the filed contract.
          </p>
        </footer>
      </body>
    </html>
  );
}
