import type { Metadata } from "next";

export const metadata: Metadata = { title: "Entretiens" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
