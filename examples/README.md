# Worked examples

Each example gives the request, the command, the real result and an independent check. Run commands from the repo's main folder.

## 1. Shaft size

**Ask:** *"Size a machined steel shaft for 70 N·m alternating bending and 120 N·m steady torque. Sut 690 MPa, Sy 580 MPa, Kf 1.7, Kfs 1.5, safety factor 1.5."*

```bash
python skills/machine-element-sizing/scripts/me_sizing.py shaft --Ma 70000 --Tm 120000 --Kf 1.7 --Kfs 1.5 --Sut 690 --Sy 580
```

**Result:** required diameter 23.28 mm. Choose 25 mm.

**Check:** putting 25 mm back into the fatigue formula gives a safety factor of 1.85, above the 1.5 target. The script's own first-cycle yield check also passes.

**Common mistake:** using radius instead of diameter in 16T/πd³ gives 313 MPa instead of 39 MPa, which is 8 times too high.

## 2. Will the gap stay within limits?

**Ask:** *"Check this bearing, spacer and hub stack. The gap must be 0.10 to 0.60 mm."*

```bash
python skills/tolerance-stackup/scripts/stackup.py skills/tolerance-stackup/scripts/example_chain.csv --lsl 0.10 --usl 0.60 --out stack
```

| Method | Smallest gap | Largest gap |
|---|---|---|
| Worst case | 0.27 mm | 0.85 mm |
| RSS (statistical) | 0.41 mm | 0.71 mm |

**Result:** the design fails. About 26% of simulated assemblies fall outside the limits.

**Check:** the average gap is 50 − 14.94 − 20 − 14.5 = 0.56 mm, almost at the upper limit of 0.60. So **move the nominal gap towards the middle first**. Tightening tolerances alone is the expensive fix.

## 3. Cantilever beam FEA

**Ask:** *"An aluminium bar 150 × 20 × 10 mm is fixed at one end with 500 N at the tip. Find the deflection and stress."*

Save this as `make_beam.py` and run it to create `beam.step`:
```python
import cadquery as cq
cq.exporters.export(cq.Workplane().box(150, 20, 10, centered=(False, True, True)), "beam.step")
```
```bash
python make_beam.py
python skills/quick-fea/scripts/fea.py beam.step --E 69000 --nu 0.33 --fix "x[0] < 1e-3" --load "x[0] > 149.999" --force 0,0,-500 --size 4 --out beam
```

| | FEA | Hand calculation |
|---|---|---|
| Tip deflection | 4.85 mm | FL³/3EI = 4.89 mm |
| Bending stress | 208 MPa (99th percentile), 226 MPa (peak) | Mc/I = 225 MPa |

**Check:** deflection agrees within 1%. The peak is at the fixed end, where a sharp boundary can raise the stress artificially, so compare it with the hand calculation instead of trusting it alone.

---
Copyright (c) 2026 Deepak Bhole. Text licensed under [CC BY-NC 4.0](../LICENSE-CC-BY-NC-4.0.txt); code snippets under [MIT](../LICENSE).
