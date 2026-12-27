import React from "react";
import { Moon, Sun } from "lucide-react";
import { useTheme } from "../context/ThemeContext.jsx";

export default function ThemeToggle({ compact = false }) {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
      title={isDark ? "Switch to light theme" : "Switch to dark theme"}
      className={`theme-toggle-btn inline-flex items-center gap-1.5 rounded-full text-xs font-medium transition-colors ${
        compact ? "px-2.5 py-1.5" : "px-3 py-1.5"
      }`}
    >
      {isDark ? (
        <>
          <Sun className="w-3.5 h-3.5" />
          {!compact && <span>Light</span>}
        </>
      ) : (
        <>
          <Moon className="w-3.5 h-3.5" />
          {!compact && <span>Dark</span>}
        </>
      )}
    </button>
  );
}
