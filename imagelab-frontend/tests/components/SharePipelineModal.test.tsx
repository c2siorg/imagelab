/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import * as Blockly from "blockly";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";
import SharePipelineModal from "../../src/components/SharePipelineModal";
import { usePipelineStore } from "../../src/store/pipelineStore";
import * as persistenceApi from "../../src/api/persistence";

let workspace: Blockly.Workspace;

function modalWorkspace(): Blockly.WorkspaceSvg {
  return workspace as unknown as Blockly.WorkspaceSvg;
}

const activeShare: persistenceApi.PipelineShareSummary = {
  id: "share-active",
  version_number: 2,
  permission: "edit",
  expires_at: null,
  created_at: "2026-12-30T10:00:00Z",
  is_expired: false,
};

const expiredShare: persistenceApi.PipelineShareSummary = {
  id: "share-expired",
  version_number: 1,
  permission: "view",
  expires_at: "2026-12-01T10:00:00Z",
  created_at: "2026-11-30T10:00:00Z",
  is_expired: true,
};

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

beforeEach(() => {
  usePipelineStore.getState().reset();
  usePipelineStore.getState().setCurrentPipeline("pipe-1", "Demo Pipeline", 2);
  workspace = new Blockly.Workspace();
});

afterEach(() => {
  cleanup();
  workspace.dispose();
  vi.restoreAllMocks();
});

describe("SharePipelineModal share management", () => {
  it("loads active and expired share links and refreshes after creating a new one", async () => {
    const listSpy = vi
      .spyOn(persistenceApi, "listPipelineShares")
      .mockResolvedValueOnce([expiredShare])
      .mockResolvedValueOnce([activeShare, expiredShare]);
    vi.spyOn(persistenceApi, "createShareToken").mockResolvedValue({ token: "tok-123" });

    render(<SharePipelineModal workspace={modalWorkspace()} onClose={vi.fn()} />);

    await screen.findByText("Expired");
    expect(screen.getByText("v1")).toBeTruthy();
    expect(screen.getByText("View")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Generate Share Link" }));

    await waitFor(() => expect(listSpy).toHaveBeenCalledTimes(2));
    await screen.findByText("Edit");
    const list = screen.getByRole("list");
    expect(within(list).getByText("v2")).toBeTruthy();
  });

  it("revokes a share link only after confirmation and guards Escape", async () => {
    vi.spyOn(persistenceApi, "listPipelineShares").mockResolvedValue([activeShare]);
    const revokeSpy = vi.spyOn(persistenceApi, "revokePipelineShare").mockResolvedValue(undefined);
    const onClose = vi.fn();

    render(<SharePipelineModal workspace={modalWorkspace()} onClose={onClose} />);
    await screen.findByText("Edit");

    fireEvent.click(screen.getByRole("button", { name: "Revoke edit share link for v2" }));
    await screen.findByRole("alertdialog");

    // Escape closes ConfirmDialog without closing SharePipelineModal
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(onClose).not.toHaveBeenCalled();
    expect(revokeSpy).not.toHaveBeenCalled();

    // Confirming revokes and removes the link
    fireEvent.click(screen.getByRole("button", { name: "Revoke edit share link for v2" }));
    await screen.findByRole("alertdialog");
    fireEvent.click(screen.getByRole("button", { name: "Revoke" }));

    await waitFor(() => expect(revokeSpy).toHaveBeenCalledWith("pipe-1", "share-active"));
    await screen.findByText("No share links created yet.");
  });

  it("displays an error when listing or revoking share links fails", async () => {
    vi.spyOn(persistenceApi, "listPipelineShares").mockRejectedValueOnce(
      new Error("Could not load shares"),
    );

    render(<SharePipelineModal workspace={modalWorkspace()} onClose={vi.fn()} />);
    await screen.findByText("Could not load shares");

    cleanup();

    vi.spyOn(persistenceApi, "listPipelineShares").mockResolvedValue([activeShare]);
    vi.spyOn(persistenceApi, "revokePipelineShare").mockRejectedValue(
      new Error("Revoke request failed"),
    );

    render(<SharePipelineModal workspace={modalWorkspace()} onClose={vi.fn()} />);
    await screen.findByText("Edit");

    fireEvent.click(screen.getByRole("button", { name: "Revoke edit share link for v2" }));
    fireEvent.click(screen.getByRole("button", { name: "Revoke" }));

    await screen.findByText("Revoke request failed");
    expect(screen.getByText("Edit")).toBeTruthy();
  });
});
