import json


def _lines(text: str) -> list[str]:
    """Split text into nbformat source lines preserving newlines."""
    if not text:
        return []
    return text.splitlines(keepends=True)


def _strip_cli_main(code: str) -> str:
    """Remove the CLI `if __name__ == "__main__":` block so argparse does not run in Jupyter."""
    marker = 'if __name__ == "__main__":'
    idx = code.find(marker)
    if idx != -1:
        return code[:idx].rstrip() + "\n"
    return code


def build_notebook_json(
    code: str,
    pipeline_name: str = "ImageLab Pipeline",
    input_filename: str = "input.jpg",
    output_filename: str = "output.jpg",
) -> str:
    """Wrap an exported OpenCV Python script into a valid nbformat v4.5 Jupyter Notebook."""
    reusable_code = _strip_cli_main(code)
    in_lit = json.dumps(input_filename)
    out_lit = json.dumps(output_filename)
    title_lit = json.dumps(f"{pipeline_name} Output")

    raw_cells = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": _lines(
                f"# {pipeline_name}\n\n"
                "Exported from **ImageLab**. Run the cells below in order to install dependencies, "
                f"execute the OpenCV pipeline on `{input_filename}`, and preview `{output_filename}`."
            ),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines("!pip install -q opencv-python-headless numpy matplotlib"),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(reusable_code),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(
                "import cv2\n"
                "import matplotlib.pyplot as plt\n\n"
                f"_in_img = cv2.imread({in_lit})\n"
                'if _in_img is None:\n    raise FileNotFoundError(f"Could not read input image: {' + in_lit + '}")\n'
                "_out_img = run_pipeline(_in_img)\n"
                f"cv2.imwrite({out_lit}, _out_img)\n\n"
                "plt.figure(figsize=(8, 6))\n"
                "plt.imshow(cv2.cvtColor(_out_img, cv2.COLOR_BGR2RGB))\n"
                'plt.axis("off")\n'
                f"plt.title({title_lit})\n"
                "plt.show()\n"
            ),
        },
    ]

    cells = [{"id": f"cell-{idx}", **cell} for idx, cell in enumerate(raw_cells)]

    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.12",
            },
        },
        "cells": cells,
    }
    return json.dumps(notebook, indent=2)
