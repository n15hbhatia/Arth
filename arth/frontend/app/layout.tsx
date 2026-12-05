import "./globals.css";
import type { Metadata } from "next";
import Shell from "../components/Shell";

export const metadata: Metadata = {
  title: "Arth: Investment Research",
  description: "AI-powered investment research for Indian markets. Research, not personalised advice.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
