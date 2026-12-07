import "./globals.css";
import type { Metadata } from "next";
import { Header } from "@/components/header";
import { Footer } from "@/components/footer";
import { Sidebar } from "@/components/sidebar";

export const metadata: Metadata = {
  title: "India Air Quality Analytics Platform",
  description: "Nationwide air pollution analysis - Capstone II project",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col bg-bg text-secondary">
        <Header />
        <div className="mx-auto flex w-full max-w-[1600px] flex-1">
          <Sidebar />
          <main className="min-w-0 flex-1 p-4 md:p-6">{children}</main>
        </div>
        <Footer />
      </body>
    </html>
  );
}
