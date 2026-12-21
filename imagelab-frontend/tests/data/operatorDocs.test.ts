import { describe, expect, it } from "vitest";
import { categories } from "../../src/blocks/categories";
import { operatorDocs } from "../../src/data/operatorDocs";

const sidebarBlockTypes = categories.flatMap((category) =>
  category.blocks.map((block) => block.type),
);
const sidebarBlockTypeSet = new Set(sidebarBlockTypes);

describe("operatorDocs", () => {
  it("documents every block type shown in the sidebar", () => {
    const missing = sidebarBlockTypes.filter((type) => !operatorDocs[type]);

    expect(missing).toEqual([]);
  });

  it("does not document block types that are absent from the sidebar", () => {
    const orphaned = Object.keys(operatorDocs).filter((type) => !sidebarBlockTypeSet.has(type));

    expect(orphaned).toEqual([]);
  });

  it("gives every documented block a name, description, parameters and use cases", () => {
    for (const [type, doc] of Object.entries(operatorDocs)) {
      expect(doc.name.trim(), type).not.toBe("");
      expect(doc.description.trim(), type).not.toBe("");
      expect(doc.parameters, type).toBeInstanceOf(Array);
      expect(doc.useCases.length, type).toBeGreaterThan(0);

      for (const parameter of doc.parameters) {
        expect(parameter.name.trim(), type).not.toBe("");
        expect(parameter.description.trim(), type).not.toBe("");
      }
    }
  });
});
