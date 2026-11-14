import type { Metadata } from "next";
import { IBM_Plex_Mono, Libre_Franklin } from "next/font/google";
import "./globals.css";

const text = Libre_Franklin({
  subsets: ["latin"],
  weight: ["400", "600"],
  variable: "--font-text",
});

const index = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["500"],
  variable: "--font-index",
});

export const metadata: Metadata = {
  title: "Chances created",
  description:
    "A study of whether chances created describes creativity. Premier League 2015/16.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${text.variable} ${index.variable}`}>
      <body>{children}</body>
    </html>
  );
}
