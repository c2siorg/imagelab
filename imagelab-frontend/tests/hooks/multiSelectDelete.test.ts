/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, renderHook } from "@testing-library/react";
import * as Blockly from "blockly";
import { useKeyboardShortcuts } from "../../src/hooks/useKeyboardShortcuts";

// A real injected Blockly workspace, so Blockly's own Delete shortcut and focus handling run too

beforeAll(() => {
  // jsdom has no layout or canvas: give Blockly sizes so it can render
  const svg = SVGElement.prototype as unknown as Record<string, unknown>;
  svg.getBBox = () => ({ x: 0, y: 0, width: 10, height: 10 });
  svg.getComputedTextLength = () => 10;
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  Blockly.defineBlocksWithJsonArray([
    { type: "test_step", message0: "step", previousStatement: null, nextStatement: null },
  ]);
});

let workspace: Blockly.WorkspaceSvg;
let blocks: Record<string, Blockly.BlockSvg>;

// A stack a -> b -> c -> d
beforeEach(() => {
  const div = document.createElement("div");
  document.body.appendChild(div);
  workspace = Blockly.inject(div, { sounds: false });
  blocks = {};
  for (const id of ["a", "b", "c", "d"]) {
    blocks[id] = workspace.newBlock("test_step", id) as Blockly.BlockSvg;
    blocks[id].initSvg();
    blocks[id].render();
  }
  for (const [upper, lower] of [
    ["a", "b"],
    ["b", "c"],
    ["c", "d"],
  ] as const) {
    blocks[upper]!.nextConnection!.connect(blocks[lower]!.previousConnection!);
  }
});

// Blockly fires its events (and records undo steps) on the next animation frame
const afterBlocklyEvents = () => new Promise((resolve) => setTimeout(resolve, 50));

afterEach(async () => {
  cleanup();
  // Let Blockly finish its queued events and focus changes before the workspace goes away
  (document.activeElement as HTMLElement | null)?.blur();
  await afterBlocklyEvents();
  workspace.dispose();
  await afterBlocklyEvents();
  document.body.innerHTML = "";
});

function renderShortcuts(multiSelectedIds: string[]) {
  renderHook(() =>
    useKeyboardShortcuts({
      onRun: vi.fn(),
      onDownload: vi.fn(),
      onUndo: vi.fn(),
      onRedo: vi.fn(),
      workspace,
      multiSelectedIds,
    }),
  );
}

// Focus a block, then press Delete where the browser would send it: on the focused element
function pressDeleteOn(id: string) {
  Blockly.getFocusManager().focusNode(blocks[id]!);
  (document.activeElement ?? document.body).dispatchEvent(
    new KeyboardEvent("keydown", { key: "Delete", keyCode: 46, bubbles: true }),
  );
}

const remaining = () =>
  workspace
    .getAllBlocks(false)
    .map((block) => block.id)
    .sort();

describe("Delete on a real workspace", () => {
  it("deletes only the multi-selected blocks, even when another block has focus", () => {
    renderShortcuts(["b", "d"]);
    pressDeleteOn("d");

    expect(remaining()).toEqual(["a", "c"]);
  });

  it("does not delete a focused block that is not in the multi-selection", () => {
    renderShortcuts(["b"]);
    pressDeleteOn("c");

    expect(remaining()).toEqual(["a", "c", "d"]);
  });

  it("undoes a multi-selection delete in one step", async () => {
    renderShortcuts(["b", "c"]);
    pressDeleteOn("c");
    expect(remaining()).toEqual(["a", "d"]);

    await afterBlocklyEvents();
    workspace.undo(false);
    expect(remaining()).toEqual(["a", "b", "c", "d"]);
  });

  it("deletes exactly one block on a plain Delete", () => {
    renderShortcuts([]);
    pressDeleteOn("d");

    expect(remaining()).toEqual(["a", "b", "c"]);
  });

  it("deletes nothing in a read-only workspace", () => {
    workspace.setIsReadOnly(true);
    renderShortcuts(["b", "c"]);
    pressDeleteOn("c");

    expect(remaining()).toEqual(["a", "b", "c", "d"]);
  });

  it("keeps a multi-selected block that is not deletable", () => {
    blocks.b!.setDeletable(false);
    renderShortcuts(["b", "c"]);
    pressDeleteOn("c");

    expect(remaining()).toEqual(["a", "b", "d"]);
  });
});
