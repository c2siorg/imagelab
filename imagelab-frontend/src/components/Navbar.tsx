import { Sun, Moon } from "lucide-react";

interface NavbarProps {
  isDark: boolean;
  onToggleDark: () => void;
}

export default function Navbar({ isDark, onToggleDark }: NavbarProps) {
  return (
    <nav className="h-12 flex items-center px-4 bg-white/95 dark:bg-slate-900/95 backdrop-blur-sm border-b border-slate-200 dark:border-slate-800 flex-shrink-0">
      <div className="flex items-center gap-2.5">
        <img src="/logo.svg" alt="ImageLab logo" width={24} height={24} className="dark:invert" />
        <h1 className="text-lg font-bold tracking-tight text-slate-900 dark:text-slate-100">
          Image<span className="text-indigo-600 dark:text-indigo-400">Lab</span>
        </h1>
      </div>
      <div className="ml-auto flex items-center gap-2">
        <button
          type="button"
          onClick={onToggleDark}
          aria-pressed={isDark}
          title={isDark ? "Switch to light mode" : "Switch to dark mode"}
          aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
          className="flex items-center gap-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors cursor-pointer"
        >
          {isDark ? <Sun size={14} className="text-amber-400" /> : <Moon size={14} />}
          <span className="hidden sm:inline">{isDark ? "Light" : "Dark"}</span>
        </button>
      </div>
    </nav>
  );
}
