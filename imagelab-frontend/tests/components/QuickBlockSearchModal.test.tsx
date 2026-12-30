/**
 * @vitest-environment jsdom
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import * as Blockly from "blockly";
import QuickBlockSearchModal from "../../src/components/QuickBlockSearchModal";

describe("QuickBlockSearchModal", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    cleanup();
  });

  it("filters blocks by query and inserts selected block on Enter in one undo group", () => {
    const setGroupSpy = vi.spyOn(Blockly.Events, "setGroup");
    const mockBlock = {
      id: "b1",
      initSvg: vi.fn(),
      render: vi.fn(),
      moveBy: vi.fn(),
    };
    const mockWorkspace = {
      newBlock: vi.fn().mockReturnValue(mockBlock),
      getMetricsManager: vi.fn().mockReturnValue({
        getViewMetrics: vi.fn().mockReturnValue({ left: 10, top: 20 }),
      }),
      getAllBlocks: vi.fn().mockReturnValue([]),
      getBlocksByType: vi.fn().mockReturnValue([]),
      centerOnBlock: vi.fn(),
    } as unknown as Parameters<typeof QuickBlockSearchModal>[0]["workspace"];
    const onClose = vi.fn();

    render(<QuickBlockSearchModal isOpen={true} onClose={onClose} workspace={mockWorkspace} />);

    const input = screen.getByLabelText("Search blocks");
    fireEvent.change(input, { target: { value: "filtering_cannyedge" } });
    expect(screen.getByText("filtering_cannyedge")).toBeTruthy();

    fireEvent.keyDown(input, { key: "Enter" });
    expect(setGroupSpy).toHaveBeenCalledWith(true);
    expect(setGroupSpy).toHaveBeenCalledWith(false);
    expect(mockWorkspace?.newBlock).toHaveBeenCalledWith("filtering_cannyedge");
    expect(mockBlock.initSvg).toHaveBeenCalled();
    expect(mockBlock.render).toHaveBeenCalled();
    expect(mockBlock.moveBy).toHaveBeenCalledWith(70, 80);
    expect(onClose).toHaveBeenCalled();
  });

  it("disables singleton blocks when already present in workspace", () => {
    const mockWorkspace = {
      getAllBlocks: vi.fn().mockReturnValue([{ type: "basic_readimage" }]),
      getBlocksByType: vi.fn((t: string) => (t === "basic_readimage" ? [{}] : [])),
    } as unknown as Parameters<typeof QuickBlockSearchModal>[0]["workspace"];

    render(<QuickBlockSearchModal isOpen={true} onClose={vi.fn()} workspace={mockWorkspace} />);

    const input = screen.getByLabelText("Search blocks");
    fireEvent.change(input, { target: { value: "basic_readimage" } });

    const option = screen.getByRole("option", { name: /Read Image/i });
    expect((option as HTMLButtonElement).disabled).toBe(true);
  });

  it("supports ArrowDown, ArrowUp selection and Escape", () => {
    const onClose = vi.fn();
    render(<QuickBlockSearchModal isOpen={true} onClose={onClose} workspace={null} />);

    const input = screen.getByLabelText("Search blocks");
    fireEvent.keyDown(input, { key: "ArrowDown" });
    const options = screen.getAllByRole("option");
    expect(options[1].getAttribute("aria-selected")).toBe("true");

    fireEvent.keyDown(input, { key: "ArrowUp" });
    expect(options[0].getAttribute("aria-selected")).toBe("true");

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
