/**
 * @vitest-environment jsdom
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type * as Blockly from "blockly";
import StepResultsPane from "../../src/components/StepResultsPane";
import { usePipelineStore } from "../../src/store/pipelineStore";
import * as pipelineApi from "../../src/api/pipeline";

const graph = {
  nodes: [{ id: "gray-1", type: "imageconversions_grayimage", params: {} }],
  edges: [],
};

vi.mock("../../src/hooks/usePipeline", () => ({
  extractExecutableGraph: () => graph,
}));

vi.mock("../../src/utils/validatePipelineGraph", () => ({
  validatePipelineGraph: vi.fn(() => ({
    valid: false,
    hasReadImage: true,
    warnings: [{ nodeId: "gray-1", nodeType: "imageconversions_grayimage", message: "Bad input" }],
  })),
}));

afterEach(() => {
  cleanup();
  usePipelineStore.getState().reset();
  vi.restoreAllMocks();
});

describe("StepResultsPane refresh", () => {
  it("validates the pipeline before re-running it", async () => {
    const execute = vi.spyOn(pipelineApi, "executePipeline");
    usePipelineStore.setState({
      originalImage: "abc",
      workspaceDirty: true,
      stepResults: [
        {
          index: 0,
          type: "imageconversions_grayimage",
          block_id: "gray-1",
          success: true,
          has_full_image: false,
        },
      ],
    });
    render(<StepResultsPane workspace={{} as Blockly.WorkspaceSvg} />);

    fireEvent.click(screen.getByTitle("Refresh step results"));

    expect(await screen.findByText("Bad input")).toBeTruthy();
    expect(execute).not.toHaveBeenCalled();
  });
});
