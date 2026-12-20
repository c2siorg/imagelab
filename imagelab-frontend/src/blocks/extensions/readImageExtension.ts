import * as Blockly from "blockly";
import { blobToBase64, getImageFormatFromMimeType } from "../../utils/imageData";
import { usePipelineStore } from "../../store/pipelineStore";

const workspacesBeingTornDown = new WeakSet<Blockly.Workspace>();
const workspacesSuppressingImageClear = new WeakSet<Blockly.Workspace>();

export function markWorkspaceTearingDown(workspace: Blockly.Workspace) {
  workspacesBeingTornDown.add(workspace);
}

export function withImageClearSuppressed<T>(workspace: Blockly.Workspace, fn: () => T): T {
  const alreadySuppressed = workspacesSuppressingImageClear.has(workspace);
  workspacesSuppressingImageClear.add(workspace);
  try {
    return fn();
  } finally {
    if (!alreadySuppressed) {
      workspacesSuppressingImageClear.delete(workspace);
    }
  }
}

function setFilenameLabel(block: Blockly.Block, value: string) {
  const label = block.getField("filename_label");
  if (label) label.setValue(value);
}

function initReadImageBlock(block: Blockly.Block) {
  // Sidebar previews are read-only too, but only the main shared-view workspace
  // should retain image input controls.
  if (block.workspace.options?.readOnly && !usePipelineStore.getState().isReadOnly) return;

  const fileInput = document.createElement("input");
  fileInput.type = "file";
  fileInput.accept = "image/*";
  fileInput.style.display = "none";
  document.body.appendChild(fileInput);

  fileInput.addEventListener("change", () => {
    const file = fileInput.files?.[0];
    if (!file) return;

    const format = getImageFormatFromMimeType(file.type);
    blobToBase64(file)
      .then((base64) => {
        if (base64) usePipelineStore.getState().setOriginalImage(base64, format, file.name);
      })
      .catch(() => console.error("Failed to read image file"));

    // Reset so re-selecting the same file triggers change
    fileInput.value = "";
  });

  // Wire the field_image click to open the file picker
  const uploadField = block.getField("upload_button");
  if (uploadField) {
    const uploadImageField = uploadField as Blockly.FieldImage;
    uploadImageField.setOnClickHandler(() => {
      fileInput.click();
    });
    if (block.workspace.options?.readOnly) {
      uploadImageField.isClickable = () => true;
    }
  }

  const cameraField = block.getField("camera_button");
  if (cameraField) {
    const cameraImageField = cameraField as Blockly.FieldImage;
    cameraImageField.setOnClickHandler(() => {
      usePipelineStore.getState().openCameraModal(({ image, format, label }) => {
        if (!block.workspace) {
          return;
        }

        usePipelineStore.getState().setOriginalImage(image, format, label);
      });
    });
    if (block.workspace.options?.readOnly) {
      cameraImageField.isClickable = () => true;
    }
  }

  const unregisterImageLabelSync = usePipelineStore
    .getState()
    .registerImageLabelSync((filename) => {
      setFilenameLabel(block, filename ?? "No image");
    });

  const persistedFilename = usePipelineStore.getState().imageFilename;
  if (persistedFilename) {
    setFilenameLabel(block, persistedFilename);
  }

  // Register a reset callback when the image is cleared
  const unregisterImageReset = usePipelineStore.getState().registerImageReset(() => {
    setFilenameLabel(block, "No image");
  });

  // Clean up on block disposal (deletion or workspace clear)
  block.dispose = new Proxy(block.dispose, {
    apply(target, thisArg, args) {
      fileInput.remove();
      // Only clear the image when the block is really removed,
      // not when the app is tearing down the whole workspace.
      if (
        !workspacesBeingTornDown.has(block.workspace) &&
        !workspacesSuppressingImageClear.has(block.workspace)
      ) {
        usePipelineStore.getState().clearImage();
      }
      unregisterImageLabelSync();
      unregisterImageReset();
      return Reflect.apply(target, thisArg, args);
    },
  });
}

export function registerReadImageExtension() {
  Blockly.Extensions.register("read_image_upload", function (this: Blockly.Block) {
    initReadImageBlock(this);
  });
}
