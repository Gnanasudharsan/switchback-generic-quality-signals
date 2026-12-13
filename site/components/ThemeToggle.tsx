"use client";

import { useEffect, useState } from "react";

type Theme = "system" | "light" | "dark";
const ORDER: Theme[] = ["system", "light", "dark"];

function apply(theme: Theme) {
  const root = document.documentElement;
  if (theme === "system") delete root.dataset.theme;
  else root.dataset.theme = theme;
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("system");

  useEffect(() => {
    const saved = window.localStorage.getItem("theme") as Theme | null;
    if (saved && ORDER.includes(saved)) {
      apply(saved);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- read once from storage
      setTheme(saved);
    }
  }, []);

  function next() {
    const value = ORDER[(ORDER.indexOf(theme) + 1) % ORDER.length];
    setTheme(value);
    apply(value);
    window.localStorage.setItem("theme", value);
  }

  return (
    <button
      type="button"
      onClick={next}
      className="rounded border border-line px-2 py-1 text-sm hover:border-accent"
      aria-label={`Color theme: ${theme}. Change theme`}
    >
      Theme: {theme}
    </button>
  );
}
