/**
 * @vitest-environment jsdom
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import QuickBlockSearchModal from "../../src/components/QuickBlockSearchModal";

describe("QuickBlockSearchModal", () => {
  afterEach(() => {
    cleanup();
  });

  it("filters blocks by query and inserts selected block on Enter", () => {
    const mockBlock = {
      id: "b1",
      initSvg: vi.fn(),
      render: vi.fn(),
      moveBy: vi.fn(),
    };
    const mockWorkspace = {
      newBlock: vi.fn().mockReturnValue(mockBlock),
      getMetrics: vi.fn().mockReturnValue({ viewLeft: 10, viewTop: 20 }),
      getAllBlocks: vi.fn().mockReturnValue([]),
      centerOnBlock: vi.fn(),
    } as unknown as Parameters<typeof QuickBlockSearchModal>[0]["workspace"];
    const onClose = vi.fn();

    render(<QuickBlockSearchModal isOpen={true} onClose={onClose} workspace={mockWorkspace} />);

    const input = screen.getByLabelText("Search blocks");
    fireEvent.change(input, { target: { value: "filtering_houghlines" } });
    expect(screen.getByText("filtering_houghlines")).toBeTruthy();

    fireEvent.keyDown(input, { key: "Enter" });
    expect(mockWorkspace?.newBlock).toHaveBeenCalledWith("filtering_houghlines");
    expect(mockBlock.initSvg).toHaveBeenCalled();
    expect(mockBlock.render).toHaveBeenCalled();
    expect(mockBlock.moveBy).toHaveBeenCalledWith(70, 80);
    expect(onClose).toHaveBeenCalled();
  });

  it("supports ArrowDown, ArrowUp, and Escape keyboard navigation", () => {
    const onClose = vi.fn();
    render(<QuickBlockSearchModal isOpen={true} onClose={onClose} workspace={null} />);

    const input = screen.getByLabelText("Search blocks");
    fireEvent.keyDown(input, { key: "ArrowDown" });
    fireEvent.keyDown(input, { key: "ArrowUp" });
    fireEvent.keyDown(input, { key: "Escape" });

    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("closes cleanly on Enter when workspace is null", () => {
    const onClose = vi.fn();
    render(<QuickBlockSearchModal isOpen={true} onClose={onClose} workspace={null} />);

    const input = screen.getByLabelText("Search blocks");
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("shows empty state when no blocks match", () => {
    render(<QuickBlockSearchModal isOpen={true} onClose={vi.fn()} workspace={null} />);
    const input = screen.getByLabelText("Search blocks");
    fireEvent.change(input, { target: { value: "zzzznonexistentblock" } });
    expect(screen.getByText("No matching blocks found.")).toBeTruthy();
  });
});
