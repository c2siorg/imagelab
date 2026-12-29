// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LandingScreen, STORAGE_KEY } from "../../src/components/LandingScreen";

describe("LandingScreen", () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove("dark");
  });

  afterEach(() => {
    cleanup();
  });

  it("reads the saved dark mode preference and persists toggles via imagelab-dark-mode", () => {
    localStorage.setItem("imagelab-dark-mode", "true");
    render(<LandingScreen onStart={vi.fn()} />);

    expect(document.documentElement.classList.contains("dark")).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Switch to light mode" }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(localStorage.getItem("imagelab-dark-mode")).toBe("false");

    fireEvent.click(screen.getByRole("button", { name: "Switch to dark mode" }));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(localStorage.getItem("imagelab-dark-mode")).toBe("true");
  });

  it("persists skipLanding when Don't show this again is checked", () => {
    const onStart = vi.fn();
    render(<LandingScreen onStart={onStart} />);

    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Start Building with ImageLab" }));

    expect(localStorage.getItem(STORAGE_KEY)).toBe("true");
    expect(onStart).toHaveBeenCalledTimes(1);
  });
});
