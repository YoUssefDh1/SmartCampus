import type { Metadata } from "next";

export const metadata: Metadata = { title: "Documents officiels" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
