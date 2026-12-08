"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import type { ComponentProps } from "react";
import { isAccessSwitch, startAccessTransition } from "./authNavigation";

type Props = Omit<ComponentProps<typeof Link>, "href" | "onNavigate"> & { href: string };

export default function AccessLink({ href, scroll, ...props }: Props) {
  const pathname = usePathname();
  const target = href.split("?")[0];
  const router = useRouter();
  const preserveScroll = scroll ?? !isAccessSwitch(pathname, target);

  return (
    <Link
      {...props}
      href={href}
      scroll={preserveScroll}
      onNavigate={(event) => {
        if (startAccessTransition(pathname, target, () => router.push(href, { scroll: preserveScroll }))) {
          event.preventDefault();
        }
      }}
    />
  );
}
