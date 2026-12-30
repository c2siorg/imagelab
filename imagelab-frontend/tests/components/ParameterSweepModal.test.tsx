/**
 * @vitest-environment jsdom
 */
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import * as Blockly from "blockly";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SweepResponse } from "../../src/api/sweep";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";
import ParameterSweepModal from "../../src/components/Sweep/ParameterSweepModal";
import { usePipelineStore } from "../../src/store/pipelineStore";

// The sweep request is tested with the hook, so here it is replaced by values each test chooses
const sweep = vi.hoisted(() => ({ value: {} as Record<string, unknown> }));
vi.mock("../../src/hooks/useParameterSweep", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../src/hooks/useParameterSweep")>()),
  useParameterSweep: () => sweep.value,
}));

const graph = vi.hoisted(() => ({ value: { nodes: [] as { id: string }[], edges: [] } }));
vi.mock("../../src/hooks/usePipeline", () => ({
  extractExecutableGraph: () => graph.value,
}));

function sweepState(overrides: Record<string, unknown> = {}) {
  return { run: vi.fn(), reset: vi.fn(), status: "idle", result: null, error: null, ...overrides };
}

function numberField(
  name: string,
  value: number,
  min: number,
  max: number,
  precision = 1,
  validator: ((value: number) => number | null) | null = null,
) {
  return {
    name,
    getValue: () => value,
    getMin: () => min,
    getMax: () => max,
    getPrecision: () => precision,
    getValidator: () => validator,
  };
}

// Like the odd_kernel_validator extension: whole, at least 1, and odd
const oddKernel = (value: number) => {
  const whole = Math.max(1, Math.round(value));
  return whole % 2 === 0 ? whole + 1 : whole;
};

const binary = {
  id: "bin-1",
  type: "imageconversions_graytobinary",
  inputList: [
    { fieldRow: [{ name: undefined }, numberField("thresholdValue", 127, 0, 255)] },
    { fieldRow: [numberField("maxValue", 255, 0, 255)] },
  ],
  getFieldValue: () => null,
  setFieldValue: vi.fn(),
};
const gray = {
  id: "gray-1",
  type: "imageconversions_grayimage",
  inputList: [{ fieldRow: [] }],
  getFieldValue: () => null,
};
const gabor = {
  id: "gabor-1",
  type: "filtering_gaborfilter",
  inputList: [{ fieldRow: [numberField("lambda_", 10, 0, 10, 0.5)] }],
  getFieldValue: () => null,
};
const contrast = {
  id: "contrast-1",
  type: "imageconversions_brightnessandcontrast",
  // No precision: a float setting whose current value happens to be whole
  inputList: [{ fieldRow: [numberField("contrastValue", 1, 0, 3, 0)] }],
  getFieldValue: () => null,
};
const gaussian = {
  id: "gauss-1",
  type: "blurring_applygaussianblur",
  inputList: [{ fieldRow: [numberField("widthSize", 5, 1, 11, 1, oddKernel)] }],
  getFieldValue: () => null,
};
const savedMacro = {
  id: "macro-1",
  type: "macro_8f2c",
  inputList: [{ fieldRow: [numberField("thresholdValue", 127, 0, 255)] }],
  getFieldValue: () => null,
};
const blend = {
  id: "blend-1",
  type: "macro_blend",
  inputList: [{ fieldRow: [numberField("alpha", 0.5, 0, 1, 0.1)] }],
  getFieldValue: () => null,
};
const flip = {
  id: "flip-1",
  type: "geometric_flipimage",
  inputList: [
    {
      fieldRow: [
        {
          name: "flipCode",
          getValue: () => "1",
          getOptions: () => [
            ["Horizontal", "1"],
            ["Vertical", "0"],
          ],
        },
      ],
    },
  ],
  getFieldValue: () => null,
};
const BLOCKS: Record<string, unknown> = {
  "bin-1": binary,
  "gray-1": gray,
  "gabor-1": gabor,
  "contrast-1": contrast,
  "gauss-1": gaussian,
  "macro-1": savedMacro,
  "blend-1": blend,
  "flip-1": flip,
};
const workspace = {
  getBlockById: (id: string) => BLOCKS[id] ?? null,
} as unknown as Blockly.WorkspaceSvg;

