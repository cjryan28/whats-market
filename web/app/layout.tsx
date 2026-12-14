import "./globals.css";
import Link from "next/link";
import { Newsreader } from "next/font/google";
import type { Metadata, Viewport } from "next";

const serif = Newsreader({ subsets: ["latin"], variable: "--font-serif", display: "swap" });

export const metadata: Metadata = {
  title: "What's Market? · Review what's market as you negotiate",
  description: "See what is normal in a material commercial agreement: how 3,516 real commercial agreements handled each term, with the clauses behind every number.",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={serif.variable}>
      <body>
        <header className="top">
          <Link href="/" className="wordmark">What&rsquo;s Market?</Link>
          <nav>
            <Link href="/about">About</Link>
          </nav>
        </header>
        <main>{children}</main>
        <footer>
          <p>
            Data from the <a href="https://mcc.law.stanford.edu/">Material Contracts Corpus</a> by Peter Adelson, Pierce Kelaita and
            Julian Nyarko at Stanford Law School (<a href="https://arxiv.org/abs/2504.02864">Adelson &amp; Nyarko, 2025</a>), built from
            filings on <a href="https://www.sec.gov/edgar">SEC EDGAR</a>. Used under{" "}
            <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>; our extracted values and quotes are shared
            under the same license. Not affiliated with or endorsed by Stanford University or the SEC.
          </p>
          <p>A model read these agreements and can be wrong. This site is for research and education only. It is not legal advice.</p>
        </footer>
      </body>
    </html>
  );
}
