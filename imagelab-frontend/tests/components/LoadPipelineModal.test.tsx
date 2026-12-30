/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import * as Blockly from "blockly";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";
import LoadPipelineModal from "../../src/components/LoadPipelineModal";
import SavePipelineModal from "../../src/components/SavePipelineModal";
import { usePipelineStore } from "../../src/store/pipelineStore";
import * as persistenceApi from "../../src/api/persistence";

let workspace: Blockly.Workspace;

function modalWorkspace(): Blockly.WorkspaceSvg {
  return workspace as unknown as Blockly.WorkspaceSvg;
}

const pipelineA: persistenceApi.Pipeline = {
  owner_id: null,
  id: "pipe-a",
  name: "Pipeline A",
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

const pipelineB: persistenceApi.Pipeline = {
  owner_id: null,
  id: "pipe-b",
  name: "Pipeline B",
  created_at: "2026-12-02T00:00:00Z",
  updated_at: "2026-12-02T00:00:00Z",
};

const pipelineC: persistenceApi.Pipeline = {
  owner_id: null,
  id: "pipe-c",
  name: "Pipeline C",
  created_at: "2026-12-03T00:00:00Z",
  updated_at: "2026-12-03T00:00:00Z",
};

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

describe("LoadPipelineModal share context handling", () => {
  it("clears share context when loading another pipeline so Save targets the loaded pipeline", async () => {
    usePipelineStore.getState().setShareEditContext("pipe-a", "Pipeline A", 2, "token-a");
    vi.spyOn(persistenceApi, "listPipelines").mockResolvedValue([pipelineB]);
    vi.spyOn(persistenceApi, "getPipelineLatest").mockResolvedValue({
      id: "ver-b5",
      pipeline_id: "pipe-b",
      version_number: 5,
      workspace_json: {},
      pipeline_json: { nodes: [], edges: [] },
      change_note: null,
      created_at: "2026-12-02T00:00:00Z",
    });
    const createVersionSpy = vi.spyOn(persistenceApi, "createVersion").mockResolvedValue({
      id: "ver-b6",
      pipeline_id: "pipe-b",
      version_number: 6,
      workspace_json: {},
      pipeline_json: { nodes: [], edges: [] },
      change_note: null,
      created_at: "2026-12-02T01:00:00Z",
    });
    const createSharedVersionSpy = vi.spyOn(persistenceApi, "createSharedVersion");
    const onClose = vi.fn();

    render(<LoadPipelineModal workspace={modalWorkspace()} onClose={onClose} />);
    await screen.findByText("Pipeline B");
    fireEvent.click(screen.getByRole("button", { name: "Load" }));

    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
    const state = usePipelineStore.getState();
    expect(state.currentPipelineId).toBe("pipe-b");
    expect(state.currentPipelineName).toBe("Pipeline B");
    expect(state.currentVersionNumber).toBe(5);
    expect(state.shareToken).toBeNull();
    expect(state.sharedPipelineName).toBeNull();
    expect(state.sharedVersionNumber).toBeNull();
    expect(state.isReadOnly).toBe(false);

    cleanup();
    render(<SavePipelineModal workspace={modalWorkspace()} onClose={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(createVersionSpy).toHaveBeenCalledTimes(1));
    expect(createVersionSpy).toHaveBeenCalledWith("pipe-b", expect.any(Object));
    expect(createSharedVersionSpy).not.toHaveBeenCalled();
  });

  it("clears share context when deleting the active shared pipeline", async () => {
    usePipelineStore.getState().setShareEditContext("pipe-a", "Pipeline A", 2, "token-a");
    vi.spyOn(persistenceApi, "listPipelines").mockResolvedValue([pipelineA]);
    vi.spyOn(persistenceApi, "deletePipeline").mockResolvedValue(undefined);

    render(<LoadPipelineModal workspace={modalWorkspace()} onClose={vi.fn()} />);
    await screen.findByText("Pipeline A");
    fireEvent.click(screen.getByTitle("Delete pipeline"));
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));

    await waitFor(() => expect(usePipelineStore.getState().currentPipelineId).toBeNull());
    const state = usePipelineStore.getState();
    expect(state.shareToken).toBeNull();
    expect(state.sharedPipelineName).toBeNull();
    expect(state.sharedVersionNumber).toBeNull();
    expect(state.isReadOnly).toBe(false);
  });

  it("keeps share context when deleting a different pipeline", async () => {
    usePipelineStore.getState().setShareEditContext("pipe-a", "Pipeline A", 2, "token-a");
    vi.spyOn(persistenceApi, "listPipelines").mockResolvedValue([pipelineC]);
    vi.spyOn(persistenceApi, "deletePipeline").mockResolvedValue(undefined);

    render(<LoadPipelineModal workspace={modalWorkspace()} onClose={vi.fn()} />);
    await screen.findByText("Pipeline C");
    fireEvent.click(screen.getByTitle("Delete pipeline"));
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));

    await waitFor(() => expect(screen.queryByText("Pipeline C")).toBeNull());
    const state = usePipelineStore.getState();
    expect(state.currentPipelineId).toBe("pipe-a");
    expect(state.shareToken).toBe("token-a");
    expect(state.sharedPipelineName).toBe("Pipeline A");
    expect(state.sharedVersionNumber).toBe(2);
  });

  it("keeps share context when loading another pipeline fails", async () => {
    usePipelineStore.getState().setShareEditContext("pipe-a", "Pipeline A", 2, "token-a");
    vi.spyOn(persistenceApi, "listPipelines").mockResolvedValue([pipelineB]);
    vi.spyOn(persistenceApi, "getPipelineLatest").mockResolvedValue({
      id: "ver-b5",
      pipeline_id: "pipe-b",
      version_number: 5,
      workspace_json: { blocks: { languageVersion: 0, blocks: [{ type: "not_a_real_block" }] } },
      pipeline_json: { nodes: [], edges: [] },
      change_note: null,
      created_at: "2026-12-02T00:00:00Z",
    });

    render(<LoadPipelineModal workspace={modalWorkspace()} onClose={vi.fn()} />);
    await screen.findByText("Pipeline B");
    fireEvent.click(screen.getByRole("button", { name: "Load" }));

    await screen.findByText(/not_a_real_block|Invalid block type|Failed to load/i);
    const state = usePipelineStore.getState();
    expect(state.currentPipelineId).toBe("pipe-a");
    expect(state.shareToken).toBe("token-a");
  });
});

