/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import * as Blockly from "blockly";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";
import Toolbar from "../../src/components/Toolbar";
import { usePipelineStore } from "../../src/store/pipelineStore";
import { loadPersistedImageState, saveImageState } from "../../src/hooks/imagePersistence";
import { PIPELINE_FILE_SCHEMA_VERSION, serializePipelineFile } from "../../src/utils/pipelineFile";
import * as pipelineApi from "../../src/api/pipeline";

const EXPORT_TITLE = "Export Pipeline (.json)";
const EXPORT_PYTHON_TITLE = "Export as Python Script (.py)";
const IMPORT_TITLE = "Import Pipeline (.json)";
const DATA_URL_PREFIX = "data:application/json;charset=utf-8,";
const PYTHON_DATA_PREFIX = "data:text/x-python;charset=utf-8,";

let workspace: Blockly.Workspace;

function toolbarWorkspace(): Blockly.WorkspaceSvg {
  // Toolbar only calls Workspace methods for export/import, so a headless workspace is enough.
  return workspace as unknown as Blockly.WorkspaceSvg;
}

function addBlurBlock(ws: Blockly.Workspace, id: string, width: number): void {
  const block = ws.newBlock("blurring_applygaussianblur", id);
  block.setFieldValue(width, "widthSize");
  block.moveBy(10, 20);
}

function pipelineFile(ws: Blockly.Workspace, name: string): File {
  const text = serializePipelineFile({
    schemaVersion: PIPELINE_FILE_SCHEMA_VERSION,
    name,
    workspace: Blockly.serialization.workspaces.save(ws),
  });
  return new File([text], `${name}.json`, { type: "application/json" });
}

function importFile(file: File): void {
  const input = screen.getByLabelText("Import pipeline file");
  fireEvent.change(input, { target: { files: [file] } });
}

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
  window.history.replaceState({}, "", "/");
  workspace.dispose();
  vi.restoreAllMocks();
});

describe("Toolbar pipeline export", () => {
  it("downloads the current workspace as a versioned .json file", () => {
    addBlurBlock(workspace, "blur-1", 9);
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    render(<Toolbar workspace={toolbarWorkspace()} />);

    fireEvent.click(screen.getByTitle(EXPORT_TITLE));

    expect(click).toHaveBeenCalledTimes(1);
    const link = click.mock.instances[0] as unknown as HTMLAnchorElement;
    expect(link.download).toBe("pipeline.json");
    expect(link.href.startsWith(DATA_URL_PREFIX)).toBe(true);
    const payload = JSON.parse(decodeURIComponent(link.href.slice(DATA_URL_PREFIX.length)));
    expect(payload).toEqual({
      schemaVersion: PIPELINE_FILE_SCHEMA_VERSION,
      name: "pipeline",
      workspace: Blockly.serialization.workspaces.save(workspace),
    });
    expect(payload.workspace.blocks.blocks[0]).toMatchObject({
      type: "blurring_applygaussianblur",
      id: "blur-1",
      x: 10,
      y: 20,
      fields: { widthSize: 9 },
    });
  });

  it("names the file after the open pipeline", () => {
    usePipelineStore.setState({ currentPipelineName: "Soft Blur" });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    render(<Toolbar workspace={toolbarWorkspace()} />);

    fireEvent.click(screen.getByTitle(EXPORT_TITLE));

    const link = click.mock.instances[0] as unknown as HTMLAnchorElement;
    expect(link.download).toBe("soft-blur.json");
    const payload = JSON.parse(decodeURIComponent(link.href.slice(DATA_URL_PREFIX.length)));
    expect(payload.name).toBe("Soft Blur");
  });
});

