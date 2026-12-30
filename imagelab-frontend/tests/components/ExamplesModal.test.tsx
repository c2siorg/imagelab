/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import * as Blockly from "blockly";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";
import ExamplesModal from "../../src/components/ExamplesModal";
import { EXAMPLE_PIPELINES } from "../../src/data/examplePipelines";
import { usePipelineStore } from "../../src/store/pipelineStore";

let workspace: Blockly.Workspace;

const asSvg = () => workspace as unknown as Blockly.WorkspaceSvg;
const types = () => workspace.getAllBlocks(true).map((block) => block.type);
const scan = EXAMPLE_PIPELINES.find((example) => example.id === "scan-document")!;

function renderModal() {
  const onClose = vi.fn();
  render(<ExamplesModal workspace={asSvg()} onClose={onClose} />);
  return { onClose };
}

const useButton = (title: string) => screen.getByRole("button", { name: `Use ${title}` });

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

beforeEach(() => {
  usePipelineStore.getState().reset();
  workspace = new Blockly.Workspace();
});

afterEach(() => {
  cleanup();
  workspace.dispose();
  vi.restoreAllMocks();
});

describe("ExamplesModal", () => {
  it("lists every example with the sidebar names of its blocks", () => {
    renderModal();

    for (const example of EXAMPLE_PIPELINES) {
      expect(screen.getByRole("heading", { name: example.title })).toBeTruthy();
    }
    const blocks = within(screen.getByRole("list", { name: `Blocks in ${scan.title}` }));
    expect(blocks.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Gray Image",
      "Gaussian Blur",
      "Adaptive Threshold",
    ]);
  });

  it("loads an example into an empty workspace as a new, unsaved pipeline", () => {
    usePipelineStore.getState().setShareEditContext("pipe-a", "Pipeline A", 2, "token-a");
    const { onClose } = renderModal();

    fireEvent.click(useButton(scan.title));

    expect(types()).toEqual([
      "basic_readimage",
      "imageconversions_grayimage",
      "blurring_applygaussianblur",
      "thresholding_adaptivethreshold",
      "basic_writeimage",
    ]);
    const state = usePipelineStore.getState();
    expect(state.currentPipelineId).toBeNull();
    expect(state.shareToken).toBeNull();
    expect(onClose).toHaveBeenCalled();
  });

  it("asks before replacing blocks that are already in the workspace", () => {
    workspace.newBlock("imageconversions_invertimage");
    const { onClose } = renderModal();

    fireEvent.click(useButton(scan.title));
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    expect(types()).toEqual(["imageconversions_invertimage"]);

    fireEvent.click(screen.getByRole("button", { name: "Replace" }));
    expect(types()).toContain("thresholding_adaptivethreshold");
    expect(types()).not.toContain("imageconversions_invertimage");
    expect(onClose).toHaveBeenCalled();
  });

  it("keeps the blocks and stays open when the replace is cancelled", () => {
    workspace.newBlock("imageconversions_invertimage");
    const { onClose } = renderModal();

    fireEvent.click(useButton(scan.title));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(types()).toEqual(["imageconversions_invertimage"]);
    expect(onClose).not.toHaveBeenCalled();
  });

  it("closes only the question when Escape is pressed while it is open", () => {
    workspace.newBlock("imageconversions_invertimage");
    const { onClose } = renderModal();

    fireEvent.click(useButton(scan.title));
    fireEvent.keyDown(document, { key: "Escape" });

    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(onClose).not.toHaveBeenCalled();

    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
  });

  it("keeps Examples open when the question's backdrop is clicked", () => {
    workspace.newBlock("imageconversions_invertimage");
    const { onClose } = renderModal();

    fireEvent.click(useButton(scan.title));
    fireEvent.click(screen.getByRole("alertdialog").parentElement!);

    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(onClose).not.toHaveBeenCalled();
  });

  it("shows an error and keeps the old blocks when an example cannot be loaded", () => {
    workspace.newBlock("imageconversions_invertimage");
    vi.spyOn(Blockly.serialization.workspaces, "load").mockImplementationOnce(() => {
      throw new Error("bad block");
    });
    const { onClose } = renderModal();

    fireEvent.click(useButton(scan.title));
    fireEvent.click(screen.getByRole("button", { name: "Replace" }));

    expect(screen.getByRole("alert").textContent).toBe(`Could not load "${scan.title}": bad block`);
    expect(types()).toEqual(["imageconversions_invertimage"]);
    expect(onClose).not.toHaveBeenCalled();
  });
});
