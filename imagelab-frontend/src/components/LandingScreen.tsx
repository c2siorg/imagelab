import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  Blocks,
  Code2,
  Eye,
  Github,
  Layers,
  Moon,
  Play,
  Share2,
  Sparkles,
  Sun,
  Upload,
  Zap,
} from "lucide-react";
import { useDarkMode } from "../hooks/useDarkMode";

export const STORAGE_KEY = "imagelab:skipLanding";

interface LandingScreenProps {
  onStart: () => void;
}

const STEPS = [
  {
    num: "01",
    title: "Load",
    desc: "Upload any image — JPEG, PNG, WebP, or capture directly from your camera.",
    icon: Upload,
    accent: "bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/20",
    numColor: "text-indigo-600 dark:text-indigo-400",
  },
  {
    num: "02",
    title: "Build",
    desc: "Drag and connect 80+ OpenCV processing blocks in the visual Blockly workspace.",
    icon: Blocks,
    accent: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20",
    numColor: "text-emerald-600 dark:text-emerald-400",
  },
  {
    num: "03",
    title: "Run & Export",
    desc: "Inspect intermediate step outputs, timings, and export runnable Python code.",
    icon: Play,
    accent: "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20",
    numColor: "text-amber-600 dark:text-amber-400",
  },
] as const;

const FEATURES = [
  {
    title: "80+ OpenCV Operators",
    desc: "Filtering, thresholding, segmentation, morphological ops, edge detection, and color conversions.",
    icon: Zap,
  },
  {
    title: "Step-by-Step Inspection",
    desc: "Click any block in your pipeline to inspect full-resolution intermediate results and execution timings.",
    icon: Eye,
  },
  {
    title: "Python Script Export",
    desc: "Turn any visual block pipeline into a clean, standalone Python OpenCV script with one click.",
    icon: Code2,
  },
  {
    title: "Macros & Pipeline Sharing",
    desc: "Package reusable sub-graphs as custom macros, save versions, and share pipelines via link.",
    icon: Share2,
  },
] as const;