describe("Toolbar Python script export", () => {
  it("calls exportPipelineAsPython and downloads the returned .py file", async () => {
    addBlurBlock(workspace, "blur-1", 5);
    const mockCode = "# python code";
    const exportSpy = vi.spyOn(pipelineApi, "exportPipelineAsPython").mockResolvedValue({
      success: true,
      code: mockCode,
      filename: "pipeline.py",
      unsupported_operators: [],
    });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    render(<Toolbar workspace={toolbarWorkspace()} />);
    fireEvent.click(screen.getByTitle(EXPORT_PYTHON_TITLE));

    await waitFor(() => expect(exportSpy).toHaveBeenCalledTimes(1));
    expect(click).toHaveBeenCalledTimes(1);
    const link = click.mock.instances[0] as unknown as HTMLAnchorElement;
    expect(link.download).toBe("pipeline.py");
    expect(link.href).toBe(`${PYTHON_DATA_PREFIX}${encodeURIComponent(mockCode)}`);
  });

  it("alerts when unsupported operators are returned", async () => {
    addBlurBlock(workspace, "blur-1", 5);
    const alertSpy = vi.spyOn(window, "alert").mockImplementation(() => {});
    vi.spyOn(pipelineApi, "exportPipelineAsPython").mockResolvedValue({
      success: true,
      code: "# python code",
      filename: "test.py",
      unsupported_operators: ["unsupported_op"],
    });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    render(<Toolbar workspace={toolbarWorkspace()} />);
    fireEvent.click(screen.getByTitle(EXPORT_PYTHON_TITLE));

    await waitFor(() => expect(alertSpy).toHaveBeenCalledTimes(1));
    expect(alertSpy).toHaveBeenCalledWith(expect.stringContaining("unsupported_op"));
  });
});

