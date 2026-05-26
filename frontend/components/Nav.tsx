import Link from "next/link";

const items = [
  { href: "/", label: "Calls" },
  { href: "/trigger", label: "Trigger" },
  { href: "/spike", label: "Spike" },
] as const;

export function Nav() {
  return (
    <nav className="border-b border-muted bg-bg-surface px-6 py-3">
      <ul className="flex items-center gap-6 text-sm">
        <li className="font-semibold text-fg">Voxora</li>
        {items.map((it) => (
          <li key={it.href}>
            <Link href={it.href} className="text-fg-muted hover:text-fg">{it.label}</Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
