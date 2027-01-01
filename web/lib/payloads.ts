// Payloads from GET /me, POST /versions, and POST /compare.
// tests/test_payload_contract.py fails when the API no longer returns these.
// `satisfies` fails the site build when web/lib/types.ts disagrees.

import type { Account, CompareResult, ResumeVersion } from "./types";

export const accountPayload = {
  "email": "ada@example.test",
  "nameOnResume": "Ada Lovelace",
  "company": "Northwind",
  "school": null,
  "discipline": "software",
  "scoresPublic": false
} satisfies Account;

export const versionPayload = {
  "id": "version-a",
  "discipline": "software",
  "company": "Northwind",
  "label": "v2",
  "fileName": "two.txt",
  "uploadedAt": "2026-01-01T00:00:00+00:00",
  "note": "Added a metric",
  "ratings": {
    "overall": 1026
  },
  "fields": {
    "software": {
      "elo": 1026,
      "status": "rated",
      "message": null,
      "standing": {
        "status": "rated",
        "message": null,
        "band": "1000–1050",
        "percentile": 1.0,
        "histogram": [
          {
            "id": "under-850",
            "label": "Under 850",
            "count": 14
          },
          {
            "id": "850–900",
            "label": "850–900",
            "count": 12
          },
          {
            "id": "900–950",
            "label": "900–950",
            "count": 13
          },
          {
            "id": "950–1000",
            "label": "950–1000",
            "count": 17
          },
          {
            "id": "1000–1050",
            "label": "1000–1050",
            "count": 23
          },
          {
            "id": "1050–1100",
            "label": "1050–1100",
            "count": 19
          },
          {
            "id": "1100–1150",
            "label": "1100–1150",
            "count": 25
          },
          {
            "id": "1150–1200",
            "label": "1150–1200",
            "count": 15
          },
          {
            "id": "1200–1250",
            "label": "1200–1250",
            "count": 10
          },
          {
            "id": "1250–1300",
            "label": "1250–1300",
            "count": 1
          },
          {
            "id": "1300–1350",
            "label": "1300–1350",
            "count": 0
          },
          {
            "id": "1350+",
            "label": "1350+",
            "count": 0
          }
        ],
        "neighbors": [
          {
            "company": "Northwind",
            "relation": "same"
          }
        ],
        "matchesPlayed": 4,
        "matchBudget": 8
      }
    },
    "aerospace": {
      "elo": null,
      "status": null,
      "message": null
    },
    "biomedical": {
      "elo": null,
      "status": null,
      "message": null
    },
    "mechanical": {
      "elo": null,
      "status": null,
      "message": null
    },
    "electrical": {
      "elo": null,
      "status": null,
      "message": null
    },
    "civil": {
      "elo": null,
      "status": null,
      "message": null
    },
    "chemical": {
      "elo": null,
      "status": null,
      "message": null
    },
    "computer": {
      "elo": null,
      "status": null,
      "message": null
    },
    "finance": {
      "elo": null,
      "status": null,
      "message": null
    },
    "consulting": {
      "elo": null,
      "status": null,
      "message": null
    }
  },
  "categories": {
    "clarity": 1026,
    "depth": 1026,
    "fit": 1026,
    "impact": 1026,
    "leadership": 1026,
    "trajectory": 1026
  },
  "overallStanding": {
    "status": "rated",
    "message": null,
    "band": "1000–1050",
    "percentile": 1.0,
    "histogram": [
      {
        "id": "under-850",
        "label": "Under 850",
        "count": 14
      },
      {
        "id": "850–900",
        "label": "850–900",
        "count": 12
      },
      {
        "id": "900–950",
        "label": "900–950",
        "count": 13
      },
      {
        "id": "950–1000",
        "label": "950–1000",
        "count": 17
      },
      {
        "id": "1000–1050",
        "label": "1000–1050",
        "count": 23
      },
      {
        "id": "1050–1100",
        "label": "1050–1100",
        "count": 19
      },
      {
        "id": "1100–1150",
        "label": "1100–1150",
        "count": 25
      },
      {
        "id": "1150–1200",
        "label": "1150–1200",
        "count": 15
      },
      {
        "id": "1200–1250",
        "label": "1200–1250",
        "count": 10
      },
      {
        "id": "1250–1300",
        "label": "1250–1300",
        "count": 1
      },
      {
        "id": "1300–1350",
        "label": "1300–1350",
        "count": 0
      },
      {
        "id": "1350+",
        "label": "1350+",
        "count": 0
      }
    ],
    "neighbors": [
      {
        "company": "Northwind",
        "relation": "same"
      }
    ],
    "matchesPlayed": 4,
    "matchBudget": 8
  },
  "standing": {
    "status": "rated",
    "message": null,
    "band": "1000–1050",
    "percentile": 1.0,
    "histogram": [
      {
        "id": "under-850",
        "label": "Under 850",
        "count": 14
      },
      {
        "id": "850–900",
        "label": "850–900",
        "count": 12
      },
      {
        "id": "900–950",
        "label": "900–950",
        "count": 13
      },
      {
        "id": "950–1000",
        "label": "950–1000",
        "count": 17
      },
      {
        "id": "1000–1050",
        "label": "1000–1050",
        "count": 23
      },
      {
        "id": "1050–1100",
        "label": "1050–1100",
        "count": 19
      },
      {
        "id": "1100–1150",
        "label": "1100–1150",
        "count": 25
      },
      {
        "id": "1150–1200",
        "label": "1150–1200",
        "count": 15
      },
      {
        "id": "1200–1250",
        "label": "1200–1250",
        "count": 10
      },
      {
        "id": "1250–1300",
        "label": "1250–1300",
        "count": 1
      },
      {
        "id": "1300–1350",
        "label": "1300–1350",
        "count": 0
      },
      {
        "id": "1350+",
        "label": "1350+",
        "count": 0
      }
    ],
    "neighbors": [
      {
        "company": "Northwind",
        "relation": "same"
      }
    ],
    "matchesPlayed": 4,
    "matchBudget": 8
  }
} satisfies ResumeVersion;

