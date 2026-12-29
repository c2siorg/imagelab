/**
 * @vitest-environment jsdom
 */
import { describe, it, expect, vi, beforeAll, beforeEach, afterEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import * as Blockly from "blockly";
import { lookupShareToken, type SharedPipeline } from "../../src/api/persistence";
import { registerReadImageExtension } from "../../src/blocks/extensions/readImageExtension";
import {
  IMAGE_STORAGE_KEY,
  loadPersistedImageState,
  saveImageState,
} from "../../src/hooks/imagePersistence";
import { useShareFromUrl } from "../../src/hooks/useShareFromUrl";
import { usePipelineStore } from "../../src/store/pipelineStore";
import { loadWorkspaceState } from "../../src/utils/workspaceLoad";

vi.mock("../../src/api/persistence", () => ({
  lookupShareToken: vi.fn(),
}));

const SHARED_WORKSPACE = {
  blocks: { languageVersion: 0, blocks: [{ type: "test_gray" }] },
};

const SHARED_WORKSPACE_WITH_READ_IMAGE = {
  blocks: {
    languageVersion: 0,
    blocks: [{ type: "basic_readimage", fields: { filename_label: "sender.png" } }],
  },
};

const SAVED_IMAGE = {
  image: "USER_IMG",
  format: "png",
  filename: "my_photo.png",
};

function makeShared(
  permission: SharedPipeline["permission"],
  workspaceJson: SharedPipeline["workspace_json"] = SHARED_WORKSPACE,
): SharedPipeline {
  return {
    pipeline_id: "shared-id",
    pipeline_name: "Shared Pipeline",
    version_number: 1,
    permission,
    workspace_json: workspaceJson,
    pipeline_json: { nodes: [], edges: [] },
  };
}

function readImageLabel(ws: Blockly.WorkspaceSvg): string | null {
  const block = ws.getBlocksByType("basic_readimage", false)[0];
  return block ? (block.getFieldValue("filename_label") as string) : null;
}

function makeWorkspace(withReadImage: boolean): Blockly.WorkspaceSvg {
  const ws = new Blockly.Workspace();
  if (withReadImage) {
    ws.newBlock("basic_readimage");
  }
  ws.newBlock("test_gray");
  return ws as unknown as Blockly.WorkspaceSvg;
}

beforeAll(() => {
  registerReadImageExtension();
  Blockly.common.defineBlocksWithJsonArray([
    {
      type: "basic_readimage",
      message0: "Read image %1",
      args0: [{ type: "field_label_serializable", name: "filename_label", text: "No image" }],
      extensions: ["read_image_upload"],
    },
    {
      type: "test_gray",
      message0: "Gray",
    },
  ]);
});

describe("useShareFromUrl saved image preservation", () => {
  beforeEach(() => {
    localStorage.clear();
    usePipelineStore.getState().clearShareContext();
    usePipelineStore
      .getState()
      .setOriginalImage(SAVED_IMAGE.image, SAVED_IMAGE.format, SAVED_IMAGE.filename);
    vi.mocked(lookupShareToken).mockReset();
  });

  afterEach(() => {
    usePipelineStore.getState().clearShareContext();
  });

  it.each([
    { permission: "view" as const, withReadImage: true },
    { permission: "view" as const, withReadImage: false },
    { permission: "edit" as const, withReadImage: true },
    { permission: "edit" as const, withReadImage: false },
  ])(
    "clears in-memory image while keeping localStorage for $permission link (Read Image: $withReadImage)",
    async ({ permission, withReadImage }) => {
      const ws = makeWorkspace(withReadImage);
      vi.mocked(lookupShareToken).mockResolvedValue(makeShared(permission));

      renderHook(() => useShareFromUrl({ workspace: ws, shareToken: `tok-${permission}` }));

      await waitFor(() => {
        expect(usePipelineStore.getState().shareToken).toBe(`tok-${permission}`);
      });

      expect(usePipelineStore.getState().originalImage).toBeNull();
      expect(loadPersistedImageState()).toEqual(SAVED_IMAGE);
      ws.dispose();
    },
  );

  it("keeps clearing memory and localStorage on default workspace replacement", () => {
    const ws = makeWorkspace(true);

    loadWorkspaceState(ws, SHARED_WORKSPACE);

    expect(usePipelineStore.getState().originalImage).toBeNull();
    expect(loadPersistedImageState()).toBeNull();
    ws.dispose();
  });
});

describe("useShareFromUrl pending startup and recovery", () => {
  beforeEach(() => {
    localStorage.clear();
    window.history.replaceState({}, "", "/");
    usePipelineStore.getState().reset();
    vi.mocked(lookupShareToken).mockReset();
  });

  afterEach(() => {
    window.history.replaceState({}, "", "/");
    usePipelineStore.getState().clearShareContext();
  });

  it.each(["view", "edit"] as const)(
    "keeps saved image out of memory and unchanged in storage while %s lookup is pending and after it resolves",
    async (permission) => {
      saveImageState(SAVED_IMAGE);
      const rawImage = localStorage.getItem(IMAGE_STORAGE_KEY);
      const ws = makeWorkspace(true);
      let resolveLookup!: (value: SharedPipeline) => void;
      vi.mocked(lookupShareToken).mockReturnValue(
        new Promise<SharedPipeline>((resolve) => {
          resolveLookup = resolve;
        }),
      );

      const { result } = renderHook(() =>
        useShareFromUrl({ workspace: ws, shareToken: `tok-${permission}` }),
      );

      expect(result.current.isResolvingShare).toBe(true);
      expect(usePipelineStore.getState().originalImage).toBeNull();
      expect(usePipelineStore.getState().imageFilename).toBeNull();
      expect(readImageLabel(ws)).toBe("No image");
      expect(localStorage.getItem(IMAGE_STORAGE_KEY)).toBe(rawImage);

      await act(async () => {
        resolveLookup(makeShared(permission, SHARED_WORKSPACE_WITH_READ_IMAGE));
      });

      await waitFor(() => {
        expect(usePipelineStore.getState().shareToken).toBe(`tok-${permission}`);
      });

      expect(usePipelineStore.getState().originalImage).toBeNull();
      expect(usePipelineStore.getState().imageFilename).toBeNull();
      expect(readImageLabel(ws)).toBe("No image");
      expect(localStorage.getItem(IMAGE_STORAGE_KEY)).toBe(rawImage);
      ws.dispose();
    },
  );

  it("restores the saved image and label when share lookup fails and no share context is active", async () => {
    saveImageState(SAVED_IMAGE);
    window.history.replaceState({}, "", "/?share=bad-token");
    const ws = makeWorkspace(true);
    vi.mocked(lookupShareToken).mockRejectedValue(new Error("Expired link"));

    const { result } = renderHook(() =>
      useShareFromUrl({ workspace: ws, shareToken: "bad-token" }),
    );

    await waitFor(() => {
      expect(result.current.shareError).toBe("Expired link");
    });

    expect(window.location.search).toBe("");
    expect(usePipelineStore.getState().originalImage).toBe(SAVED_IMAGE.image);
    expect(usePipelineStore.getState().imageFilename).toBe(SAVED_IMAGE.filename);
    expect(readImageLabel(ws)).toBe(SAVED_IMAGE.filename);
    ws.dispose();
  });

  it("does not restore the saved image on lookup failure when a share context is already active", async () => {
    saveImageState(SAVED_IMAGE);
    const ws = makeWorkspace(true);
    usePipelineStore.getState().setShareViewContext("Shared", 1, "active-token");
    vi.mocked(lookupShareToken).mockRejectedValue(new Error("Temporary error"));

    const { result } = renderHook(() =>
      useShareFromUrl({ workspace: ws, shareToken: "active-token" }),
    );

    await waitFor(() => {
      expect(result.current.shareError).toBe("Temporary error");
    });

    expect(usePipelineStore.getState().originalImage).toBeNull();
    expect(readImageLabel(ws)).toBe("No image");
    ws.dispose();
  });

  it("restores the saved image and label when a clone prompt is cancelled", async () => {
    saveImageState(SAVED_IMAGE);
    const rawImage = localStorage.getItem(IMAGE_STORAGE_KEY);
    window.history.replaceState({}, "", "/?share=clone-token");
    const ws = makeWorkspace(true);
    vi.mocked(lookupShareToken).mockResolvedValue(makeShared("clone"));

    const { result } = renderHook(() =>
      useShareFromUrl({ workspace: ws, shareToken: "clone-token" }),
    );

    await waitFor(() => {
      expect(result.current.showClonePrompt).toBe(true);
    });

    expect(usePipelineStore.getState().originalImage).toBeNull();
    expect(localStorage.getItem(IMAGE_STORAGE_KEY)).toBe(rawImage);

    act(() => {
      result.current.dismissClonePrompt();
    });

    expect(result.current.showClonePrompt).toBe(false);
    expect(result.current.shareError).toBe("Clone cancelled.");
    expect(window.location.search).toBe("");
    expect(usePipelineStore.getState().originalImage).toBe(SAVED_IMAGE.image);
    expect(usePipelineStore.getState().imageFilename).toBe(SAVED_IMAGE.filename);
    expect(readImageLabel(ws)).toBe(SAVED_IMAGE.filename);
    ws.dispose();
  });

  it.each([true, false])(
    "preserves and restores the saved image when accepting a clone (prior Read Image: %s)",
    async (withReadImage) => {
      saveImageState(SAVED_IMAGE);
      window.history.replaceState({}, "", "/?share=clone-token");
      const ws = makeWorkspace(withReadImage);
      vi.mocked(lookupShareToken).mockResolvedValue(makeShared("clone"));

      const { result } = renderHook(() =>
        useShareFromUrl({ workspace: ws, shareToken: "clone-token" }),
      );

      await waitFor(() => {
        expect(result.current.showClonePrompt).toBe(true);
      });

      loadWorkspaceState(ws, SHARED_WORKSPACE_WITH_READ_IMAGE, { preservePersistedImage: true });
      act(() => {
        result.current.handleCloneComplete("cloned-id", "My Clone");
      });

      expect(result.current.showClonePrompt).toBe(false);
      expect(usePipelineStore.getState().shareToken).toBeNull();
      expect(window.location.search).toBe("");
      expect(usePipelineStore.getState().originalImage).toBe(SAVED_IMAGE.image);
      expect(usePipelineStore.getState().imageFilename).toBe(SAVED_IMAGE.filename);
      expect(readImageLabel(ws)).toBe(SAVED_IMAGE.filename);
      expect(loadPersistedImageState()).toEqual(SAVED_IMAGE);
      ws.dispose();
    },
  );

  it("preserves and restores the saved image when a shared workspace creates a Read Image block before failing to load", async () => {
    saveImageState(SAVED_IMAGE);
    window.history.replaceState({}, "", "/?share=broken-share");
    const ws = makeWorkspace(true);
    const brokenShared = {
      blocks: {
        languageVersion: 0,
        blocks: [
          { type: "basic_readimage", id: "shared-read" },
          { type: "not_a_real_block", id: "bad-block" },
        ],
      },
    };
    vi.mocked(lookupShareToken).mockResolvedValue(makeShared("view", brokenShared));

    const { result } = renderHook(() =>
      useShareFromUrl({ workspace: ws, shareToken: "broken-share" }),
    );

    await waitFor(() => {
      expect(result.current.shareError).not.toBeNull();
    });

    expect(window.location.search).toBe("");
    expect(loadPersistedImageState()).toEqual(SAVED_IMAGE);
    expect(usePipelineStore.getState().originalImage).toBe(SAVED_IMAGE.image);
    expect(usePipelineStore.getState().imageFilename).toBe(SAVED_IMAGE.filename);
    expect(readImageLabel(ws)).toBe(SAVED_IMAGE.filename);

    // Suppression must be released after rollback so later manual deletion still clears storage.
    ws.getBlocksByType("basic_readimage", false)[0].dispose(false);
    expect(usePipelineStore.getState().originalImage).toBeNull();
    expect(loadPersistedImageState()).toBeNull();
    ws.dispose();
  });
});
