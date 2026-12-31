import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "CrazyBear Terminal · AI-Native 美股/期权/大宗作战舱",
  description: "新一代大模型主导的个人对冲基金作战驾驶舱 — 融合做市商 GEX、3D IV 曲面、大宗期限结构、CFTC COT、SEC 溯源与多模型红蓝军辩论",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN" className={`${inter.variable} ${jetbrainsMono.variable} dark`} suppressHydrationWarning>
      <body
        className="bg-[#06090f] text-[#edf2fa] antialiased selection:bg-sky-500/30 selection:text-sky-100"
        suppressHydrationWarning
      >
        {children}
      </body>
    </html>
  );
}
