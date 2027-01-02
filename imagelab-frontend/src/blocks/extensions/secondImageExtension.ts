import * as Blockly from "blockly";
import { blobToBase64 } from "../../utils/imageData";
import { usePipelineStore } from "../../store/pipelineStore";
import { isWorkspaceTearingDown } from "./readImageExtension";

/** Blocks that use the pipeline's second image. They share one second image. */
export const SECOND_IMAGE_BLOCK_TYPES = ["arithmetic_difference", "detection_templatematch"];

function initSecondImageBlock(block: Blockly.Block) {
  if (block.workspace.options?.readOnly && !usePipelineStore.getState().isReadOnly) return;

  const label = block.getField("second_filename_label");
  const showFilename = (filename: string | null) => label?.setValue(filename ?? "No image");
  showFilename(usePipelineStore.getState().secondImageFilename);

  const fileInput = document.createElement("input");
  fileInput.type = "file";
  fileInput.accept = "image/*";
  fileInput.style.display = "none";
  document.body.appendChild(fileInput);

  fileInput.addEventListener("change", () => {
    const file = fileInput.files?.[0];
    if (!file) return;
    blobToBase64(file)
      .then((base64) => {
        if (base64) usePipelineStore.getState().setSecondImage(base64, file.name);
      })
      .catch(() => console.error("Failed to read second image file"));
    fileInput.value = "";
  });

  const uploadField = block.getField("second_upload_button") as Blockly.FieldImage | null;
  if (uploadField) {
    uploadField.setOnClickHandler(() => fileInput.click());
    if (block.workspace.options?.readOnly) {
      uploadField.isClickable = () => true;
    }
  }

  const unsubscribe = usePipelineStore.subscribe((state, previous) => {
    if (state.secondImageFilename !== previous.secondImageFilename) {
      showFilename(state.secondImageFilename);
    }
  });

  block.dispose = new Proxy(block.dispose, {
    apply(target, thisArg, args) {
      fileInput.remove();
      unsubscribe();
      const workspace = block.workspace;
      const othersLeft = SECOND_IMAGE_BLOCK_TYPES.some((type) =>
        workspace.getBlocksByType(type, false).some((other) => other.id !== block.id),
      );
      // Forget the second image once the last block that uses it is deleted
      if (!othersLeft && !isWorkspaceTearingDown(workspace)) {
        usePipelineStore.getState().clearSecondImage();
      }
      return Reflect.apply(target, thisArg, args);
    },
  });
}

export function registerSecondImageExtension() {
  if (Blockly.Extensions.isRegistered("second_image_upload")) return;
  Blockly.Extensions.register("second_image_upload", function (this: Blockly.Block) {
    initSecondImageBlock(this);
  });
}