const RESULT: SweepResponse = {
  success: true,
  prefix_cached: true,
  total_ms: 41.6,
  variants: [
    {
      params: { thresholdValue: 0 },
      image: "QQ==",
      image_format: "png",
      latency_ms: 4.2,
      error: null,
    },
    {
      params: { thresholdValue: 85 },
      image: "Qg==",
      image_format: "png",
      latency_ms: 6.1,
      error: null,
    },
    {
      params: { thresholdValue: 170 },
      image: null,
      image_format: "png",
      latency_ms: 1,
      error: "Bad value",
    },
  ],
};

function renderModal(props: { onClose?: () => void; onApplied?: () => void } = {}) {
  const onClose = props.onClose ?? vi.fn();
  const onApplied = props.onApplied ?? vi.fn();
  render(<ParameterSweepModal workspace={workspace} onClose={onClose} onApplied={onApplied} />);
  return { onClose, onApplied };
}

const compareButton = () => screen.getByRole("button", { name: "Compare" }) as HTMLButtonElement;

beforeEach(() => {
  sweep.value = sweepState();
  graph.value = { nodes: [{ id: "gray-1" }, { id: "bin-1" }], edges: [] };
  binary.setFieldValue.mockClear();
  usePipelineStore.setState({ originalImage: "SU1H", imageFormat: "png" });
});

afterEach(() => {
  cleanup();
  usePipelineStore.setState({ originalImage: null, imageFormat: "png" });
});

