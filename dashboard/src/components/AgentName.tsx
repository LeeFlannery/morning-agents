/**
 * An agent's display name, such as "🍺 Brewmaster". Emoji draw wider than the
 * space they are given, so the icon gets its own box and a real gap.
 */
export function AgentName({ name }: { name: string }) {
  const [, icon, label] = name.match(/^(\p{Extended_Pictographic}\S*)\s+(.+)$/u) ?? [];

  return (
    <span
      className="flex items-center gap-2 text-sm font-medium"
      style={{ color: "var(--color-text-primary)" }}
    >
      {icon && <span className="w-5 text-center">{icon}</span>}
      {label ?? name}
    </span>
  );
}
