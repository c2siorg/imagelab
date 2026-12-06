// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";

type MenuOption = { text: string; enabled?: boolean };

describe("registerAllBlocks", () => {
  let overwriteWarnings: string[] = [];

  beforeAll(() => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    setupBlocklyFields();
    registerAllBlocks();
    // Read the warnings here: clearMocks resets the spy's calls before each test
    overwriteWarnings = warn.mock.calls
      .map((args) => String(args[0]))
      .filter((message) => message.includes("overwrites previous definition"));
    warn.mockRestore();
  });

  it("defines each block type only once", () => {
    expect(overwriteWarnings).toEqual([]);
  });

  it("keeps the control flow blocks' own context menu along with Restore defaults", () => {
    const ws = new Blockly.Workspace();
    const block = ws.newBlock("macro_blend") as Blockly.Block & {
      customContextMenu?: (options: MenuOption[]) => void;
    };
    const options: MenuOption[] = [{ text: "Edit", enabled: true }];

    block.customContextMenu?.(options);

    expect(options).toEqual([
      { text: "Edit", enabled: false },
      expect.objectContaining({ text: "Restore defaults", enabled: true }),
    ]);
    ws.dispose();
  });
});
