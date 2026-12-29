import { Link } from "@tanstack/react-router";

export function BackToList() {
  return (
    <Link
      to="/"
      className="text-xs"
      style={{ color: "var(--color-accent)", textDecoration: "none" }}
    >
      ← Back to list
    </Link>
  );
}