export function LandingScreen({ onStart }: LandingScreenProps) {
  const [dontShowAgain, setDontShowAgain] = useState(false);
  const [isDark, toggleTheme] = useDarkMode();
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    buttonRef.current?.focus();
  }, []);

  const handleStart = () => {
    if (dontShowAgain) {
      try {
        localStorage.setItem(STORAGE_KEY, "true");
      } catch {
        // Ignore storage errors in restricted environments
      }
    }
    onStart();
  };

  return (
    <div className="relative flex min-h-screen w-full flex-col bg-slate-50 text-slate-900 transition-colors duration-200 dark:bg-[#09090f] dark:text-slate-100">
      {/* Subtle ambient glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed -top-32 left-1/4 h-96 w-96 rounded-full bg-indigo-500/10 blur-3xl dark:bg-indigo-600/15"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none fixed -bottom-32 right-1/4 h-96 w-96 rounded-full bg-emerald-500/10 blur-3xl"
      />

      {/* Header / Navbar */}
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/80 backdrop-blur-md dark:border-white/10 dark:bg-[#09090f]/80">
        <div className="flex w-full items-center justify-between px-4 py-3.5 sm:px-8 lg:px-12">
          <div className="flex items-center gap-2.5">
            <img
              src="/logo.svg"
              alt="ImageLab logo"
              width={26}
              height={26}
              className="dark:invert"
            />
            <span className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
              Image<span className="text-indigo-600 dark:text-indigo-400">Lab</span>
            </span>
          </div>

          <nav className="hidden items-center gap-6 text-sm font-medium text-slate-600 dark:text-slate-300 md:flex">
            <a href="#how-it-works" className="hover:text-indigo-600 dark:hover:text-indigo-400">
              How It Works
            </a>
            <a href="#features" className="hover:text-indigo-600 dark:hover:text-indigo-400">
              Features
            </a>
            <a
              href="https://github.com/c2siorg/imagelab"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 hover:text-indigo-600 dark:hover:text-indigo-400"
            >
              <Github className="h-4 w-4" />
              GitHub
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
              title={isDark ? "Switch to light mode" : "Switch to dark mode"}
              className="rounded-lg border border-slate-200 bg-white p-2 text-slate-600 transition-colors hover:bg-slate-100 dark:border-white/10 dark:bg-white/5 dark:text-slate-300 dark:hover:bg-white/10"
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <button
              type="button"
              onClick={handleStart}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-indigo-500 sm:text-sm"
            >
              Launch Studio
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="relative z-10 flex-1">
        {/* Hero Section */}
        <section className="mx-auto flex max-w-5xl flex-col items-center px-4 pt-16 pb-14 text-center sm:px-6 sm:pt-24 sm:pb-20">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-1 text-xs font-semibold tracking-wider text-indigo-700 uppercase dark:text-indigo-300">
            <Sparkles className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
            Visual Image Processing Studio
          </div>

          <h1 className="mb-5 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-6xl dark:text-white">
            Build OpenCV Pipelines{" "}
            <span className="bg-gradient-to-r from-indigo-600 via-cyan-500 to-emerald-500 bg-clip-text text-transparent dark:from-indigo-400 dark:via-cyan-300 dark:to-emerald-400">
              Visually
            </span>
          </h1>

          <p className="mb-8 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg dark:text-slate-400">
            ImageLab is an open-source, block-based image processing environment. Drag and connect
            OpenCV operators, inspect every intermediate step, and export runnable Python code, no
            boilerplate required.
          </p>

          {/* Mini pipeline preview strip */}
          <div className="mb-9 flex flex-wrap items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs shadow-sm dark:border-white/10 dark:bg-white/[0.03]">
            <span className="inline-flex items-center gap-1.5 rounded-md bg-emerald-500/10 px-2.5 py-1 font-mono font-medium text-emerald-700 dark:text-emerald-300">
              <Upload className="h-3.5 w-3.5" /> Read Image
            </span>
            <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
            <span className="inline-flex items-center gap-1.5 rounded-md bg-indigo-500/10 px-2.5 py-1 font-mono font-medium text-indigo-700 dark:text-indigo-300">
              <Layers className="h-3.5 w-3.5" /> Filter &amp; Transform
            </span>
            <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
            <span className="inline-flex items-center gap-1.5 rounded-md bg-amber-500/10 px-2.5 py-1 font-mono font-medium text-amber-700 dark:text-amber-300">
              <Code2 className="h-3.5 w-3.5" /> Preview &amp; Export .py
            </span>
          </div>

          {/* Primary CTA */}
          <div className="flex w-full max-w-xs flex-col items-center gap-3.5">
            <button
              ref={buttonRef}
              type="button"
              onClick={handleStart}
              aria-label="Start Building with ImageLab"
              className="group inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-emerald-600 px-6 py-3.5 text-base font-semibold text-white shadow-lg shadow-indigo-500/20 transition-all duration-200 hover:brightness-110 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 focus:ring-offset-slate-50 active:scale-[0.99] dark:from-indigo-500 dark:to-emerald-500 dark:focus:ring-offset-[#09090f]"
            >
              Start Building
              <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />
            </button>

            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-500 select-none hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-300">
              <input
                type="checkbox"
                checked={dontShowAgain}
                onChange={(e) => setDontShowAgain(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-slate-300 bg-white text-indigo-600 focus:ring-indigo-500 dark:border-slate-600 dark:bg-slate-800"
              />
              Don&apos;t show this again
            </label>
          </div>
        </section>

        {/* How It Works */}
        <section id="how-it-works" className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
          <div className="mb-8 text-center">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl dark:text-white">
              How It Works
            </h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
              Go from raw image to a reproducible OpenCV pipeline in three simple steps.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {STEPS.map(({ num, title, desc, icon: Icon, accent, numColor }) => (
              <div
                key={num}
                className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs transition-all duration-200 hover:border-slate-300 hover:shadow-md dark:border-white/10 dark:bg-white/[0.03] dark:hover:border-white/20 dark:hover:bg-white/[0.05]"
              >
                <div className="mb-4 flex items-center justify-between">
                  <div
                    className={`inline-flex h-10 w-10 items-center justify-center rounded-xl border ${accent}`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>
                  <span className={`font-mono text-xs font-bold ${numColor}`}>{num}</span>
                </div>
                <h3 className="mb-1.5 text-base font-semibold text-slate-900 dark:text-white">
                  {title}
                </h3>
                <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-400">{desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Features / About */}
        <section id="features" className="mx-auto max-w-5xl px-4 py-12 pb-20 sm:px-6">
          <div className="mb-8 text-center">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl dark:text-white">
              Built for Experimentation &amp; Learning
            </h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
              Everything you need to prototype computer vision workflows interactively.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {FEATURES.map(({ title, desc, icon: Icon }) => (
              <div
                key={title}
                className="flex items-start gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-white/10 dark:bg-white/[0.03]"
              >
                <div className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="mb-1 text-sm font-semibold text-slate-900 dark:text-white">
                    {title}
                  </h3>
                  <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-400">
                    {desc}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="relative z-10 border-t border-slate-200 bg-white/70 py-8 dark:border-white/10 dark:bg-[#09090f]/80">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 text-xs text-slate-500 sm:flex-row sm:px-6 dark:text-slate-400">
          <div className="flex items-center gap-2">
            <img src="/logo.svg" alt="" width={18} height={18} className="dark:invert" />
            <span className="font-semibold text-slate-700 dark:text-slate-200">ImageLab</span>
            <span>· Open-source visual image processing by C2SI</span>
          </div>
          <div className="flex items-center gap-5">
            <a
              href="https://github.com/c2siorg/imagelab"
              target="_blank"
              rel="noreferrer"
              className="hover:text-indigo-600 dark:hover:text-indigo-400"
            >
              GitHub
            </a>
            <button
              type="button"
              onClick={handleStart}
              className="font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Launch Studio
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