describe("LoadPipelineModal inline rename", () => {
  it("renames a pipeline with Enter and syncs active pipeline name in store", async () => {
    usePipelineStore.getState().setCurrentPipeline("pipe-a", "Pipeline A", 3);
    vi.spyOn(persistenceApi, "listPipelines").mockResolvedValue([pipelineA]);
    const renameSpy = vi.spyOn(persistenceApi, "renamePipeline").mockResolvedValue({
      ...pipelineA,
      name: "Edge Detector",
      updated_at: "2026-12-30T12:00:00Z",
    });

    render(<LoadPipelineModal workspace={modalWorkspace()} onClose={vi.fn()} />);
    await screen.findByText("Pipeline A");

    fireEvent.click(screen.getByRole("button", { name: "Rename pipeline" }));
    const input = screen.getByRole("textbox", { name: "Rename pipeline" });
    fireEvent.change(input, { target: { value: "  Edge Detector  " } });
    fireEvent.keyDown(input, { key: "Enter" });

    await waitFor(() => expect(renameSpy).toHaveBeenCalledWith("pipe-a", "Edge Detector"));
    await screen.findByText("Edge Detector");
    expect(usePipelineStore.getState().currentPipelineName).toBe("Edge Detector");
    expect(usePipelineStore.getState().currentVersionNumber).toBe(3);
  });

  it("cancels inline rename on Escape without closing the modal", async () => {
    vi.spyOn(persistenceApi, "listPipelines").mockResolvedValue([pipelineA]);
    const renameSpy = vi.spyOn(persistenceApi, "renamePipeline");
    const onClose = vi.fn();

    render(<LoadPipelineModal workspace={modalWorkspace()} onClose={onClose} />);
    await screen.findByText("Pipeline A");

    fireEvent.click(screen.getByRole("button", { name: "Rename pipeline" }));
    const input = screen.getByRole("textbox", { name: "Rename pipeline" });
    fireEvent.change(input, { target: { value: "Changed" } });
    fireEvent.keyDown(input, { key: "Escape" });

    expect(onClose).not.toHaveBeenCalled();
    expect(renameSpy).not.toHaveBeenCalled();
    expect(screen.getByText("Pipeline A")).toBeTruthy();
  });

  it("rejects blank names and surfaces API errors", async () => {
    vi.spyOn(persistenceApi, "listPipelines").mockResolvedValue([pipelineA]);
    const renameSpy = vi
      .spyOn(persistenceApi, "renamePipeline")
      .mockRejectedValue(new Error("Server rejected rename"));

    render(<LoadPipelineModal workspace={modalWorkspace()} onClose={vi.fn()} />);
    await screen.findByText("Pipeline A");

    fireEvent.click(screen.getByRole("button", { name: "Rename pipeline" }));
    const input = screen.getByRole("textbox", { name: "Rename pipeline" });
    fireEvent.change(input, { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: "Save rename" }));

    await screen.findByText("Pipeline name cannot be empty.");
    expect(renameSpy).not.toHaveBeenCalled();

    fireEvent.change(input, { target: { value: "New Name" } });
    fireEvent.click(screen.getByRole("button", { name: "Save rename" }));

    await screen.findByText("Server rejected rename");
  });
});