describe("ParameterSweepModal setup", () => {
  it("offers only the blocks that have settings, and starts with the first setting", () => {
    renderModal();

    const block = screen.getByRole("combobox", { name: "Block" });
    expect(within(block).getAllByRole("option")).toHaveLength(1);
    const setting = within(screen.getByRole("group", { name: "Setting 1" }));
    expect((setting.getByRole("combobox") as HTMLSelectElement).value).toBe("thresholdValue");
    expect(setting.getByText("0, 85, 170, 255")).toBeTruthy();
  });

  it("names a real block by its label", () => {
    setupBlocklyFields();
    registerAllBlocks();
    const ws = new Blockly.Workspace();
    const real = ws.newBlock("imageconversions_graytobinary");
    graph.value = { nodes: [{ id: real.id }], edges: [] };
    render(
      <ParameterSweepModal
        workspace={ws as Blockly.WorkspaceSvg}
        onClose={vi.fn()}
        onApplied={vi.fn()}
      />,
    );

    expect(screen.getByRole("option", { name: "Gray to Binary" })).toBeTruthy();
    expect(screen.getByText("0, 84.67, 169.33, 254")).toBeTruthy();
    ws.dispose();
  });

  it("explains when no block has a setting to compare", () => {
    graph.value = { nodes: [{ id: "gray-1" }], edges: [] };
    renderModal();

    expect(screen.getByText(/None of the blocks in this pipeline/)).toBeTruthy();
  });

  it("updates the values when min, max or steps change", () => {
    renderModal();
    const setting = within(screen.getByRole("group", { name: "Setting 1" }));
    fireEvent.change(setting.getByLabelText("min"), { target: { value: "50" } });
    fireEvent.change(setting.getByLabelText("max"), { target: { value: "200" } });

    expect(setting.getByText("50, 100, 150, 200")).toBeTruthy();
  });

  it("keeps the values inside the field's min and max", () => {
    renderModal();
    const setting = within(screen.getByRole("group", { name: "Setting 1" }));
    fireEvent.change(setting.getByLabelText("min"), { target: { value: "-10" } });

    expect(setting.getByText("0, 78, 167, 255")).toBeTruthy();
  });

  it("rounds the values to the field's precision", () => {
    graph.value = { nodes: [{ id: "gabor-1" }], edges: [] };
    renderModal();

    expect(screen.getByText("0, 3.5, 6.5, 10")).toBeTruthy();
  });

  it("gives no values when a box is empty", () => {
    renderModal();
    const setting = within(screen.getByRole("group", { name: "Setting 1" }));
    fireEvent.change(setting.getByLabelText("max"), { target: { value: "" } });

    expect(setting.getByText("No values")).toBeTruthy();
    expect(compareButton().disabled).toBe(true);
  });

  it("forgets the last result when another block is chosen", () => {
    graph.value = { nodes: [{ id: "bin-1" }, { id: "gabor-1" }], edges: [] };
    renderModal();
    fireEvent.change(screen.getByRole("combobox", { name: "Block" }), {
      target: { value: "gabor-1" },
    });

    expect(sweep.value.reset).toHaveBeenCalled();
  });

  it("adds a second setting without repeating the first, and removes it again", () => {
    renderModal();
    fireEvent.click(screen.getByRole("button", { name: "Add a second setting" }));

    const second = within(screen.getByRole("group", { name: "Setting 2" }));
    expect((second.getByRole("combobox") as HTMLSelectElement).value).toBe("maxValue");
    expect(second.queryByRole("option", { name: "thresholdValue" })).toBeNull();
    expect(screen.getByText("16 of at most 16 variants")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Remove setting 2" }));
    expect(screen.queryByRole("group", { name: "Setting 2" })).toBeNull();
  });

  it("blocks more than 16 variants", () => {
    renderModal();
    fireEvent.click(screen.getByRole("button", { name: "Add a second setting" }));
    const second = within(screen.getByRole("group", { name: "Setting 2" }));
    fireEvent.change(second.getByLabelText("steps"), { target: { value: "5" } });

    expect(screen.getByText("20 of at most 16 variants")).toBeTruthy();
    expect(compareButton().disabled).toBe(true);
  });

  it("does not offer a saved macro, but offers a built-in block such as Parallel Blend", () => {
    graph.value = { nodes: [{ id: "macro-1" }, { id: "blend-1" }], edges: [] };
    renderModal();

    const options = within(screen.getByRole("combobox", { name: "Block" })).getAllByRole("option");
    expect(options.map((option) => option.textContent)).toEqual(["Parallel Blend"]);
  });

  it("keeps the decimals of a float setting whose value is whole", () => {
    graph.value = { nodes: [{ id: "contrast-1" }], edges: [] };
    renderModal();
    const setting = within(screen.getByRole("group", { name: "Setting 1" }));
    fireEvent.change(setting.getByLabelText("min"), { target: { value: "0.5" } });
    fireEvent.change(setting.getByLabelText("max"), { target: { value: "1.5" } });
    fireEvent.change(setting.getByLabelText("steps"), { target: { value: "3" } });

    expect(setting.getByText("0.5, 1, 1.5")).toBeTruthy();
  });

  it("sends only the kernel sizes the block accepts (odd numbers)", () => {
    graph.value = { nodes: [{ id: "gauss-1" }], edges: [] };
    renderModal();
    fireEvent.click(compareButton());

    expect(screen.getByText("1, 5, 9, 11")).toBeTruthy();
    expect(sweep.value.run).toHaveBeenCalledWith(
      expect.objectContaining({ axes: [{ param: "widthSize", values: [1, 5, 9, 11] }] }),
    );
  });

  it("sweeps every option of a dropdown setting", () => {
    graph.value = { nodes: [{ id: "flip-1" }], edges: [] };
    renderModal();
    fireEvent.click(compareButton());

    expect(screen.getByText("1, 0")).toBeTruthy();
    expect(sweep.value.run).toHaveBeenCalledWith(
      expect.objectContaining({ axes: [{ param: "flipCode", values: ["1", "0"] }] }),
    );
  });

  it("asks for an image first", () => {
    usePipelineStore.setState({ originalImage: null });
    renderModal();

    expect(screen.getByRole("alert").textContent).toContain("Load an image first");
    expect(compareButton().disabled).toBe(true);
  });
});

describe("ParameterSweepModal sweep", () => {
  it("sends the image, the pipeline, the block and its values", () => {
    renderModal();
    fireEvent.click(compareButton());

    expect(sweep.value.run).toHaveBeenCalledWith({
      image: "SU1H",
      image_format: "png",
      graph: graph.value,
      target_block_id: "bin-1",
      axes: [{ param: "thresholdValue", values: [0, 85, 170, 255] }],
      thumbnail_max_size: 512,
    });
  });

  it("shows progress and the backend's error", () => {
    sweep.value = sweepState({ status: "running", error: "Target block not found" });
    renderModal();

    expect(screen.getByRole("button", { name: "Comparing…" })).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("Target block not found");
  });

  it("shows every variant with its values and time, and failed ones with their error", () => {
    sweep.value = sweepState({ status: "done", result: RESULT });
    renderModal();

    expect(screen.getByText(/3 variants in 42 ms/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Show thresholdValue = 0" })).toBeTruthy();
    expect(screen.getByText("4 ms")).toBeTruthy();
    expect(screen.getByText("Bad value")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Show thresholdValue = 170" })).toBeNull();
  });

  it("shows each setting of a variant on its own line", () => {
    sweep.value = sweepState({
      status: "done",
      result: {
        ...RESULT,
        variants: [{ ...RESULT.variants[0], params: { thresholdValue: 0, maxValue: 255 } }],
      },
    });
    renderModal();

    expect(screen.getByText("thresholdValue = 0")).toBeTruthy();
    expect(screen.getByText("maxValue = 255")).toBeTruthy();
  });

  it("applies the chosen variant to the block and runs the pipeline", () => {
    sweep.value = sweepState({ status: "done", result: RESULT });
    const { onApplied, onClose } = renderModal();
    fireEvent.click(screen.getByRole("button", { name: "Show thresholdValue = 85" }));

    expect(screen.getByRole("img", { name: "Variant thresholdValue = 85" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Apply to Workspace" }));
    expect(binary.setFieldValue).toHaveBeenCalledWith(85, "thresholdValue");
    expect(onApplied).toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });

  it("lays out two settings as rows and columns, and applies both", () => {
    const variants = [
      { thresholdValue: 0, maxValue: 100 },
      { thresholdValue: 0, maxValue: 200 },
      { thresholdValue: 50, maxValue: 100 },
      { thresholdValue: 50, maxValue: 200 },
    ].map((params) => ({ ...RESULT.variants[0], params }));
    sweep.value = sweepState({ status: "done", result: { ...RESULT, variants } });
    const { onApplied } = renderModal();

    const cell = screen.getByRole("button", { name: "Show thresholdValue = 50, maxValue = 100" });
    expect((cell.parentElement as HTMLElement).style.gridTemplateColumns).toBe(
      "repeat(2, minmax(0, 1fr))",
    );
    fireEvent.click(cell);
    fireEvent.click(screen.getByRole("button", { name: "Apply to Workspace" }));
    expect(binary.setFieldValue).toHaveBeenCalledWith(50, "thresholdValue");
    expect(binary.setFieldValue).toHaveBeenCalledWith(100, "maxValue");
    expect(onApplied).toHaveBeenCalled();
  });

  it("goes back from the large view to all variants", () => {
    sweep.value = sweepState({ status: "done", result: RESULT });
    renderModal();
    fireEvent.click(screen.getByRole("button", { name: "Show thresholdValue = 0" }));
    fireEvent.click(screen.getByRole("button", { name: "Back to all variants" }));

    expect(screen.getByRole("button", { name: "Show thresholdValue = 85" })).toBeTruthy();
  });

  it("closes on Escape and on the close button", () => {
    const { onClose } = renderModal();
    fireEvent.keyDown(document, { key: "Escape" });
    fireEvent.click(screen.getByRole("button", { name: "Close compare variants" }));

    expect(onClose).toHaveBeenCalledTimes(2);
  });
});
