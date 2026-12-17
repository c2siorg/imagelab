export const restorationBlocks = [
  {
    type: "restoration_whitebalance",
    message0: "White Balance %1 Strength %2",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "strength",
        value: 1.0,
        min: 0.0,
        max: 1.0,
        precision: 0.05,
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "conversions_style",
    tooltip: "Applies Gray-World automatic white balance to remove color casts.",
  },
  {
    type: "restoration_dehaze",
    message0: "Dehaze %1 Strength %2",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "strength",
        value: 0.75,
        min: 0.0,
        max: 1.0,
        precision: 0.05,
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "conversions_style",
    tooltip: "Applies fast Dark-Channel Prior dehazing to recover clarity in hazy or foggy images.",
  },
  {
    type: "restoration_shadowhighlight",
    message0: "Shadow / Highlight %1 Shadows %2 %3 Highlights %4",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "shadows",
        value: 40,
        min: 0,
        max: 100,
        precision: 1,
      },
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "highlights",
        value: 30,
        min: 0,
        max: 100,
        precision: 1,
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "conversions_style",
    tooltip:
      "Brightens dark shadows and recovers blown-out highlights using adaptive luminance tone mapping.",
  },
];