describe("Toolbar pipeline import", () => {
  it("loads an exported file into an empty workspace and detaches the server pipeline", async () => {
    const source = new Blockly.Workspace();
    addBlurBlock(source, "blur-1", 11);
    const file = pipelineFile(source, "Soft Blur");
    source.dispose();
    usePipelineStore.getState().setCurrentPipeline("pipe-1", "Old", 3);
    render(<Toolbar workspace={toolbarWorkspace()} />);

    importFile(file);

    await waitFor(() => expect(workspace.getAllBlocks(false)).toHaveLength(1));
    const block = workspace.getBlockById("blur-1")!;
    expect(block.getFieldValue("widthSize")).toBe(11);
    expect(block.getRelativeToSurfaceXY()).toEqual(new Blockly.utils.Coordinate(10, 20));
    expect(usePipelineStore.getState().currentPipelineId).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("clears share context when importing a pipeline file in edit-share mode", async () => {
    const source = new Blockly.Workspace();
    addBlurBlock(source, "blur-1", 11);
    const file = pipelineFile(source, "Imported");
    source.dispose();
    usePipelineStore.getState().setShareEditContext("pipe-a", "Pipeline A", 2, "token-a");
    render(<Toolbar workspace={toolbarWorkspace()} />);

    importFile(file);

    await waitFor(() => expect(workspace.getAllBlocks(false)).toHaveLength(1));
    const state = usePipelineStore.getState();
    expect(state.currentPipelineId).toBeNull();
    expect(state.shareToken).toBeNull();
    expect(state.sharedPipelineName).toBeNull();
    expect(state.sharedVersionNumber).toBeNull();
    expect(state.isReadOnly).toBe(false);
  });

  it("keeps share context when importing a broken pipeline file fails", async () => {
    usePipelineStore.getState().setShareEditContext("pipe-a", "Pipeline A", 2, "token-a");
    const text = JSON.stringify({
      schemaVersion: PIPELINE_FILE_SCHEMA_VERSION,
      name: "Broken",
      workspace: { blocks: { languageVersion: 0, blocks: [{ type: "not_a_real_block" }] } },
    });
    render(<Toolbar workspace={toolbarWorkspace()} />);

    importFile(new File([text], "broken.json", { type: "application/json" }));

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain('Could not load "Broken"');
    const state = usePipelineStore.getState();
    expect(state.currentPipelineId).toBe("pipe-a");
    expect(state.shareToken).toBe("token-a");
  });

  it("migrates a legacy affine block in the imported file", async () => {
    const text = JSON.stringify({
      schemaVersion: PIPELINE_FILE_SCHEMA_VERSION,
      name: "Legacy",
      workspace: {
        blocks: {
          languageVersion: 0,
          blocks: [
            {
              type: "geometric_affineimage",
              id: "affine-1",
              fields: { translate_x: 20, translate_y: 5 },
            },
          ],
        },
      },
    });
    render(<Toolbar workspace={toolbarWorkspace()} />);

    importFile(new File([text], "legacy.json", { type: "application/json" }));

    await waitFor(() => expect(workspace.getBlockById("affine-1")).not.toBeNull());
    const affine = workspace.getBlockById("affine-1")!;
    expect(affine.getFieldValue("src_x1")).toBe(0);
    expect(affine.getFieldValue("dst_x1")).toBe(20);
    expect(affine.getFieldValue("dst_y1")).toBe(5);
    expect(affine.getFieldValue("dst_x2")).toBe(120);
    expect(affine.getFieldValue("dst_y2")).toBe(5);
    expect(affine.getFieldValue("dst_x3")).toBe(20);
    expect(affine.getFieldValue("dst_y3")).toBe(105);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("asks before replacing existing blocks and keeps them on cancel", async () => {
    addBlurBlock(workspace, "existing", 3);
    const source = new Blockly.Workspace();
    addBlurBlock(source, "incoming", 5);
    const file = pipelineFile(source, "Incoming");
    source.dispose();
    render(<Toolbar workspace={toolbarWorkspace()} />);

    importFile(file);
    await screen.findByText(/Importing "Incoming" will replace the blocks/);
    fireEvent.click(screen.getByText("Cancel"));

    expect(workspace.getBlockById("existing")).not.toBeNull();
    expect(workspace.getBlockById("incoming")).toBeNull();

    importFile(file);
    await screen.findByText(/Importing "Incoming" will replace the blocks/);
    fireEvent.click(screen.getByText("Replace"));

    await waitFor(() => expect(workspace.getBlockById("incoming")).not.toBeNull());
    expect(workspace.getBlockById("existing")).toBeNull();
    expect(workspace.getAllBlocks(false)).toHaveLength(1);
  });

  it("shows a readable error for a file that is not a pipeline export", async () => {
    render(<Toolbar workspace={toolbarWorkspace()} />);

    importFile(new File(["{ not json"], "broken.json", { type: "application/json" }));

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("The selected file is not valid JSON.");
    expect(workspace.getAllBlocks(false)).toHaveLength(0);

    fireEvent.click(screen.getByLabelText("Dismiss error"));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("rejects an unsupported schema version", async () => {
    render(<Toolbar workspace={toolbarWorkspace()} />);
    const text = JSON.stringify({ schemaVersion: 99, name: "Future", workspace: {} });

    importFile(new File([text], "future.json", { type: "application/json" }));

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Unsupported pipeline file version 99");
  });

  it("keeps the current blocks when the file cannot be loaded into Blockly", async () => {
    addBlurBlock(workspace, "existing", 3);
    const before = Blockly.serialization.workspaces.save(workspace);
    const text = JSON.stringify({
      schemaVersion: PIPELINE_FILE_SCHEMA_VERSION,
      name: "Broken",
      workspace: { blocks: { languageVersion: 0, blocks: [{ type: "not_a_real_block" }] } },
    });
    render(<Toolbar workspace={toolbarWorkspace()} />);

    importFile(new File([text], "broken.json", { type: "application/json" }));
    await screen.findByText(/Importing "Broken" will replace the blocks/);
    fireEvent.click(screen.getByText("Replace"));

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain('Could not load "Broken"');
    expect(Blockly.serialization.workspaces.save(workspace)).toEqual(before);
  });

  it("disables export and import in read-only shared mode", () => {
    usePipelineStore.setState({ isReadOnly: true });
    render(<Toolbar workspace={toolbarWorkspace()} />);

    expect(screen.getByTitle(EXPORT_TITLE)).toHaveProperty("disabled", true);
    expect(screen.getByTitle(IMPORT_TITLE)).toHaveProperty("disabled", true);
  });
});

describe("Toolbar New workspace after a share", () => {
  it("clears the URL share token and preserves the saved image when confirming New after an edit share", () => {
    const savedImage = { image: "USER_IMG", format: "png", filename: "photo.png" };
    saveImageState(savedImage);
    workspace.newBlock("basic_readimage");
    addBlurBlock(workspace, "blur-1", 5);
    window.history.replaceState({}, "", "/?share=edit-token");
    usePipelineStore
      .getState()
      .setShareEditContext("shared-id", "Shared Pipeline", 2, "edit-token");
    render(<Toolbar workspace={toolbarWorkspace()} />);

    fireEvent.click(screen.getByTitle("New"));
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));

    expect(usePipelineStore.getState().shareToken).toBeNull();
    expect(window.location.search).toBe("");
    expect(workspace.getAllBlocks(false)).toHaveLength(0);
    expect(loadPersistedImageState()).toEqual(savedImage);
  });

  it("clears the URL share token and share context when importing a pipeline during an edit share", async () => {
    const source = new Blockly.Workspace();
    addBlurBlock(source, "blur-import", 7);
    const file = pipelineFile(source, "Imported");
    source.dispose();
    window.history.replaceState({}, "", "/?share=edit-token");
    usePipelineStore
      .getState()
      .setShareEditContext("shared-id", "Shared Pipeline", 2, "edit-token");
    render(<Toolbar workspace={toolbarWorkspace()} />);

    importFile(file);

    await waitFor(() => expect(workspace.getBlockById("blur-import")).not.toBeNull());
    expect(usePipelineStore.getState().shareToken).toBeNull();
    expect(window.location.search).toBe("");
  });
});

describe("Toolbar narrow-window layout", () => {
  // Tagged actions carry a visible label that used to wrap onto a second line
  // between ~900px and ~1024px (issue #502).
  const TAGGED_ACTION_LABELS = ["Batch Run", "Select Range", "Create Macro"];

  it("collapses tagged action labels to icons and never wraps them", () => {
    render(<Toolbar workspace={toolbarWorkspace()} />);

    for (const label of TAGGED_ACTION_LABELS) {
      const button = screen.getByRole("button", { name: label });
      expect(button.className).toContain("whitespace-nowrap");
      expect(button.className).toContain("shrink-0");

      const text = within(button).getByText(label);
      expect(text.className).toContain("hidden");
      expect(text.className).toContain("xl:inline");
    }

    const run = screen.getByRole("button", { name: "Run" });
    expect(run.className).toContain("whitespace-nowrap");
    expect(run.className).toContain("shrink-0");
  });

  it("keeps the block/complexity badge outside the scrolling action strip", () => {
    usePipelineStore.setState({ blockCount: 2, complexity: "Low" });
    render(<Toolbar workspace={toolbarWorkspace()} />);

    const strip = document.querySelector(".toolbar-scroll");
    expect(strip).not.toBeNull();

    const badge = screen.getByText("2 blocks");
    expect(strip!.contains(badge)).toBe(false);
    expect(screen.getByText(/low complexity/i)).toBeDefined();
    expect(badge.closest(".shrink-0")).not.toBeNull();
  });
});

describe("Toolbar macro range picker and multi-select coexistence", () => {
  it("clears and disables multi-select while in Select Range mode", () => {
    const svgRoot1 = document.createElementNS("http://www.w3.org/2000/svg", "g");
    const svgRoot2 = document.createElementNS("http://www.w3.org/2000/svg", "g");
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const injectionDiv = document.createElement("div");
    injectionDiv.appendChild(svg);
    const listeners = new Set<(event: Blockly.Events.Abstract) => void>();

    addBlurBlock(workspace, "blur-1", 5);
    addBlurBlock(workspace, "blur-2", 7);
    const b1 = workspace.getBlockById("blur-1")!;
    const b2 = workspace.getBlockById("blur-2")!;
    (b1 as unknown as { getSvgRoot: () => SVGGElement }).getSvgRoot = () => svgRoot1;
    (b2 as unknown as { getSvgRoot: () => SVGGElement }).getSvgRoot = () => svgRoot2;

    const ws = Object.assign(workspace, {
      rendered: true,
      getParentSvg: () => svg,
      getInjectionDiv: () => injectionDiv,
      addChangeListener: (fn: (event: Blockly.Events.Abstract) => void) => {
        listeners.add(fn);
        return fn;
      },
      removeChangeListener: (fn: (event: Blockly.Events.Abstract) => void) => {
        listeners.delete(fn);
      },
    }) as unknown as Blockly.WorkspaceSvg;

    const emit = (event: Partial<Blockly.Events.Abstract> & Record<string, unknown>) => {
      for (const fn of listeners) {
        fn(event as unknown as Blockly.Events.Abstract);
      }
    };

    usePipelineStore.setState({ blockCount: 2 });
    render(<Toolbar workspace={ws} />);

    // Select both blocks via Shift-click before entering Select Range mode
    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "blur-1" });
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "blur-2" });
    });
    expect(svgRoot1.classList.contains("imagelab-multi-selected")).toBe(true);
    expect(svgRoot2.classList.contains("imagelab-multi-selected")).toBe(true);

    // Entering Select Range mode clears multi-select and blocks new selections
    fireEvent.click(screen.getByRole("button", { name: "Select Range" }));
    expect(screen.getByText(/Click the START block on the canvas/)).toBeDefined();
    expect(svgRoot1.classList.contains("imagelab-multi-selected")).toBe(false);
    expect(svgRoot2.classList.contains("imagelab-multi-selected")).toBe(false);

    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "blur-1" });
    });
    expect(svgRoot1.classList.contains("imagelab-multi-selected")).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "Cancel Selection" }));
    expect(screen.queryByText(/Click the START block on the canvas/)).toBeNull();
    expect(screen.getByRole("button", { name: "Select Range" })).toBeDefined();
  });
});
