/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type * as Blockly from "blockly";
import VersionHistoryModal from "../../src/components/VersionHistoryModal";
import { usePipelineStore } from "../../src/store/pipelineStore";
import * as persistenceApi from "../../src/api/persistence";

const versions: persistenceApi.VersionSummary[] = [
  {
    id: "ver-1",
    pipeline_id: "pipe-a",
    version_number: 1,
    change_note: "Initial",
    created_at: "2026-12-01T00:00:00Z",
  },
];

describe("VersionHistoryModal Escape handling", () => {
  beforeEach(() => {
    usePipelineStore.getState().reset();
    usePipelineStore.setState({ currentPipelineId: "pipe-a", currentPipelineName: "Pipeline A" });
    vi.restoreAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("closes only the restore confirmation dialog when Escape is pressed", async () => {
    vi.spyOn(persistenceApi, "listVersions").mockResolvedValue(versions);
    const onClose = vi.fn();

    render(<VersionHistoryModal workspace={{} as Blockly.WorkspaceSvg} onClose={onClose} />);
    await screen.findByText("v1");
    fireEvent.click(screen.getByRole("button", { name: "Restore" }));
    expect(screen.getByText("Restore Version")).toBeTruthy();

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByText("Restore Version")).toBeNull();
    expect(onClose).not.toHaveBeenCalled();

    // Once the confirmation is closed, Escape dismisses VersionHistoryModal normally.
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
