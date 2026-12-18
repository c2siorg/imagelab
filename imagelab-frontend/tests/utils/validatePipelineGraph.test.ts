/**
 * @vitest-environment jsdom
 */
import { describe, expect, it } from "vitest";
import { validatePipelineGraph } from "../../src/utils/validatePipelineGraph";
import type { PipelineGraph } from "../../src/types/macro";

describe("validatePipelineGraph", () => {
  describe("empty and valid pipelines", () => {
    it("returns valid for an empty graph", () => {
      const graph: PipelineGraph = { nodes: [], edges: [] };
      const result = validatePipelineGraph(graph);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });

    it("returns valid for a simple pipeline with Read Image", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          { id: "2", type: "filtering_blur", op: "filtering_blur", params: {} },
        ],
        edges: [{ from: "1", to: "2" }],
      };
      const result = validatePipelineGraph(graph);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
      expect(result.hasReadImage).toBe(true);
    });

    it("identifies Read Image block by basic_readimage type", () => {
      const graph: PipelineGraph = {
        nodes: [{ id: "1", type: "basic_readimage", op: "basic_readimage", params: {} }],
        edges: [],
      };
      const result = validatePipelineGraph(graph);
      expect(result.hasReadImage).toBe(true);
    });
  });

  describe("missing Read Image block", () => {
    it("warns when no Read Image block is present", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "filtering_blur", op: "filtering_blur", params: {} },
          {
            id: "2",
            type: "imageconversions_grayimage",
            op: "imageconversions_grayimage",
            params: {},
          },
        ],
        edges: [{ from: "1", to: "2" }],
      };
      const result = validatePipelineGraph(graph);
      expect(result.valid).toBe(false);
      expect(result.hasReadImage).toBe(false);
      expect(result.warnings).toHaveLength(1);
      expect(result.warnings[0].message).toContain('No "Read Image" block found');
    });
  });

  describe("channel type mismatches", () => {
    it("detects grayscale output feeding into color-only operator", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "imageconversions_grayimage",
            op: "imageconversions_grayimage",
            params: {},
          },
          {
            id: "3",
            type: "imageconversions_bgrtohsv",
            op: "imageconversions_bgrtohsv",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(false);
      expect(result.warnings.length).toBeGreaterThan(0);

      const channelWarning = result.warnings.find((w) => w.nodeId === "3");
      expect(channelWarning).toBeDefined();
      expect(channelWarning?.message).toContain("grayscale");
      expect(channelWarning?.message).toContain("color");
    });

    it("detects color output feeding into grayscale-only operator", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "thresholding_adaptivethreshold",
            op: "thresholding_adaptivethreshold",
            params: {},
          },
        ],
        edges: [{ from: "1", to: "2" }],
      };
      const result = validatePipelineGraph(graph, 3); // Color input (3 channels)
      expect(result.valid).toBe(false);
      expect(result.warnings.length).toBeGreaterThan(0);

      const channelWarning = result.warnings.find((w) => w.nodeId === "2");
      expect(channelWarning).toBeDefined();
      expect(channelWarning?.message).toContain("grayscale");
    });

    it("accepts grayscale input for grayscale-only operators", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "imageconversions_grayimage",
            op: "imageconversions_grayimage",
            params: {},
          },
          {
            id: "3",
            type: "thresholding_adaptivethreshold",
            op: "thresholding_adaptivethreshold",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });

    it("accepts color input for color operators", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "imageconversions_bgrtohsv",
            op: "imageconversions_bgrtohsv",
            params: {},
          },
          {
            id: "3",
            type: "imageconversions_hsvtobgr",
            op: "imageconversions_hsvtobgr",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });
  });

  describe("control flow branch validation", () => {
    it("validates macro_blend requires left and right branches", () => {
      const graph: PipelineGraph = {
        nodes: [
          {
            id: "1",
            type: "macro_blend",
            op: "macro_blend",
            params: {},
            branches: {
              left: { nodes: [], edges: [] },
              // Missing right branch
            },
          },
        ],
        edges: [],
      };
      const result = validatePipelineGraph(graph);
      expect(result.valid).toBe(false);
      expect(result.warnings.length).toBeGreaterThan(0);

      const branchWarning = result.warnings.find((w) => w.nodeId === "1");
      expect(branchWarning).toBeDefined();
      expect(branchWarning?.message).toContain("branch");
    });

    it("validates macro_if_else requires then and else branches", () => {
      const graph: PipelineGraph = {
        nodes: [
          {
            id: "1",
            type: "macro_if_else",
            op: "macro_if_else",
            params: {},
            branches: {
              then: { nodes: [], edges: [] },
              // Missing else branch
            },
          },
        ],
        edges: [],
      };
      const result = validatePipelineGraph(graph);
      expect(result.valid).toBe(false);

      const branchWarning = result.warnings.find((w) => w.nodeId === "1");
      expect(branchWarning).toBeDefined();
      expect(branchWarning?.message).toContain("branch");
    });

    it("accepts control flow with correct branches", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "0", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "1",
            type: "macro_blend",
            op: "macro_blend",
            params: {},
            branches: {
              left: { nodes: [], edges: [] },
              right: { nodes: [], edges: [] },
            },
          },
        ],
        edges: [{ from: "0", to: "1" }],
      };
      const result = validatePipelineGraph(graph);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });
  });

  describe("complex pipelines", () => {
    it("validates a multi-step pipeline with mixed channel types", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          { id: "2", type: "filtering_blur", op: "filtering_blur", params: {} },
          {
            id: "3",
            type: "imageconversions_grayimage",
            op: "imageconversions_grayimage",
            params: {},
          },
          {
            id: "4",
            type: "thresholding_applythreshold",
            op: "thresholding_applythreshold",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
          { from: "3", to: "4" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });

    it("detects multiple validation issues in one pipeline", () => {
      const graph: PipelineGraph = {
        nodes: [
          // No Read Image block
          { id: "1", type: "filtering_blur", op: "filtering_blur", params: {} },
          {
            id: "2",
            type: "imageconversions_grayimage",
            op: "imageconversions_grayimage",
            params: {},
          },
          // Color-only operator after grayscale
          {
            id: "3",
            type: "imageconversions_bgrtohsv",
            op: "imageconversions_bgrtohsv",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(false);
      expect(result.warnings.length).toBeGreaterThanOrEqual(2);
      expect(result.hasReadImage).toBe(false);
    });
  });

  describe("port-specific validation", () => {
    it("validates merge_images with correct mask port", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "imageconversions_grayimage",
            op: "imageconversions_grayimage",
            params: {},
          },
          { id: "3", type: "merge_images", op: "merge_images", params: {} },
        ],
        edges: [
          { from: "1", to: "3", input_port: "image" },
          { from: "2", to: "3", input_port: "mask" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });

    it("detects incorrect mask port channel type", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          { id: "2", type: "basic_readimage", op: "basic_readimage", params: {} }, // Color image as mask
          { id: "3", type: "merge_images", op: "merge_images", params: {} },
        ],
        edges: [
          { from: "1", to: "3", input_port: "image" },
          { from: "2", to: "3", input_port: "mask" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(false);

      const maskWarning = result.warnings.find((w) => w.port === "mask");
      expect(maskWarning).toBeDefined();
    });
  });

  describe("recursive branch validation", () => {
    it("validates nested branches in control flow", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "macro_blend",
            op: "macro_blend",
            params: {},
            branches: {
              left: {
                nodes: [
                  { id: "3", type: "filtering_blur", op: "filtering_blur", params: {} },
                  {
                    id: "4",
                    type: "imageconversions_grayimage",
                    op: "imageconversions_grayimage",
                    params: {},
                  },
                  // Color-only operator after grayscale in branch
                  {
                    id: "5",
                    type: "imageconversions_bgrtohsv",
                    op: "imageconversions_bgrtohsv",
                    params: {},
                  },
                ],
                edges: [
                  { from: "3", to: "4" },
                  { from: "4", to: "5" },
                ],
              },
              right: { nodes: [], edges: [] },
            },
          },
        ],
        edges: [{ from: "1", to: "2" }],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(false);
      // Should catch the channel mismatch in the nested branch
      expect(result.warnings.length).toBeGreaterThan(0);
    });
  });

  describe("topological sort edge cases", () => {
    it("detects circular connection (cycle) in pipeline", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          { id: "2", type: "filtering_blur", op: "filtering_blur", params: {} },
          { id: "3", type: "filtering_blur", op: "filtering_blur", params: {} },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
          { from: "3", to: "2" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(false);
      const cycleWarning = result.warnings.find((w) => w.message.includes("circular connection"));
      expect(cycleWarning).toBeDefined();
    });

    it("handles disconnected nodes gracefully", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          { id: "2", type: "filtering_blur", op: "filtering_blur", params: {} },
          // Disconnected node
          {
            id: "3",
            type: "imageconversions_grayimage",
            op: "imageconversions_grayimage",
            params: {},
          },
        ],
        edges: [{ from: "1", to: "2" }],
      };
      const result = validatePipelineGraph(graph, 3);
      // Should not throw, should process what it can
      expect(result.hasReadImage).toBe(true);
    });
  });

  describe("legacy operator aliases backward compatibility", () => {
    it("validates legacy imageconvertions_* nodes via alias resolution", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "imageconvertions_grayimage",
            op: "imageconvertions_grayimage",
            params: {},
          },
          {
            id: "3",
            type: "thresholding_adaptivethreshold",
            op: "thresholding_adaptivethreshold",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });
  });
  describe("Apply Borders settings", () => {
    const readImage = { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} };

    it("warns when Apply Borders has no border settings connected", () => {
      const graph: PipelineGraph = {
        nodes: [
          readImage,
          {
            id: "2",
            type: "thresholding_applyborders",
            op: "thresholding_applyborders",
            params: {},
          },
        ],
        edges: [{ from: "1", to: "2" }],
      };
      const result = validatePipelineGraph(graph);
      expect(result.valid).toBe(false);
      expect(result.warnings).toHaveLength(1);
      expect(result.warnings[0].nodeId).toBe("2");
      expect(result.warnings[0].message).toContain("no border settings connected");
    });

    it.each([
      { border_all_sides: 10, border_type: "CONSTANT" },
      { borderTop: 2, borderBottom: 2, borderLeft: 2, borderRight: 2, border_type: "REFLECT" },
    ])("does not warn when border settings are connected (%o)", (params) => {
      const graph: PipelineGraph = {
        nodes: [
          readImage,
          { id: "2", type: "thresholding_applyborders", op: "thresholding_applyborders", params },
        ],
        edges: [{ from: "1", to: "2" }],
      };
      const result = validatePipelineGraph(graph);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });
  });

  it("accepts Gabor's BGR output as input to a color conversion", () => {
    const graph: PipelineGraph = {
      nodes: [
        { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
        { id: "2", type: "filtering_gaborfilter", op: "filtering_gaborfilter", params: {} },
        { id: "3", type: "imageconversions_bgrtohsv", op: "imageconversions_bgrtohsv", params: {} },
      ],
      edges: [
        { from: "1", to: "2" },
        { from: "2", to: "3" },
      ],
    };
    const result = validatePipelineGraph(graph, 1);
    expect(result.valid).toBe(true);
    expect(result.warnings).toHaveLength(0);
  });

  it("accepts K-Means' BGR output as input to a color conversion", () => {
    const graph: PipelineGraph = {
      nodes: [
        { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
        { id: "2", type: "segmentation_kmeans", op: "segmentation_kmeans", params: {} },
        { id: "3", type: "imageconversions_bgrtohsv", op: "imageconversions_bgrtohsv", params: {} },
      ],
      edges: [
        { from: "1", to: "2" },
        { from: "2", to: "3" },
      ],
    };
    const result = validatePipelineGraph(graph, 1);
    expect(result.valid).toBe(true);
    expect(result.warnings).toHaveLength(0);
  });

  it("accepts Mean Shift's BGR output as input to a color conversion", () => {
    const graph: PipelineGraph = {
      nodes: [
        { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
        { id: "2", type: "segmentation_meanshift", op: "segmentation_meanshift", params: {} },
        { id: "3", type: "imageconversions_bgrtohsv", op: "imageconversions_bgrtohsv", params: {} },
      ],
      edges: [
        { from: "1", to: "2" },
        { from: "2", to: "3" },
      ],
    };
    const result = validatePipelineGraph(graph, 1);
    expect(result.valid).toBe(true);
    expect(result.warnings).toHaveLength(0);
  });

  it.each([
    ["imageconversions_bgrtohsv", "imageconversions_hsvtobgr"],
    ["imageconversions_bgrtolab", "imageconversions_labtobgr"],
    ["imageconversions_bgrtoycrcb", "imageconversions_ycrcbtobgr"],
  ])("tracks %s output as three channels after removing alpha", (conversionType, inverseType) => {
    const graph: PipelineGraph = {
      nodes: [
        { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
        { id: "2", type: conversionType, op: conversionType, params: {} },
        { id: "3", type: inverseType, op: inverseType, params: {} },
      ],
      edges: [
        { from: "1", to: "2" },
        { from: "2", to: "3" },
      ],
    };
    const result = validatePipelineGraph(graph, 4);
    expect(result.valid).toBe(true);
    expect(result.warnings).toHaveLength(0);
  });

  it("accepts ColorMaps' BGR output as input to a color conversion", () => {
    const graph: PipelineGraph = {
      nodes: [
        { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
        {
          id: "2",
          type: "imageconversions_colormaps",
          op: "imageconversions_colormaps",
          params: {},
        },
        { id: "3", type: "imageconversions_bgrtohsv", op: "imageconversions_bgrtohsv", params: {} },
      ],
      edges: [
        { from: "1", to: "2" },
        { from: "2", to: "3" },
      ],
    };
    const result = validatePipelineGraph(graph, 1);
    expect(result.valid).toBe(true);
    expect(result.warnings).toHaveLength(0);
  });

  describe("edge detection operators output 1 channel", () => {
    const edgeOps = [
      "sobelderivatives_soblederivate",
      "sobelderivatives_scharrderivate",
      "sobelderivatives_prewittoperator",
      "sobelderivatives_robertsoperator",
      "laplacian",
    ];

    edgeOps.forEach((edgeOp) => {
      it(`validates ${edgeOp} feeding into 1-channel adaptive thresholding block without warnings`, () => {
        const graph: PipelineGraph = {
          nodes: [
            { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
            { id: "2", type: edgeOp, op: edgeOp, params: {} },
            {
              id: "3",
              type: "thresholding_adaptivethreshold",
              op: "thresholding_adaptivethreshold",
              params: {},
            },
          ],
          edges: [
            { from: "1", to: "2" },
            { from: "2", to: "3" },
          ],
        };
        const result = validatePipelineGraph(graph, 3);
        expect(result.valid).toBe(true);
        expect(result.warnings).toHaveLength(0);
      });

      it(`warns when 1-channel ${edgeOp} output feeds into color-only operator`, () => {
        const graph: PipelineGraph = {
          nodes: [
            { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
            { id: "2", type: edgeOp, op: edgeOp, params: {} },
            {
              id: "3",
              type: "imageconversions_bgrtohsv",
              op: "imageconversions_bgrtohsv",
              params: {},
            },
          ],
          edges: [
            { from: "1", to: "2" },
            { from: "2", to: "3" },
          ],
        };
        const result = validatePipelineGraph(graph, 3);
        expect(result.valid).toBe(false);
        const warning = result.warnings.find((w) => w.nodeId === "3");
        expect(warning).toBeDefined();
        expect(warning?.message).toContain("grayscale");
      });
    });
  });

  describe("In-Range thresholding channel propagation", () => {
    it("allows default mask output to connect to 1-channel operators", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "thresholding_inrange",
            op: "thresholding_inrange",
            params: { outputMode: "mask" },
          },
          {
            id: "3",
            type: "thresholding_adaptivethreshold",
            op: "thresholding_adaptivethreshold",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });

    it("allows masked_image output to preserve color channels and feed color operators", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "thresholding_inrange",
            op: "thresholding_inrange",
            params: { outputMode: "masked_image" },
          },
          {
            id: "3",
            type: "imageconversions_bgrtohsv",
            op: "imageconversions_bgrtohsv",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });

    it("warns when default mask output feeds into color-only operator", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "thresholding_inrange",
            op: "thresholding_inrange",
            params: { outputMode: "mask" },
          },
          {
            id: "3",
            type: "imageconversions_bgrtohsv",
            op: "imageconversions_bgrtohsv",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(false);
      const warning = result.warnings.find((w) => w.nodeId === "3");
      expect(warning).toBeDefined();
    });
  });

  describe("Bit-Plane Slicing channel propagation", () => {
    it("allows bit plane output to connect to 1-channel operators", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "imageconversions_bitplaneslicing",
            op: "imageconversions_bitplaneslicing",
            params: { bit: 7 },
          },
          {
            id: "3",
            type: "thresholding_adaptivethreshold",
            op: "thresholding_adaptivethreshold",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });

    it("warns when bit plane output feeds into a color-only operator", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          {
            id: "2",
            type: "imageconversions_bitplaneslicing",
            op: "imageconversions_bitplaneslicing",
            params: { bit: 7 },
          },
          {
            id: "3",
            type: "imageconversions_bgrtohsv",
            op: "imageconversions_bgrtohsv",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 3);
      expect(result.valid).toBe(false);
      const warning = result.warnings.find((w) => w.nodeId === "3");
      expect(warning).toBeDefined();
    });
  });

  describe.each([
    "filtering_contourdetection",
    "drawingoperations_drawline",
    "drawingoperations_drawarrowline",
    "drawingoperations_drawcircle",
    "drawingoperations_drawellipse",
    "drawingoperations_drawrectangle",
    "drawingoperations_drawtext",
    "detection_smiledetection",
    "augmentation_sepiafilter",
  ])("%s on a grayscale image", (opType) => {
    it("outputs BGR, so a color conversion after it is accepted", () => {
      const graph: PipelineGraph = {
        nodes: [
          { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
          { id: "2", type: opType, op: opType, params: {} },
          {
            id: "3",
            type: "imageconversions_bgrtohsv",
            op: "imageconversions_bgrtohsv",
            params: {},
          },
        ],
        edges: [
          { from: "1", to: "2" },
          { from: "2", to: "3" },
        ],
      };
      const result = validatePipelineGraph(graph, 1);
      expect(result.valid).toBe(true);
      expect(result.warnings).toHaveLength(0);
    });
  });

  describe("parameter-dependent output channels", () => {
    const chain = (op: { type: string; params: Record<string, unknown> }, next: string) => ({
      nodes: [
        { id: "1", type: "basic_readimage", op: "basic_readimage", params: {} },
        { id: "2", type: op.type, op: op.type, params: op.params },
        { id: "3", type: next, op: next, params: {} },
      ],
      edges: [
        { from: "1", to: "2" },
        { from: "2", to: "3" },
      ],
    });

    it.each([
      ["TRUE", 0],
      ["FALSE", 1],
    ])(
      "Emboss with grayscale=%s on a color image, then Otsu gives %i warnings",
      (grayscale, count) => {
        const graph = chain(
          { type: "filtering_emboss", params: { grayscale } },
          "thresholding_otsuthreshold",
        ) as PipelineGraph;
        expect(validatePipelineGraph(graph, 3).warnings).toHaveLength(count);
      },
    );

    it("Emboss with grayscale ticked keeps 4 channels for a BGRA image", () => {
      const graph = chain(
        { type: "filtering_emboss", params: { grayscale: "TRUE" } },
        "imageconversions_grayimage",
      ) as PipelineGraph;
      expect(validatePipelineGraph(graph, 4).warnings).toHaveLength(0);
    });

    it.each([
      ["OVERLAY", 0],
      ["FOREGROUND", 1],
      ["MASK", 1],
    ])(
      "GrabCut in %s mode on a grayscale image, then Gray Image gives %i warnings",
      (mode, count) => {
        const graph = chain(
          { type: "segmentation_grabcut", params: { output_mode: mode } },
          "imageconversions_grayimage",
        ) as PipelineGraph;
        expect(validatePipelineGraph(graph, 1).warnings).toHaveLength(count);
      },
    );
  });
});
