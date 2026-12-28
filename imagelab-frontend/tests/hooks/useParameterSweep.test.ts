/**
 * @vitest-environment jsdom
 */
import { act, cleanup, renderHook } from "@testing-library/react";
import type * as Blockly from "blockly";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_URL } from "../../src/api/client";
import type { SweepRequest, SweepResponse } from "../../src/api/sweep";
import {
  buildAxisValues,
  countVariants,
  decimalsFor,
  fitToField,
  getSweepableParams,
  useParameterSweep,
} from "../../src/hooks/useParameterSweep";

const REQUEST: SweepRequest = {
  image: "SU1H",
  image_format: "png",
  graph: { nodes: [], edges: [] },
  target_block_id: "bin-1",
  axes: [{ param: "thresholdValue", values: [50, 100] }],
};

const RESPONSE: SweepResponse = {
  success: true,
  prefix_cached: true,
  total_ms: 12,
  variants: [
    {
      params: { thresholdValue: 50 },
      image: "QQ==",
      image_format: "png",
      latency_ms: 4,
      error: null,
    },
    {
      params: { thresholdValue: 100 },
      image: "Qg==",
      image_format: "png",
      latency_ms: 5,
      error: null,
    },
  ],
};

function reply(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn(() => reply(200, RESPONSE));
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("buildAxisValues", () => {
  it("never builds more values than one sweep can use", () => {
    expect(buildAxisValues(0, 100, 10_000_000)).toHaveLength(17);
  });

  it("spreads the values evenly from min to max", () => {
    expect(buildAxisValues(50, 200, 4)).toEqual([50, 100, 150, 200]);
  });

  it("rounds to the allowed decimals", () => {
    expect(buildAxisValues(0, 1, 4, 2)).toEqual([0, 0.33, 0.67, 1]);
  });

  it("keeps values that become equal after rounding only once", () => {
    expect(buildAxisValues(1, 3, 5)).toEqual([1, 2, 3]);
  });

  it("gives one value for one step, and none for invalid input", () => {
    expect(buildAxisValues(7, 20, 1)).toEqual([7]);
    expect(buildAxisValues(Number.NaN, 20, 3)).toEqual([]);
    expect(buildAxisValues(1, 20, 0)).toEqual([]);
  });
});

describe("decimalsFor", () => {
  it("reads the decimals from a field's precision", () => {
    expect(decimalsFor(1)).toBe(0);
    expect(decimalsFor(0.1)).toBe(1);
    expect(decimalsFor(0.25)).toBe(2);
    expect(decimalsFor(undefined)).toBe(2);
  });
});

describe("fitToField", () => {
  it("clamps to the field's limits and rounds to its precision, like setFieldValue", () => {
    expect(fitToField(3.3, { precision: 0.5 })).toBe(3.5);
    expect(fitToField(1, { min: 3, precision: 1 })).toBe(3);
    expect(fitToField(300, { max: 255 })).toBe(255);
    expect(fitToField(1.23, { precision: 0.05 })).toBe(1.25);
    expect(fitToField(7.4, {})).toBe(7.4);
  });

  it("applies the field's own validator last, and passes on a refusal", () => {
    const odd = (value: number) =>
      Math.round(value) % 2 === 0 ? Math.round(value) + 1 : Math.round(value);
    expect(fitToField(4, { min: 1, max: 11, precision: 1, validate: odd })).toBe(5);
    expect(fitToField(20, { max: 11, validate: odd })).toBe(11);
    expect(fitToField(3, { validate: () => null })).toBeNull();
  });
});

describe("countVariants", () => {
  it("multiplies the number of values on each axis", () => {
    expect(countVariants([{ values: [1, 2, 3, 4] }, { values: [1, 2, 3] }])).toBe(12);
    expect(countVariants([{ values: [1, 2] }])).toBe(2);
    expect(countVariants([])).toBe(0);
  });
});

describe("getSweepableParams", () => {
  it("lists the number and dropdown fields of a block", () => {
    const numberField = {
      name: "thresholdValue",
      getValue: () => 127,
      getMin: () => 0,
      getMax: () => 255,
      getPrecision: () => 1,
    };
    const dropdownField = {
      name: "type",
      getValue: () => "BINARY",
      getOptions: () => [
        ["Binary", "BINARY"],
        ["Inverted", "BINARY_INV"],
      ],
    };
    const labelField = { name: undefined, getValue: () => "Threshold" };
    const block = {
      inputList: [{ fieldRow: [labelField, numberField] }, { fieldRow: [dropdownField] }],
    } as unknown as Blockly.Block;

    expect(getSweepableParams(block)).toEqual([
      {
        kind: "number",
        name: "thresholdValue",
        label: "thresholdValue",
        value: 127,
        min: 0,
        max: 255,
        precision: 1,
      },
      {
        kind: "dropdown",
        name: "type",
        label: "type",
        value: "BINARY",
        options: ["BINARY", "BINARY_INV"],
      },
    ]);
  });

  it("leaves out limits the field does not have", () => {
    const field = {
      name: "sigma",
      getValue: () => 1.5,
      getMin: () => -Infinity,
      getMax: () => Infinity,
      getPrecision: () => 0,
    };
    const block = { inputList: [{ fieldRow: [field] }] } as unknown as Blockly.Block;

    expect(getSweepableParams(block)).toEqual([
      { kind: "number", name: "sigma", label: "sigma", value: 1.5 },
    ]);
  });
});

describe("useParameterSweep", () => {
  it("posts the sweep and keeps the result", async () => {
    const { result } = renderHook(() => useParameterSweep());
    await act(() => result.current.run(REQUEST));

    expect(fetchMock).toHaveBeenCalledWith(`${API_URL}/api/v1/pipeline/sweep`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(REQUEST),
    });
    expect(result.current.status).toBe("done");
    expect(result.current.result).toEqual(RESPONSE);
    expect(result.current.error).toBeNull();
  });

  it("shows the backend's message when it refuses the sweep", async () => {
    fetchMock.mockImplementation(() =>
      reply(400, { detail: "Target block 'bin-1' not found in pipeline." }),
    );
    const { result } = renderHook(() => useParameterSweep());
    await act(() => result.current.run(REQUEST));

    expect(result.current.status).toBe("error");
    expect(result.current.error).toBe("Target block 'bin-1' not found in pipeline.");
  });

  it("shows validation messages from a 422 reply", async () => {
    fetchMock.mockImplementation(() =>
      reply(422, {
        detail: [{ msg: "Value error, Total parameter sweep variants (20) must not exceed 16." }],
      }),
    );
    const { result } = renderHook(() => useParameterSweep());
    await act(() => result.current.run(REQUEST));

    expect(result.current.error).toBe(
      "Value error, Total parameter sweep variants (20) must not exceed 16.",
    );
  });

  it("explains when the server cannot be reached", async () => {
    fetchMock.mockImplementation(() => Promise.reject(new TypeError("Failed to fetch")));
    const { result } = renderHook(() => useParameterSweep());
    await act(() => result.current.run(REQUEST));

    expect(result.current.status).toBe("error");
    expect(result.current.error).toBe("Failed to fetch");
  });

  it("keeps the newest sweep when an older reply arrives late", async () => {
    let answerOld: (value: Response) => void = () => undefined;
    fetchMock.mockImplementationOnce(
      () =>
        new Promise<Response>((resolve) => {
          answerOld = resolve;
        }),
    );
    const { result } = renderHook(() => useParameterSweep());

    let oldRun: Promise<void> = Promise.resolve();
    act(() => {
      oldRun = result.current.run(REQUEST);
    });
    await act(() => result.current.run(REQUEST));
    await act(async () => {
      answerOld(new Response(JSON.stringify({ ...RESPONSE, total_ms: 999 }), { status: 200 }));
      await oldRun;
    });

    expect(result.current.result?.total_ms).toBe(12);
  });

  it("forgets the result and ignores a pending reply after reset", async () => {
    let answer: (value: Response) => void = () => undefined;
    fetchMock.mockImplementationOnce(
      () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    );
    const { result } = renderHook(() => useParameterSweep());

    let pending: Promise<void> = Promise.resolve();
    act(() => {
      pending = result.current.run(REQUEST);
    });
    act(() => result.current.reset());
    await act(async () => {
      answer(new Response(JSON.stringify(RESPONSE), { status: 200 }));
      await pending;
    });

    expect(result.current.status).toBe("idle");
    expect(result.current.result).toBeNull();
  });
});
