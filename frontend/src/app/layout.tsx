import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "VeriOps — Accounts Payable Audit & Vendor Dispute Desk",
  description:
    "Verifikasi faktur supplier terhadap Purchase Order, GRN gudang, dan kontrak vendor untuk tim operasional keuangan PT Nusantara Roastery.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="id" className="dark">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="preconnect"
          href="https://fonts.gstatic.com"
          crossOrigin="anonymous"
        />
        <link
          href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="antialiased">{children}</body>
    </html>
  );
}
