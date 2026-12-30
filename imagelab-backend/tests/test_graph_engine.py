import numpy as np
import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.models.graph import GraphCycleError, PipelineGraph
from app.models.persistence import Pipeline, PipelineVersion
from app.models.pipeline import PipelineRequest
from app.services.graph_engine import (
    OPERATOR_PORT_SPECS,
    GraphTypeError,
    _coerce_graph,
    compile_graph,
    execute_graph_pipeline,
    prepare_pipeline,
)
from app.services.pipeline_executor import execute_pipeline_array

# Create in-memory SQLite engine for persistence testing
test_db_url = "sqlite://"
test_engine = create_engine(
    test_db_url,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@pytest.fixture(name="session")
def db_session_fixture():
    SQLModel.metadata.create_all(test_engine)
    with Session(test_engine) as session:
        yield session
    SQLModel.metadata.drop_all(test_engine)


def test_linear_pipeline_regression(session, sample_image_b64):
    # 1. Create a simple linear pipeline in the DB
    pipeline = Pipeline(name="Linear Regression Pipeline")
    session.add(pipeline)
    session.flush()

    graph_json = {
        "nodes": [
            {"id": "read_node", "type": "basic_readimage"},
            {"id": "blur_node", "type": "blurring_applyblur", "params": {"kernelSize": 5}},
        ],
        "edges": [{"from": "read_node", "to": "blur_node"}],
    }

    version = PipelineVersion(
        pipeline_id=pipeline.id,
        version_number=1,
        workspace_json={},
        pipeline_json=graph_json,
    )
    session.add(version)
    session.commit()

    # 2. Run execute_graph_pipeline
    req = PipelineRequest(image=sample_image_b64, pipeline=[])
    res = execute_graph_pipeline(session, pipeline.id, req)

    # 3. Assert success and correctness of results
    assert res.success
    assert len(res.step_results) == 1  # basic_readimage is NOOP_TYPES so it is skipped during execution
    assert res.step_results[0].block_id == "blur_node"
    assert res.step_results[0].success


def test_two_level_nested_macro_expansion(session):
    # Setup 2-level macro: Parent -> Macro A -> Macro B

    # 1. Create Macro B (converts to grayscale)
    macro_b = Pipeline(name="Macro B")
    session.add(macro_b)
    session.flush()

    macro_b_graph = {
        "nodes": [
            {"id": "in_b", "type": "macro_input"},
            {"id": "gray", "type": "imageconversions_grayimage"},
            {"id": "out_b", "type": "macro_output"},
        ],
        "edges": [{"from": "in_b", "to": "gray"}, {"from": "gray", "to": "out_b"}],
    }

    session.add(PipelineVersion(pipeline_id=macro_b.id, version_number=1, pipeline_json=macro_b_graph))

    # 2. Create Macro A (references Macro B)
    macro_a = Pipeline(name="Macro A")
    session.add(macro_a)
    session.flush()

    macro_a_graph = {
        "nodes": [
            {"id": "in_a", "type": "macro_input"},
            {"id": "m_b", "type": "macro_ref", "params": {"macro_id": str(macro_b.id)}},
            {"id": "out_a", "type": "macro_output"},
        ],
        "edges": [{"from": "in_a", "to": "m_b"}, {"from": "m_b", "to": "out_a"}],
    }

    session.add(PipelineVersion(pipeline_id=macro_a.id, version_number=1, pipeline_json=macro_a_graph))

    # 3. Create Parent Pipeline (references Macro A)
    parent = Pipeline(name="Parent Pipeline")
    session.add(parent)
    session.flush()

    parent_graph = {
        "nodes": [
            {"id": "read", "type": "basic_readimage"},
            {"id": "m_a", "type": "macro_ref", "params": {"macro_id": str(macro_a.id)}},
            {"id": "canny", "type": "filtering_cannyedge"},
        ],
        "edges": [{"from": "read", "to": "m_a"}, {"from": "m_a", "to": "canny"}],
    }

    session.add(PipelineVersion(pipeline_id=parent.id, version_number=1, pipeline_json=parent_graph))
    session.commit()

    # 4. Compile the parent pipeline using prepare_pipeline (3 channels input)
    steps = prepare_pipeline(session, parent.id, 3)

    # 5. Assert correctly expanded list of steps (ignoring macro_input/macro_output nodes)
    # Expected nodes in expanded graph: read, m_a:in_a, m_a:m_b:in_b, m_a:m_b:gray, m_a:m_b:out_b, m_a:out_a, canny
    # After filtering portal nodes, remaining execution steps: read, m_a:m_b:gray, canny
    # basic_readimage is kept in compiled steps (it is skipped during final CV2 execution, but is a compiled step)
    step_ids = [step.block_id for step in steps]
    assert step_ids == ["read", "m_a:m_b:gray", "canny"]

    # Verify that the operators are preserved
    assert steps[0].type == "basic_readimage"
    assert steps[1].type == "imageconversions_grayimage"
    assert steps[2].type == "filtering_cannyedge"


def test_cyclic_macro_nesting_fails(session):
    # Macro A references B, Macro B references A -> Infinite cyclic nesting

    macro_b = Pipeline(name="Macro B")
    session.add(macro_b)
    session.flush()

    macro_a = Pipeline(name="Macro A")
    session.add(macro_a)
    session.flush()

    # Macro B graph (references A)
    macro_b_graph = {
        "nodes": [
            {"id": "in_b", "type": "macro_input"},
            {"id": "m_a", "type": "macro_ref", "params": {"macro_id": str(macro_a.id)}},
            {"id": "out_b", "type": "macro_output"},
        ],
        "edges": [{"from": "in_b", "to": "m_a"}, {"from": "m_a", "to": "out_b"}],
    }
    session.add(PipelineVersion(pipeline_id=macro_b.id, version_number=1, pipeline_json=macro_b_graph))

    # Macro A graph (references B)
    macro_a_graph = {
        "nodes": [
            {"id": "in_a", "type": "macro_input"},
            {"id": "m_b", "type": "macro_ref", "params": {"macro_id": str(macro_b.id)}},
            {"id": "out_a", "type": "macro_output"},
        ],
        "edges": [{"from": "in_a", "to": "m_b"}, {"from": "m_b", "to": "out_a"}],
    }
    session.add(PipelineVersion(pipeline_id=macro_a.id, version_number=1, pipeline_json=macro_a_graph))

    # Parent pipeline references A
    parent = Pipeline(name="Parent Pipeline")
    session.add(parent)
    session.flush()

    parent_graph = {
        "nodes": [
            {"id": "read", "type": "basic_readimage"},
            {"id": "m_a", "type": "macro_ref", "params": {"macro_id": str(macro_a.id)}},
        ],
        "edges": [{"from": "read", "to": "m_a"}],
    }
    session.add(PipelineVersion(pipeline_id=parent.id, version_number=1, pipeline_json=parent_graph))
    session.commit()

    # Verify cyclic macro reference raises GraphCycleError containing the cyclic nesting path
    with pytest.raises(GraphCycleError) as excinfo:
        prepare_pipeline(session, parent.id, 3)

    assert excinfo.value.cycle == [str(macro_a.id), str(macro_b.id), str(macro_a.id)]


def test_type_integrity_channel_mismatch(session):
    # Setup a graph where a grayscale image feeds directly into an input that strictly requires 3/4 channels.
    # imageconversions_colortobinary expects 3 or 4 channels.
    # We feed it the output of imageconversions_grayimage (1 channel).

    pipeline = Pipeline(name="Type Mismatch Pipeline")
    session.add(pipeline)
    session.flush()

    # Invalid graph
    invalid_graph = {
        "nodes": [
            {"id": "read", "type": "basic_readimage"},
            {"id": "gray", "type": "imageconversions_grayimage"},
            {"id": "color_to_bin", "type": "imageconversions_colortobinary"},
        ],
        "edges": [{"from": "read", "to": "gray"}, {"from": "gray", "to": "color_to_bin"}],
    }

    session.add(PipelineVersion(pipeline_id=pipeline.id, version_number=1, pipeline_json=invalid_graph))
    session.commit()

    # Compiling this pipeline with 3-channel input should raise GraphTypeError
    with pytest.raises(GraphTypeError) as excinfo:
        prepare_pipeline(session, pipeline.id, 3)

    assert "Type mismatch on node 'color_to_bin'" in str(excinfo.value)
    assert "expected channels in [3, 4], got 1 channels" in str(excinfo.value)


def test_type_integrity_multi_port_compatible_and_incompatible(session):
    # Setup custom merge node (expects "image": [3,4], "mask": [1])
    # Case A: Valid connection:
    #   read (3 channels) -> merge (port="image")
    #   read (3 channels) -> gray (1 channel) -> merge (port="mask")

    pipeline = Pipeline(name="Multi Port Pipeline")
    session.add(pipeline)
    session.flush()

    valid_graph = {
        "nodes": [
            {"id": "read", "type": "basic_readimage"},
            {"id": "gray", "type": "imageconversions_grayimage"},
            {"id": "merge", "type": "merge_images"},
        ],
        "edges": [
            {"from": "read", "to": "merge", "input_port": "image"},
            {"from": "gray", "to": "merge", "input_port": "mask"},
        ],
    }

    session.add(PipelineVersion(pipeline_id=pipeline.id, version_number=1, pipeline_json=valid_graph))
    session.commit()

    # Should prepare without error since types match
    steps = prepare_pipeline(session, pipeline.id, 3)
    assert len(steps) == 3

    # Case B: Incompatible connection:
    #   read (3 channels) -> merge (port="mask")  -- invalid (expects 1 channel)
    #   gray (1 channel) -> merge (port="image")  -- invalid (expects 3/4 channels)
    pipeline_invalid = Pipeline(name="Incompatible Multi Port Pipeline")
    session.add(pipeline_invalid)
    session.flush()

    invalid_graph = {
        "nodes": [
            {"id": "read", "type": "basic_readimage"},
            {"id": "gray", "type": "imageconversions_grayimage"},
            {"id": "merge", "type": "merge_images"},
        ],
        "edges": [
            {"from": "read", "to": "merge", "input_port": "mask"},
            {"from": "gray", "to": "merge", "input_port": "image"},
        ],
    }

    session.add(PipelineVersion(pipeline_id=pipeline_invalid.id, version_number=1, pipeline_json=invalid_graph))
    session.commit()

    with pytest.raises(GraphTypeError) as excinfo:
        prepare_pipeline(session, pipeline_invalid.id, 3)

    assert "Type mismatch on node 'merge'" in str(excinfo.value)


@pytest.mark.parametrize(
    ("edge_operator", "threshold_operator"),
    [
        ("sobelderivatives_soblederivate", "thresholding_adaptivethreshold"),
        ("sobelderivatives_scharrderivate", "thresholding_otsuthreshold"),
        ("sobelderivatives_prewittoperator", "imageconversions_graytobinary"),
        ("sobelderivatives_robertsoperator", "thresholding_adaptivethreshold"),
        ("laplacian", "thresholding_otsuthreshold"),
    ],
)
def test_edge_detection_to_thresholding_compilation_and_execution(
    session, sample_image_b64, edge_operator, threshold_operator
):
    """Edge detection operators produce 1-channel outputs and must cleanly connect to 1-channel thresholding blocks."""
    pipeline = Pipeline(name=f"Edge Pipeline {edge_operator} -> {threshold_operator}")
    session.add(pipeline)
    session.flush()

    graph = {
        "nodes": [
            {"id": "read", "type": "basic_readimage"},
            {"id": "edge", "type": edge_operator},
            {"id": "thresh", "type": threshold_operator},
        ],
        "edges": [
            {"from": "read", "to": "edge"},
            {"from": "edge", "to": "thresh"},
        ],
    }

    session.add(PipelineVersion(pipeline_id=pipeline.id, version_number=1, pipeline_json=graph))
    session.commit()

    # 1. Compilation must succeed without GraphTypeError
    steps = prepare_pipeline(session, pipeline.id, 3)
    assert len(steps) == 3

    # 2. Execution must run and succeed through OpenCV
    req = PipelineRequest(image=sample_image_b64, pipeline=[])
    res = execute_graph_pipeline(session, pipeline.id, req)
    assert res.success is True
    assert len(res.step_results) == 2  # read_image is noop
    assert res.step_results[0].block_id == "edge"
    assert res.step_results[0].success is True
    assert res.step_results[1].block_id == "thresh"
    assert res.step_results[1].success is True


@pytest.mark.parametrize(
    "edge_operator",
    [
        "sobelderivatives_soblederivate",
        "sobelderivatives_scharrderivate",
        "sobelderivatives_prewittoperator",
        "sobelderivatives_robertsoperator",
        "laplacian",
    ],
)
def test_edge_detection_to_color_only_operator_raises_type_error(session, edge_operator):
    """Connecting a 1-channel edge output into a color-only operator (e.g. bgrtohsv) must be rejected."""
    pipeline = Pipeline(name=f"Invalid Edge Pipeline {edge_operator} -> bgrtohsv")
    session.add(pipeline)
    session.flush()

    graph = {
        "nodes": [
            {"id": "read", "type": "basic_readimage"},
            {"id": "edge", "type": edge_operator},
            {"id": "hsv", "type": "imageconversions_bgrtohsv"},
        ],
        "edges": [
            {"from": "read", "to": "edge"},
            {"from": "edge", "to": "hsv"},
        ],
    }

    session.add(PipelineVersion(pipeline_id=pipeline.id, version_number=1, pipeline_json=graph))
    session.commit()

    with pytest.raises(GraphTypeError) as excinfo:
        prepare_pipeline(session, pipeline.id, 3)

    assert "Type mismatch on node 'hsv'" in str(excinfo.value)
    assert "expected channels in [3, 4], got 1 channels" in str(excinfo.value)


def test_gabor_grayscale_output_type_is_bgr_for_downstream_conversion():
    graph = PipelineGraph.model_validate(
        {
            "nodes": [
                {"id": "read", "type": "basic_readimage"},
                {"id": "gabor", "type": "filtering_gaborfilter"},
                {"id": "hsv", "type": "imageconversions_bgrtohsv"},
            ],
            "edges": [{"from": "read", "to": "gabor"}, {"from": "gabor", "to": "hsv"}],
        }
    )

    steps = compile_graph(graph, input_channels=1)

    assert [step.type for step in steps] == ["basic_readimage", "filtering_gaborfilter", "imageconversions_bgrtohsv"]


def test_kmeans_grayscale_output_type_is_bgr_for_downstream_conversion():
    graph = PipelineGraph.model_validate(
        {
            "nodes": [
                {"id": "read", "type": "basic_readimage"},
                {"id": "kmeans", "type": "segmentation_kmeans"},
                {"id": "hsv", "type": "imageconversions_bgrtohsv"},
            ],
            "edges": [{"from": "read", "to": "kmeans"}, {"from": "kmeans", "to": "hsv"}],
        }
    )

    steps = compile_graph(graph, input_channels=1)

    assert [step.type for step in steps] == ["basic_readimage", "segmentation_kmeans", "imageconversions_bgrtohsv"]


def test_meanshift_grayscale_output_type_is_bgr_for_downstream_conversion():
    graph = PipelineGraph.model_validate(
        {
            "nodes": [
                {"id": "read", "type": "basic_readimage"},
                {"id": "meanshift", "type": "segmentation_meanshift"},
                {"id": "hsv", "type": "imageconversions_bgrtohsv"},
            ],
            "edges": [{"from": "read", "to": "meanshift"}, {"from": "meanshift", "to": "hsv"}],
        }
    )

    steps = compile_graph(graph, input_channels=1)

    assert [step.type for step in steps] == ["basic_readimage", "segmentation_meanshift", "imageconversions_bgrtohsv"]


@pytest.mark.parametrize(
    ("conversion_type", "inverse_type"),
    [
        ("imageconversions_bgrtohsv", "imageconversions_hsvtobgr"),
        ("imageconversions_bgrtolab", "imageconversions_labtobgr"),
        ("imageconversions_bgrtoycrcb", "imageconversions_ycrcbtobgr"),
    ],
)
def test_bgr_color_conversions_drop_alpha_in_channel_flow(conversion_type, inverse_type):
    graph = PipelineGraph.model_validate(
        {
            "nodes": [
                {"id": "read", "type": "basic_readimage"},
                {"id": "convert", "type": conversion_type},
                {"id": "inverse", "type": inverse_type},
            ],
            "edges": [{"from": "read", "to": "convert"}, {"from": "convert", "to": "inverse"}],
        }
    )

    steps = compile_graph(graph, input_channels=4)

    assert [step.type for step in steps] == ["basic_readimage", conversion_type, inverse_type]


def test_colormap_grayscale_output_type_is_bgr_for_downstream_conversion():
    graph = PipelineGraph.model_validate(
        {
            "nodes": [
                {"id": "read", "type": "basic_readimage"},
                {"id": "colormap", "type": "imageconversions_colormaps"},
                {"id": "hsv", "type": "imageconversions_bgrtohsv"},
            ],
            "edges": [{"from": "read", "to": "colormap"}, {"from": "colormap", "to": "hsv"}],
        }
    )

    steps = compile_graph(graph, input_channels=1)

    assert [step.type for step in steps] == [
        "basic_readimage",
        "imageconversions_colormaps",
        "imageconversions_bgrtohsv",
    ]


@pytest.mark.parametrize(
    "op_type",
    [
        "filtering_contourdetection",
        "drawingoperations_drawline",
        "drawingoperations_drawarrowline",
        "drawingoperations_drawcircle",
        "drawingoperations_drawellipse",
        "drawingoperations_drawrectangle",
        "drawingoperations_drawtext",
        "detection_smiledetection",
        "augmentation_sepiafilter",
    ],
)
def test_color_drawing_operators_turn_grayscale_into_bgr(op_type):
    graph = PipelineGraph.model_validate(
        {
            "nodes": [
                {"id": "read", "type": "basic_readimage"},
                {"id": "op", "type": op_type},
                {"id": "hsv", "type": "imageconversions_bgrtohsv"},
            ],
            "edges": [{"from": "read", "to": "op"}, {"from": "op", "to": "hsv"}],
        }
    )

    steps = compile_graph(graph, input_channels=1)

    assert [step.type for step in steps] == ["basic_readimage", op_type, "imageconversions_bgrtohsv"]


def _branch(*nodes: dict) -> dict:
    edges = [{"from": a["id"], "to": b["id"]} for a, b in zip(nodes, nodes[1:], strict=False)]
    return {"nodes": list(nodes), "edges": edges}


@pytest.mark.parametrize("input_channels", [1, 3, 4])
@pytest.mark.parametrize(
    ("control", "first", "second"), [("macro_if_else", "then", "else"), ("macro_blend", "left", "right")]
)
def test_branch_channels_come_from_the_control_block_input(control, first, second, input_channels):
    """A branch after a grayscale step works on 1 channel, whatever the original image had."""
    blur_and_otsu = [{"id": "blur", "type": "blurring_applyblur"}, {"id": "otsu", "type": "thresholding_otsuthreshold"}]
    graph = PipelineGraph.model_validate(
        _branch(
            {"id": "read", "type": "basic_readimage"},
            {"id": "gray", "type": "sobelderivatives_prewittoperator"},
            {
                "id": "ctl",
                "type": control,
                "branches": {
                    first: _branch(*blur_and_otsu),
                    second: _branch(
                        {
                            "id": "nested",
                            "type": "macro_if_else",
                            "branches": {"then": _branch(*blur_and_otsu), "else": _branch(blur_and_otsu[1])},
                        }
                    ),
                },
            },
        )
    )

    steps = compile_graph(graph, input_channels=input_channels)

    assert [step.type for step in steps[-1].branches[first]] == ["blurring_applyblur", "thresholding_otsuthreshold"]


def test_branch_type_mismatch_is_still_reported():
    """A colour-only block deeper in a branch is still rejected when the branch receives 1 channel."""
    graph = PipelineGraph.model_validate(
        _branch(
            {"id": "read", "type": "basic_readimage"},
            {"id": "gray", "type": "imageconversions_grayimage"},
            {
                "id": "ctl",
                "type": "macro_if_else",
                "branches": {
                    "then": _branch(
                        {"id": "blur", "type": "blurring_applyblur"}, {"id": "hsv", "type": "imageconversions_bgrtohsv"}
                    ),
                    "else": _branch({"id": "inv", "type": "imageconversions_invertimage"}),
                },
            },
        )
    )

    with pytest.raises(GraphTypeError, match="hsv"):
        compile_graph(graph, input_channels=3)


def test_legacy_steps_payload_keeps_control_block_branches():
    """A saved linear ``{steps: [...]}`` version keeps the branches of its control blocks."""
    payload = {
        "steps": [
            {"type": "basic_readimage", "block_id": "read"},
            {
                "type": "macro_if_else",
                "block_id": "ctl",
                "branches": {
                    "then": [{"type": "blurring_applyblur", "block_id": "blur"}],
                    "else": [{"type": "imageconversions_invertimage", "block_id": "inv"}],
                },
            },
        ]
    }

    steps = compile_graph(_coerce_graph(payload), input_channels=3)

    assert [step.type for step in steps[-1].branches["then"]] == ["blurring_applyblur"]
    assert [step.type for step in steps[-1].branches["else"]] == ["imageconversions_invertimage"]


@pytest.mark.parametrize(
    ("op_type", "params", "input_channels", "next_type"),
    [
        ("filtering_emboss", {"grayscale": "TRUE"}, 3, "thresholding_otsuthreshold"),
        ("filtering_emboss", {"grayscale": True}, 3, "thresholding_adaptivethreshold"),
        ("filtering_emboss", {"grayscale": "TRUE"}, 4, "imageconversions_grayimage"),
        ("filtering_emboss", {"grayscale": "FALSE"}, 3, "imageconversions_grayimage"),
        ("segmentation_grabcut", {"output_mode": "OVERLAY"}, 1, "imageconversions_grayimage"),
        ("segmentation_grabcut", {"output_mode": "FOREGROUND"}, 1, "thresholding_otsuthreshold"),
        ("segmentation_grabcut", {"output_mode": "MASK"}, 1, "thresholding_otsuthreshold"),
    ],
)
def test_parameter_dependent_output_channels_match_the_operator(op_type, params, input_channels, next_type):
    """The compiler tracks the channels Emboss and GrabCut really return for the chosen option."""
    graph = PipelineGraph.model_validate(
        _branch(
            {"id": "read", "type": "basic_readimage"},
            {"id": "op", "type": op_type, "params": params},
            {"id": "next", "type": next_type},
        )
    )

    steps = compile_graph(graph, input_channels=input_channels)

    shape = (32, 32) if input_channels == 1 else (32, 32, input_channels)
    image = np.random.default_rng(0).integers(0, 256, shape, dtype=np.uint8)
    out = execute_pipeline_array(image, steps[:2])
    assert (1 if out.ndim == 2 else out.shape[2]) in OPERATOR_PORT_SPECS[next_type][None]


@pytest.mark.parametrize(
    ("op_type", "params", "input_channels", "next_type"),
    [
        ("filtering_emboss", {"grayscale": "FALSE"}, 3, "thresholding_otsuthreshold"),
        ("segmentation_grabcut", {"output_mode": "OVERLAY"}, 1, "thresholding_otsuthreshold"),
        ("segmentation_grabcut", {"output_mode": "FOREGROUND"}, 1, "imageconversions_grayimage"),
    ],
)
def test_parameter_dependent_output_channels_still_reject_mismatches(op_type, params, input_channels, next_type):
    graph = PipelineGraph.model_validate(
        _branch(
            {"id": "read", "type": "basic_readimage"},
            {"id": "op", "type": op_type, "params": params},
            {"id": "next", "type": next_type},
        )
    )

    with pytest.raises(GraphTypeError, match="next"):
        compile_graph(graph, input_channels=input_channels)


@pytest.mark.parametrize(
    ("control", "first", "second"),
    [("macro_if_else", "then", "else"), ("macro_blend", "left", "right")],
)
def test_branch_first_node_type_mismatch_is_reported(control, first, second):
    """A colour-only block as the first node of a branch is rejected when the branch receives 1 channel."""
    graph = PipelineGraph.model_validate(
        _branch(
            {"id": "read", "type": "basic_readimage"},
            {"id": "gray", "type": "imageconversions_grayimage"},
            {
                "id": "ctl",
                "type": control,
                "branches": {
                    first: _branch({"id": "hsv", "type": "imageconversions_bgrtohsv"}),
                    second: _branch({"id": "inv", "type": "imageconversions_invertimage"}),
                },
            },
        )
    )

    with pytest.raises(GraphTypeError, match="hsv"):
        compile_graph(graph, input_channels=3)


@pytest.mark.parametrize(
    ("node_type", "input_channels"),
    [
        ("thresholding_otsuthreshold", 3),
        ("imageconversions_bgrtohsv", 1),
    ],
)
def test_source_node_type_mismatch_is_reported(node_type, input_channels):
    """A top-level source node with no incoming edges is validated against input_channels."""
    graph = PipelineGraph.model_validate(_branch({"id": "op", "type": node_type}))

    with pytest.raises(GraphTypeError, match="op"):
        compile_graph(graph, input_channels=input_channels)


def test_source_node_matching_input_channels_compiles():
    """A top-level source node whose port spec matches input_channels compiles cleanly."""
    graph = PipelineGraph.model_validate(_branch({"id": "otsu", "type": "thresholding_otsuthreshold"}))

    steps = compile_graph(graph, input_channels=1)

    assert [step.type for step in steps] == ["thresholding_otsuthreshold"]


def test_legacy_list_branch_chains_sequential_steps(session):
    """Legacy list-form branches run sequentially, so step 2 sees step 1's output channels."""
    pipeline = Pipeline(name="Legacy List Branch Pipeline")
    session.add(pipeline)
    session.flush()

    graph_json = {
        "nodes": [
            {"id": "read", "type": "basic_readimage"},
            {
                "id": "ctl",
                "type": "macro_if_else",
                "params": {
                    "if_branch": [
                        {"id": "gray", "type": "imageconversions_grayimage"},
                        {"id": "otsu", "type": "thresholding_otsuthreshold"},
                    ],
                    "else_branch": [
                        {"id": "inv", "type": "imageconversions_invertimage"},
                    ],
                },
            },
        ],
        "edges": [{"from": "read", "to": "ctl"}],
    }
    session.add(PipelineVersion(pipeline_id=pipeline.id, version_number=1, pipeline_json=graph_json))
    session.commit()

    steps = prepare_pipeline(session, pipeline.id, 3)

    assert [step.type for step in steps[-1].branches["then"]] == [
        "imageconversions_grayimage",
        "thresholding_otsuthreshold",
    ]


@pytest.mark.parametrize(
    ("if_branch", "expected_node"),
    [
        ([{"id": "otsu", "type": "thresholding_otsuthreshold"}], "otsu"),
        (
            [
                {"id": "gray", "type": "imageconversions_grayimage"},
                {"id": "hsv", "type": "imageconversions_bgrtohsv"},
            ],
            "hsv",
        ),
    ],
)
def test_legacy_list_branch_type_mismatch_is_reported(session, if_branch, expected_node):
    """Type mismatches at step 1 or later steps of a legacy list-form branch still raise GraphTypeError."""
    pipeline = Pipeline(name="Invalid Legacy List Branch Pipeline")
    session.add(pipeline)
    session.flush()

    graph_json = {
        "nodes": [
            {"id": "read", "type": "basic_readimage"},
            {
                "id": "ctl",
                "type": "macro_if_else",
                "params": {
                    "if_branch": if_branch,
                    "else_branch": [{"id": "inv", "type": "imageconversions_invertimage"}],
                },
            },
        ],
        "edges": [{"from": "read", "to": "ctl"}],
    }
    session.add(PipelineVersion(pipeline_id=pipeline.id, version_number=1, pipeline_json=graph_json))
    session.commit()

    with pytest.raises(GraphTypeError, match=expected_node):
        prepare_pipeline(session, pipeline.id, 3)
