/**
 * @vitest-environment jsdom
 */
import { afterEach, describe, expect, it } from "vitest";
import type * as Blockly from "blockly";
import { loadPersistedImageState, saveImageState } from "../../hooks/imagePersistence";
import { usePipelineStore } from "../pipelineStore";

afterEach(() => {
  localStorage.clear();
  window.history.replaceState({}, "", "/");
  usePipelineStore.getState().clearShareContext();
});

describe("pipelineStepCount", () => {
  it("is cleared when workspace block stats are refreshed", () => {
    usePipelineStore.getState().setPipelineStepCount(3);

    usePipelineStore.getState().updateBlockStats({
      getAllBlocks: () => [],
    } as unknown as Blockly.WorkspaceSvg);

    expect(usePipelineStore.getState().pipelineStepCount).toBeNull();
  });

  it("is cleared when the store is reset", () => {
    usePipelineStore.getState().setPipelineStepCount(3);

    usePipelineStore.getState().reset();

    expect(usePipelineStore.getState().pipelineStepCount).toBeNull();
  });
});

describe("share context URL and persisted image handling", () => {
  const savedImage = { image: "USER_IMG", format: "png", filename: "photo.png" };

  it("clears the URL share token when clearShareContext is called", () => {
    window.history.replaceState({}, "", "/?share=edit-token");
    usePipelineStore.getState().setShareEditContext("pipe-1", "Shared", 1, "edit-token");

    usePipelineStore.getState().clearShareContext();

    expect(usePipelineStore.getState().shareToken).toBeNull();
    expect(window.location.search).toBe("");
  });

  it.each(["view", "edit"] as const)(
    "preserves the saved image and clears the URL token when reset is called during a %s share",
    (permission) => {
      saveImageState(savedImage);
      window.history.replaceState({}, "", "/?share=share-token");
      if (permission === "view") {
        usePipelineStore.getState().setShareViewContext("Shared", 1, "share-token");
      } else {
        usePipelineStore.getState().setShareEditContext("pipe-1", "Shared", 1, "share-token");
      }

      usePipelineStore.getState().reset();

      expect(usePipelineStore.getState().shareToken).toBeNull();
      expect(usePipelineStore.getState().isReadOnly).toBe(false);
      expect(window.location.search).toBe("");
      expect(loadPersistedImageState()).toEqual(savedImage);
    },
  );

  it("clears the saved image when reset is called outside a share", () => {
    saveImageState(savedImage);
    usePipelineStore.getState().clearShareContext();

    usePipelineStore.getState().reset();

    expect(loadPersistedImageState()).toBeNull();
  });
});
