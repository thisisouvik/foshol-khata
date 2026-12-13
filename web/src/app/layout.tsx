import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";

const instrument = localFont({
  src: [
    { path: "./fonts/InstrumentSerif-Regular.ttf", style: "normal" },
    { path: "./fonts/InstrumentSerif-Italic.ttf", style: "italic" },
  ],
  variable: "--instrument",
  preload: false,
});

const notoSansBengali = localFont({
  src: "./fonts/notosansbengali.woff2",
  variable: "--font-sans",
  weight: "100 900",
  display: "swap",
});

const notoSerifBengali = localFont({
  src: "./fonts/notoserifbengali.woff2",
  variable: "--font-display",
  weight: "100 900",
  display: "swap",
});

export const metadata: Metadata = {
  title: "ফসল খাতা · Foshol Khata",
  description:
    "ফসল খাতা বাংলা ও ইংরেজিতে আপনার জমির কাজ আর ফসলের খবর মনে রাখে।",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="bn"
      className={`${notoSansBengali.variable} ${notoSerifBengali.variable} ${instrument.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col font-sans">{children}</body>
    </html>
  );
}
