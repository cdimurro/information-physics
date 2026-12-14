(* Information Physics — Wolfram Engine 15.0 Symbolic & Numerical Verification *)
Print["=== Wolfram Engine Version ==="];
Print[$Version];

(* W1: Symbolic Gouy-Stodola & Landauer vs CMOS scale check *)
kB = 1.380649*^-23;
T0 = 293.15;
landauerJ = kB * T0 * Log[2];
mwhJ = 3.6*^9;
Print["=== W1: Thermodynamic & Compute Scale ==="];
Print["kB * T0 * ln(2) [J/bit] = ", ScientificForm[N[landauerJ], 6]];
Print["Landauer bits per MWh   = ", ScientificForm[N[mwhJ / landauerJ], 6]];
Print["Ratio (0.7 pJ CMOS op / Landauer) = ", ScientificForm[N[0.7*^-12 / landauerJ], 5]];

(* W2: Verify DPI & Blackwell EVSI monotonicity across 500 random 3-world garblings *)
SeedRandom[20261213];
kl[p_, q_] := Total[Table[If[p[[i]] == 0, 0, p[[i]] Log[p[[i]] / q[[i]]]], {i, Length[p]}]];
evsiLoss[prior_, loss_, mat_] := Module[{m = Length[prior], k = Dimensions[mat][[2]], base, priorRes, expRes = 0},
  base = prior . loss;
  priorRes = base - Max[prior * loss];
  Do[
    Module[{psig, post, condRes},
      psig = Sum[prior[[w]] * mat[[w, s]], {w, m}];
      If[psig > 10^-15,
        post = Table[prior[[w]] * mat[[w, s]] / psig, {w, m}];
        condRes = post . loss - Max[post * loss];
        expRes += psig * condRes;
      ];
    ],
    {s, k}
  ];
  Max[0, priorRes - expRes]
];

dpiViolations = 0;
voiViolations = 0;
Do[
  p = Normalize[RandomReal[{0.05, 1}, 3], Total];
  q = Normalize[RandomReal[{0.05, 1}, 3], Total];
  loss = RandomReal[{10, 500}, 3];
  m1 = Map[Normalize[#, Total] &, RandomReal[{0.01, 1}, {3, 3}]];
  garble = Map[Normalize[#, Total] &, RandomReal[{0.01, 1}, {3, 3}]];
  m2 = m1 . garble;
  kl0 = kl[p, q];
  kl1 = kl[p . m1, q . m1];
  kl2 = kl[p . m2, q . m2];
  If[kl2 > kl1 + 10^-11 || kl1 > kl0 + 10^-11, dpiViolations++];
  evpi = p . loss - Max[p * loss];
  e1 = evsiLoss[p, loss, m1];
  e2 = evsiLoss[p, loss, m2];
  If[e2 > e1 + 10^-11 || e1 > evpi + 10^-11, voiViolations++];
  , {500}
];
Print["=== W2: 500 Random 3-World Garbling Audit ==="];
Print["DPI violations (expected 0)      = ", dpiViolations];
Print["Blackwell VoI violations (exp 0) = ", voiViolations];

(* W3: Exact MCKP ILP Oracle via LinearOptimization vs Greedy VoC Decomposition *)
solveExactMCKP[classes_, budget_] := Module[
  {n = Length[classes], vars = {}, objTerms = {}, costTerms = {}, classCons = {}, sol},
  Do[
    Module[{cOpts = classes[[i]], vList = {}},
      Do[
        Module[{v = Symbol["x" <> ToString[i] <> "o" <> ToString[j]]},
          AppendTo[vars, v];
          AppendTo[vList, v];
          AppendTo[objTerms, cOpts[[j, 2]] * v];
          AppendTo[costTerms, cOpts[[j, 1]] * v];
        ],
        {j, Length[cOpts]}
      ];
      AppendTo[classCons, Total[vList] <= 1];
    ],
    {i, n}
  ];
  sol = LinearOptimization[
    -Total[objTerms],
    Join[classCons, {Total[costTerms] <= budget}, Thread[0 <= vars <= 1]],
    Map[Element[#, Integers] &, vars],
    "PrimalMinimumValue"
  ];
  N[-sol]
];

greedyTop1[classes_, budget_] := Module[{tops, rem = budget, total = 0},
  (* Current baseline V0: pick single max-net option per class, then sort by net/cost *)
  tops = Table[
    Module[{best = First[SortBy[classes[[i]], -#[[2]] &]]},
      {best[[1]], best[[2]], If[best[[1]] == 0, Infinity, best[[2]] / best[[1]]]}
    ],
    {i, Length[classes]}
  ];
  tops = SortBy[tops, {-#[[3]], -#[[2]]} &];
  Do[
    If[t[[2]] > 0 && t[[1]] <= rem, rem -= t[[1]]; total += t[[2]]],
    {t, tops}
  ];
  N[total]
];

solveExactTop1[classes_, budget_] := Module[{topClasses},
  topClasses = Table[{First[SortBy[classes[[i]], -#[[2]] &]]}, {i, Length[classes]}];
  solveExactMCKP[topClasses, budget]
];

(* Run 60 synthetic portfolios across 3 realistic Pisinger-style regimes: 8 assets x 3 sensors each *)
SeedRandom[42];
regimes = {"weakly_correlated", "strongly_correlated", "multi_tier_industrial"};
Print["=== W3: Exact ILP Oracle VoC Falsification Benchmark (8 assets x 3 sensors, 20 trials/regime) ==="];
Do[
  Module[{v0s = {}, v1s = {}, v3s = {}, relGaps = {}, ordGaps = {}, mcGaps = {}},
    Do[
      Module[{classes, totalMaxCost, B, v0, v1, v3},
        classes = Table[
          Switch[reg,
            "weakly_correlated",
              SortBy[Table[With[{c = RandomInteger[{500, 8000}]}, {c, Max[100, c + RandomInteger[{-400, 3500}]]}], {3}], First],
            "strongly_correlated",
              SortBy[Table[With[{c = RandomInteger[{1000, 9000}]}, {c, c + 1200}], {3}], First],
            "multi_tier_industrial",
              (* Realistic cheap sensor, mid assay, expensive full audit *)
              With[{base = RandomInteger[{1500, 4500}]},
                {{RandomInteger[{800, 2000}], Round[0.65 * base]},
                 {RandomInteger[{3500, 6500}], Round[1.25 * base]},
                 {RandomInteger[{9000, 15000}], Round[1.55 * base]}}
              ]
          ],
          {8}
        ];
        totalMaxCost = Total[Map[Max[#[[All, 1]]] &, classes]];
        B = Round[0.45 * totalMaxCost];
        v0 = greedyTop1[classes, B];
        v1 = solveExactTop1[classes, B];
        v3 = solveExactMCKP[classes, B];
        AppendTo[v0s, v0]; AppendTo[v1s, v1]; AppendTo[v3s, v3];
        If[v0 > 0, AppendTo[relGaps, (v3 - v0) / v0]];
        AppendTo[ordGaps, v1 - v0];
        AppendTo[mcGaps, v3 - v1];
      ],
      {20}
    ];
    Print[reg,
      " | mean V0=", Round[Mean[v0s]],
      " | mean V1=", Round[Mean[v1s]],
      " | mean V3=", Round[Mean[v3s]],
      " | median VoC rel=", ToString[Round[1000 * Median[relGaps]] / 10.0], "%",
      " | mean ord_gap(V1-V0)=$", Round[Mean[ordGaps]],
      " | mean multi_choice(V3-V1)=$", Round[Mean[mcGaps]]
    ];
  ],
  {reg, regimes}
];