export const comparePayload = {
  "a": {
    "id": "version-a",
    "discipline": "software",
    "company": "Northwind",
    "label": "v1",
    "fileName": "one.txt",
    "uploadedAt": "2026-01-01T00:00:00+00:00",
    "note": "First version",
    "ratings": {
      "overall": 1015
    },
    "fields": {
      "software": {
        "elo": 1015,
        "status": "rated",
        "message": null,
        "standing": {
          "status": "rated",
          "message": null,
          "band": "1000–1050",
          "percentile": 0.0,
          "histogram": [
            {
              "id": "under-850",
              "label": "Under 850",
              "count": 14
            },
            {
              "id": "850–900",
              "label": "850–900",
              "count": 12
            },
            {
              "id": "900–950",
              "label": "900–950",
              "count": 13
            },
            {
              "id": "950–1000",
              "label": "950–1000",
              "count": 17
            },
            {
              "id": "1000–1050",
              "label": "1000–1050",
              "count": 23
            },
            {
              "id": "1050–1100",
              "label": "1050–1100",
              "count": 19
            },
            {
              "id": "1100–1150",
              "label": "1100–1150",
              "count": 25
            },
            {
              "id": "1150–1200",
              "label": "1150–1200",
              "count": 15
            },
            {
              "id": "1200–1250",
              "label": "1200–1250",
              "count": 10
            },
            {
              "id": "1250–1300",
              "label": "1250–1300",
              "count": 1
            },
            {
              "id": "1300–1350",
              "label": "1300–1350",
              "count": 0
            },
            {
              "id": "1350+",
              "label": "1350+",
              "count": 0
            }
          ],
          "neighbors": [
            {
              "company": "Northwind",
              "relation": "same"
            }
          ],
          "matchesPlayed": 5,
          "matchBudget": 8
        }
      },
      "aerospace": {
        "elo": null,
        "status": null,
        "message": null
      },
      "biomedical": {
        "elo": null,
        "status": null,
        "message": null
      },
      "mechanical": {
        "elo": null,
        "status": null,
        "message": null
      },
      "electrical": {
        "elo": null,
        "status": null,
        "message": null
      },
      "civil": {
        "elo": null,
        "status": null,
        "message": null
      },
      "chemical": {
        "elo": null,
        "status": null,
        "message": null
      },
      "computer": {
        "elo": null,
        "status": null,
        "message": null
      },
      "finance": {
        "elo": null,
        "status": null,
        "message": null
      },
      "consulting": {
        "elo": null,
        "status": null,
        "message": null
      }
    },
    "categories": {
      "clarity": 1015,
      "depth": 1015,
      "fit": 1015,
      "impact": 1015,
      "leadership": 1015,
      "trajectory": 1015
    },
    "overallStanding": {
      "status": "rated",
      "message": null,
      "band": "1000–1050",
      "percentile": 0.0,
      "histogram": [
        {
          "id": "under-850",
          "label": "Under 850",
          "count": 14
        },
        {
          "id": "850–900",
          "label": "850–900",
          "count": 12
        },
        {
          "id": "900–950",
          "label": "900–950",
          "count": 13
        },
        {
          "id": "950–1000",
          "label": "950–1000",
          "count": 17
        },
        {
          "id": "1000–1050",
          "label": "1000–1050",
          "count": 23
        },
        {
          "id": "1050–1100",
          "label": "1050–1100",
          "count": 19
        },
        {
          "id": "1100–1150",
          "label": "1100–1150",
          "count": 25
        },
        {
          "id": "1150–1200",
          "label": "1150–1200",
          "count": 15
        },
        {
          "id": "1200–1250",
          "label": "1200–1250",
          "count": 10
        },
        {
          "id": "1250–1300",
          "label": "1250–1300",
          "count": 1
        },
        {
          "id": "1300–1350",
          "label": "1300–1350",
          "count": 0
        },
        {
          "id": "1350+",
          "label": "1350+",
          "count": 0
        }
      ],
      "neighbors": [
        {
          "company": "Northwind",
          "relation": "same"
        }
      ],
      "matchesPlayed": 5,
      "matchBudget": 8
    },
    "standing": {
      "status": "rated",
      "message": null,
      "band": "1000–1050",
      "percentile": 0.0,
      "histogram": [
        {
          "id": "under-850",
          "label": "Under 850",
          "count": 14
        },
        {
          "id": "850–900",
          "label": "850–900",
          "count": 12
        },
        {
          "id": "900–950",
          "label": "900–950",
          "count": 13
        },
        {
          "id": "950–1000",
          "label": "950–1000",
          "count": 17
        },
        {
          "id": "1000–1050",
          "label": "1000–1050",
          "count": 23
        },
        {
          "id": "1050–1100",
          "label": "1050–1100",
          "count": 19
        },
        {
          "id": "1100–1150",
          "label": "1100–1150",
          "count": 25
        },
        {
          "id": "1150–1200",
          "label": "1150–1200",
          "count": 15
        },
        {
          "id": "1200–1250",
          "label": "1200–1250",
          "count": 10
        },
        {
          "id": "1250–1300",
          "label": "1250–1300",
          "count": 1
        },
        {
          "id": "1300–1350",
          "label": "1300–1350",
          "count": 0
        },
        {
          "id": "1350+",
          "label": "1350+",
          "count": 0
        }
      ],
      "neighbors": [
        {
          "company": "Northwind",
          "relation": "same"
        }
      ],
      "matchesPlayed": 5,
      "matchBudget": 8
    }
  },
  "b": {
    "id": "version-b",
    "discipline": "software",
    "company": "Northwind",
    "label": "v2",
    "fileName": "two.txt",
    "uploadedAt": "2026-01-01T00:00:00+00:00",
    "note": "Added a metric",
    "ratings": {
      "overall": 1026
    },
    "fields": {
      "software": {
        "elo": 1026,
        "status": "rated",
        "message": null,
        "standing": {
          "status": "rated",
          "message": null,
          "band": "1000–1050",
          "percentile": 1.0,
          "histogram": [
            {
              "id": "under-850",
              "label": "Under 850",
              "count": 14
            },
            {
              "id": "850–900",
              "label": "850–900",
              "count": 12
            },
            {
              "id": "900–950",
              "label": "900–950",
              "count": 13
            },
            {
              "id": "950–1000",
              "label": "950–1000",
              "count": 17
            },
            {
              "id": "1000–1050",
              "label": "1000–1050",
              "count": 23
            },
            {
              "id": "1050–1100",
              "label": "1050–1100",
              "count": 19
            },
            {
              "id": "1100–1150",
              "label": "1100–1150",
              "count": 25
            },
            {
              "id": "1150–1200",
              "label": "1150–1200",
              "count": 15
            },
            {
              "id": "1200–1250",
              "label": "1200–1250",
              "count": 10
            },
            {
              "id": "1250–1300",
              "label": "1250–1300",
              "count": 1
            },
            {
              "id": "1300–1350",
              "label": "1300–1350",
              "count": 0
            },
            {
              "id": "1350+",
              "label": "1350+",
              "count": 0
            }
          ],
          "neighbors": [
            {
              "company": "Northwind",
              "relation": "same"
            }
          ],
          "matchesPlayed": 4,
          "matchBudget": 8
        }
      },
      "aerospace": {
        "elo": null,
        "status": null,
        "message": null
      },
      "biomedical": {
        "elo": null,
        "status": null,
        "message": null
      },
      "mechanical": {
        "elo": null,
        "status": null,
        "message": null
      },
      "electrical": {
        "elo": null,
        "status": null,
        "message": null
      },
      "civil": {
        "elo": null,
        "status": null,
        "message": null
      },
      "chemical": {
        "elo": null,
        "status": null,
        "message": null
      },
      "computer": {
        "elo": null,
        "status": null,
        "message": null
      },
      "finance": {
        "elo": null,
        "status": null,
        "message": null
      },
      "consulting": {
        "elo": null,
        "status": null,
        "message": null
      }
    },
    "categories": {
      "clarity": 1026,
      "depth": 1026,
      "fit": 1026,
      "impact": 1026,
      "leadership": 1026,
      "trajectory": 1026
    },
    "overallStanding": {
      "status": "rated",
      "message": null,
      "band": "1000–1050",
      "percentile": 1.0,
      "histogram": [
        {
          "id": "under-850",
          "label": "Under 850",
          "count": 14
        },
        {
          "id": "850–900",
          "label": "850–900",
          "count": 12
        },
        {
          "id": "900–950",
          "label": "900–950",
          "count": 13
        },
        {
          "id": "950–1000",
          "label": "950–1000",
          "count": 17
        },
        {
          "id": "1000–1050",
          "label": "1000–1050",
          "count": 23
        },
        {
          "id": "1050–1100",
          "label": "1050–1100",
          "count": 19
        },
        {
          "id": "1100–1150",
          "label": "1100–1150",
          "count": 25
        },
        {
          "id": "1150–1200",
          "label": "1150–1200",
          "count": 15
        },
        {
          "id": "1200–1250",
          "label": "1200–1250",
          "count": 10
        },
        {
          "id": "1250–1300",
          "label": "1250–1300",
          "count": 1
        },
        {
          "id": "1300–1350",
          "label": "1300–1350",
          "count": 0
        },
        {
          "id": "1350+",
          "label": "1350+",
          "count": 0
        }
      ],
      "neighbors": [
        {
          "company": "Northwind",
          "relation": "same"
        }
      ],
      "matchesPlayed": 4,
      "matchBudget": 8
    },
    "standing": {
      "status": "rated",
      "message": null,
      "band": "1000–1050",
      "percentile": 1.0,
      "histogram": [
        {
          "id": "under-850",
          "label": "Under 850",
          "count": 14
        },
        {
          "id": "850–900",
          "label": "850–900",
          "count": 12
        },
        {
          "id": "900–950",
          "label": "900–950",
          "count": 13
        },
        {
          "id": "950–1000",
          "label": "950–1000",
          "count": 17
        },
        {
          "id": "1000–1050",
          "label": "1000–1050",
          "count": 23
        },
        {
          "id": "1050–1100",
          "label": "1050–1100",
          "count": 19
        },
        {
          "id": "1100–1150",
          "label": "1100–1150",
          "count": 25
        },
        {
          "id": "1150–1200",
          "label": "1150–1200",
          "count": 15
        },
        {
          "id": "1200–1250",
          "label": "1200–1250",
          "count": 10
        },
        {
          "id": "1250–1300",
          "label": "1250–1300",
          "count": 1
        },
        {
          "id": "1300–1350",
          "label": "1300–1350",
          "count": 0
        },
        {
          "id": "1350+",
          "label": "1350+",
          "count": 0
        }
      ],
      "neighbors": [
        {
          "company": "Northwind",
          "relation": "same"
        }
      ],
      "matchesPlayed": 4,
      "matchBudget": 8
    }
  },
  "role": "software",
  "pB": 0.44999999999999996,
  "eloA": 1015,
  "eloB": 1026,
  "orders": [
    {
      "left": "a",
      "choice": "left",
      "probabilities": {
        "left": 0.55,
        "right": 0.44999999999999996
      },
      "confidence": 0.10000000000000009,
      "noul": 0.55,
      "model": "scripted-judge"
    },
    {
      "left": "b",
      "choice": "right",
      "probabilities": {
        "left": 0.44999999999999996,
        "right": 0.55
      },
      "confidence": 0.10000000000000009,
      "noul": 0.44999999999999996,
      "model": "scripted-judge"
    }
  ],
  "categories": [
    {
      "id": "impact",
      "pB": 0.44999999999999996,
      "eloA": 1015,
      "eloB": 980
    },
    {
      "id": "depth",
      "pB": 0.44999999999999996,
      "eloA": 1015,
      "eloB": 980
    },
    {
      "id": "leadership",
      "pB": 0.44999999999999996,
      "eloA": 1015,
      "eloB": 980
    },
    {
      "id": "fit",
      "pB": 0.44999999999999996,
      "eloA": 1015,
      "eloB": 980
    },
    {
      "id": "trajectory",
      "pB": 0.44999999999999996,
      "eloA": 1015,
      "eloB": 980
    },
    {
      "id": "clarity",
      "pB": 0.44999999999999996,
      "eloA": 1015,
      "eloB": 980
    }
  ]
} satisfies CompareResult;
