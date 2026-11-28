"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "The case" },
  { href: "/position", label: "Positions" },
  { href: "/replication", label: "Replication" },
  { href: "/360", label: "360" },
  { href: "/method", label: "Method" },
];

export function Header() {
  const pathname = usePathname();
  return (
    <header className="site-header">
      <Link className="brand" href="/">
        Chances created
      </Link>
      <nav aria-label="Study">
        <ul className="nav">
          {LINKS.map((link) => {
            const current =
              link.href === "/"
                ? pathname === "/"
                : pathname === link.href || pathname.startsWith(`${link.href}/`);
            return (
              <li key={link.href}>
                <Link href={link.href} aria-current={current ? "page" : undefined}>
                  {link.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </header>
  );
}
