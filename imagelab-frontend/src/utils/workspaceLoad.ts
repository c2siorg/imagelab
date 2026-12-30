import * as Blockly from "blockly";
import { withImageClearSuppressed } from "../blocks/extensions/readImageExtension";
import type { WorkspaceJson } from "../types/blocklyWorkspace";
import { migrateWorkspaceJson } from "./workspaceMigrations";

const READ_IMAGE_BLOCK_TYPE = "basic_readimage";
const FILENAME_LABEL_FIELD = "filename_label";

export interface LoadWorkspaceOptions {
  preservePersistedImage?: boolean;
}

export function loadWorkspaceState(
  workspace: Blockly.WorkspaceSvg,
  state: WorkspaceJson,
  options?: LoadWorkspaceOptions,
): void {
  const snapshot = Blockly.serialization.workspaces.save(workspace);
  const replace = () => {
    workspace.clear();
    try {
      Blockly.serialization.workspaces.load(migrateWorkspaceJson(state), workspace);
    } catch (loadErr) {
      Blockly.serialization.workspaces.load(snapshot, workspace);
      throw loadErr;
    }
  };

  if (options?.preservePersistedImage) {
    withImageClearSuppressed(workspace, replace);
  } else {
    replace();
  }

  resetReadImageLabels(workspace);
}

/** Shows "No image" on every Read Image block, for when no image is loaded. */
export function resetReadImageLabels(workspace: Blockly.Workspace): void {
  workspace.getBlocksByType(READ_IMAGE_BLOCK_TYPE, false).forEach((block) => {
    block.getField(FILENAME_LABEL_FIELD)?.setValue("No image");
  });
}
