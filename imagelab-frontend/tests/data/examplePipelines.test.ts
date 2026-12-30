/**
 * @vitest-environment jsdom
 */
import fs from "node:fs";
import path from "node:path";
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { EXAMPLE_PIPELINES, exampleWorkspace } from "../../src/data/examplePipelines";
import { extractExecutableGraph } from "../../src/hooks/usePipeline";

// The backend test runs these graphs, so an operator change that breaks an example fails there
// Tests run from imagelab-frontend, next to imagelab-backend
const FIXTURE = path.resolve(
  process.cwd(),
  "../imagelab-backend/tests/fixtures/example_pipelines.json",
);
// Read and Write Image are skipped by the backend; their params are only the block's icons
const IO_TYPES = new Set(["basic_readimage", "basic_writeimage"]);
const SIDEBAR_TYPES = new Set(categories.flatMap((category) => category.blocks.map((b) => b.type)));

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

function load(example: (typeof EXAMPLE_PIPELINES)[number]) {
  const workspace = new Blockly.Workspace();
  Blockly.serialization.workspaces.load(exampleWorkspace(example), workspace);
  return workspace;
}

/** The graph Run would send, with the Read and Write Image params left out. */
function backendGraph(workspace: Blockly.Workspace) {
  const graph = extractExecutableGraph(workspace as Blockly.WorkspaceSvg);
  return {
    nodes: graph.nodes.map((node) => ({
      id: node.id,
      type: node.type,
      params: IO_TYPES.has(node.type ?? "") ? {} : node.params,
    })),
    edges: graph.edges,
  };
}

describe("example pipelines", () => {
  it("have unique ids", () => {
    const ids = EXAMPLE_PIPELINES.map((example) => example.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  describe.each(EXAMPLE_PIPELINES.map((example) => [example.id, example] as const))(
    "%s",
    (_id, example) => {
      it("uses only blocks from the sidebar", () => {
        for (const step of example.steps) expect(SIDEBAR_TYPES).toContain(step.type);
      });

      it("loads as one stack from Read Image to Write Image", () => {
        const workspace = load(example);
        const top = workspace.getTopBlocks(false);

        expect(top).toHaveLength(1);
        expect(top[0]!.type).toBe("basic_readimage");
        expect(workspace.getAllBlocks(false)).toHaveLength(example.steps.length + 2);
        expect(workspace.getBlockById(`${example.id}-${example.steps.length + 1}`)!.type).toBe(
          "basic_writeimage",
        );
      });

      it("keeps every value it sets (none is out of range for its field)", () => {
        const workspace = load(example);
        example.steps.forEach((step, i) => {
          const block = workspace.getBlockById(`${example.id}-${i + 1}`)!;
          for (const [name, value] of Object.entries(step.fields ?? {})) {
            expect(block.getField(name), `${step.type}.${name}`).not.toBeNull();
            expect(String(block.getFieldValue(name)), `${step.type}.${name}`).toBe(String(value));
          }
        });
      });
    },
  );

  it("match the graphs the backend test runs", () => {
    const graphs = EXAMPLE_PIPELINES.map((example) => ({
      id: example.id,
      graph: backendGraph(load(example)),
    }));
    // After changing an example: UPDATE_EXAMPLE_FIXTURE=1 npx vitest run tests/data/examplePipelines.test.ts
    if (process.env.UPDATE_EXAMPLE_FIXTURE) {
      fs.writeFileSync(FIXTURE, `${JSON.stringify(graphs, null, 2)}\n`);
    }
    expect(JSON.parse(fs.readFileSync(FIXTURE, "utf8"))).toEqual(graphs);
  });
});
