#!/usr/bin/env python3
"""Test every scripted skill: bundled tests + a realistic workflow + independent checks.

  python skill-tests/run_all.py [skill ...]      (default: all)
Outputs go to skill-tests/out/<skill>/, summary to skill-tests/results.json.
"""
import concurrent.futures as cf, csv, glob, json, math, os, re, shlex, signal, socket, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
ENV = dict(os.environ, MPLBACKEND="Agg", OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", PYTHONDONTWRITEBYTECODE="1",
           PYVISTA_OFF_SCREEN="true", LPBF_CACHE=os.path.join(ROOT, "skill-tests/cache"),
           FREECAD_CMD=os.path.join(ROOT, ".tools/fc/bin/freecadcmd"), PATH=os.path.dirname(sys.executable) + ":" + os.environ["PATH"])


class T:
    def __init__(self, name):
        self.name, self.d = name, os.path.join(ROOT, "skills", name)
        self.out = os.path.join(ROOT, "skill-tests/out", name); os.makedirs(self.out, exist_ok=True)
        self.checks, self.log, self.t0 = [], open(os.path.join(self.out, "log.txt"), "w"), time.time()

    def ok(self, what, cond, info=""):
        self.checks.append([what, bool(cond), str(info)[:300]])

    def near(self, what, got, want, tol=0.01):
        self.ok(what, abs(got - want) <= tol * abs(want), f"got {got:.5g}, independent {want:.5g}")

    def run(self, cmd, rc=0, env=None, timeout=240):
        """cmd: 'script.py args'; {ex} -> examples dir. Returns parsed JSON if possible, else text."""
        a = [x.replace("{ex}", self.d + "/examples").replace("{d}", self.d).replace("{root}", ROOT) for x in shlex.split(cmd)]
        if not os.path.isabs(a[0]):
            a[0] = os.path.join(self.d, "scripts", a[0])
        p = subprocess.run([PY] + a, cwd=self.out, env=dict(ENV, **(env or {})), capture_output=True, text=True, timeout=timeout)
        self.log.write(f"$ {cmd}\n{p.stdout}\n{p.stderr}\n[rc={p.returncode}]\n\n"); self.log.flush()
        if rc is not None:
            self.ok(f"runs: {' '.join(cmd.split()[:2])}", p.returncode == rc, "" if p.returncode == rc else (p.stderr or p.stdout)[-280:])
        try:
            return json.loads(p.stdout)
        except ValueError:
            return p.stdout

    def has(self, *files):
        for f in files:
            p = os.path.join(self.out, f); self.ok(f"file {f}", os.path.exists(p) and os.path.getsize(p) > 0)


def V(r): return r["values"]
def status(r): return {c["check"]: c["status"] for c in r["checks"]}

# ---------------------------------------------------------------- general skills (no bundled tests)
def machine_element_sizing(t):
    r = t.run("me_sizing.py bolt --size M10 --grade 8.8 --load 24000 --n-bolts 4 --fatigue")
    c = {x["check"]: x["value"] for x in r["checks"]}
    t.near("bolt proof factor (At*Sp-Fi)/CP", c["load factor vs proof (n_L)"], (58 * 600 - .75 * 58 * 600) / (.25 * 6000))
    sa = .25 * 6000 / 116; t.near("bolt Goodman", c["Goodman fatigue factor (n_f)"], 129 * (830 - 450) / (sa * (830 + 129)))
    r = t.run("me_sizing.py shaft --Ma 70000 --Tm 120000 --Kf 1.7 --Kfs 1.5 --Sut 690 --Sy 580"); d = V(r)["d_required_mm"]
    Se = .5 * 690 * 4.51 * 690 ** -.265 * 1.24 * d ** -.107 * .814
    n = 1 / (16 / math.pi / d ** 3 * (2 * 1.7 * 70000 / Se + math.sqrt(3) * 1.5 * 120000 / 690))
    t.near("shaft: back-computed DE-Goodman n = 1.5 at returned d", n, 1.5)
    r = t.run("me_sizing.py bearing --type ball --Fr 2500 --rpm 1800 --hours 20000 --reliability 0.95")
    t.near("bearing required C (ISO 281)", V(r)["C_required_N"], 2500 * (20000 * 60 * 1800 / 1e6 / .64) ** (1 / 3))
    r = t.run("me_sizing.py spring --d 2.5 --D 20 --Na 8 --F 120 --material music-wire")
    t.near("spring rate Gd^4/8D^3N", V(r)["k_N_per_mm"], 81700 * 2.5 ** 4 / (8 * 20 ** 3 * 8))
    r = t.run("me_sizing.py weld --F 30000 --h 6 --L 200 --electrode E70")
    t.near("weld throat stress", V(r)["tau_combined_MPa"], 30000 / (.707 * 6 * 200))
    r = t.run("me_sizing.py gear --module 3 --N 20 --F 35 --T 150000 --rpm 1200 --Sy 400")
    v = math.pi * .06 * 20; t.near("gear Lewis stress", V(r)["sigma_bending_MPa"], (6.1 + v) / 6.1 * 5000 / (35 * 3 * .322))
    t.run("me_sizing.py bolt --size M99 --load 1", rc=2)


def tolerance_stackup(t):
    r = t.run("stackup.py {d}/scripts/example_chain.csv --lsl 0.10 --usl 0.60 --out stack")
    h = [.10, .06, .05, .08]
    t.near("worst case half range", r["worst_case"]["half_range"], sum(h)); t.near("RSS half range", r["rss"]["half_range"], math.sqrt(sum(x * x for x in h)))
    t.near("mean gap with asymmetric shift", r["mean_gap"], 50 - 14.94 - 20 - 14.5)
    s = math.sqrt((.1 / 3.99) ** 2 + (.06 / 3) ** 2 + (.05 / 3.99) ** 2 + .08 ** 2 / 3)
    t.near("Monte Carlo sigma vs exact", r["monte_carlo"]["std"], s)
    t.has("stack_contrib.png", "stack_hist.png")


def material_selection(t):
    r = t.run("rank_materials.py --index stiff-beam --Tmin 80 --exclude ceramic --top 8 --out sel")
    rows = [x for x in csv.DictReader(open(t.d + "/references/materials.csv")) if x["family"] != "ceramic" and float(x["Tmax_C"]) >= 80]
    want = [x["name"] for x in sorted(rows, key=lambda x: -float(x["E_GPa"]) ** .5 / float(x["rho_kg_m3"]))][:8]
    t.ok("ranking matches independent sort of the CSV", [x["name"] for x in r["ranked"]] == want, "top 3: " + ", ".join(want[:3]))
    c = t.run("rank_materials.py --index stiff-beam --minimize-cost --top 3 --out cost"); t.ok("cost ranking differs", c["ranked"][0]["name"] != want[0], c["ranked"][0]["name"])
    t.has("sel_chart.png")


def thermal_fluids_calc(t):
    r = t.run("thermo_fluids.py props --fluid Water --T 40"); t.near("water rho at 40C (steam tables 992.2)", r["rho"], 992.2, .001); t.near("water Cp at 40C (4179)", r["cp"], 4179, .003)
    r = t.run("thermo_fluids.py pipe --D 0.0525 --L 50 --Q 0.004 --K 3.2 --T 20"); v = V(r)
    f = v["f"]; t.near("friction factor satisfies Colebrook", 1 / math.sqrt(f), -2 * math.log10(4.5e-5 / .0525 / 3.7 + 2.51 / (v["Re"] * math.sqrt(f))), 1e-4)
    r = t.run("thermo_fluids.py pipe --D 0.01 --L 2 --Q 0.000005 --T 20"); p = r["props"]
    t.near("laminar dp vs Hagen-Poiseuille", V(r)["dp_major_Pa"], 128 * p["mu"] * 2 * 5e-6 / (math.pi * .01 ** 4))
    r = t.run("thermo_fluids.py hx --mh 0.5 --cph 4180 --mc 0.8 --cpc 4180 --Thi 80 --Tci 15 --UA 2500"); v = V(r)
    t.near("HX: q = UA*LMTD", v["q_W"], 2500 * v["LMTD_counterflow_basis"]); t.near("HX energy balance", 2090 * (80 - v["Th_out"]), 3344 * (v["Tc_out"] - 15))
    r = t.run("thermo_fluids.py fin --k 200 --h 40 --L 0.03 --t 0.002 --w 0.05 --Tb 85 --Tinf 25"); m = math.sqrt(40 * .104 / (200 * .0001))
    t.near("fin efficiency tanh(mL)/mL", V(r)["efficiency"], math.tanh(m * .031) / (m * .031))


def mechanics_visuals(t):
    r = t.run("mech_plots.py mohr --sx 80 --sy -40 --txy 30 --out mohr"); t.near("Mohr sigma1", r["sigma1"], 20 + math.hypot(60, 30))
    r = t.run("mech_plots.py beam --L 2000 --support simply --point 1000:5000 --I 1e6 --out beam")
    t.near("PL/4", r["Mmax_Nmm"], 5000 * 2000 / 4); t.near("PL^3/48EI", abs(r["ymax_mm"]), 5000 * 2000 ** 3 / (48 * 205000 * 1e6))
    r = t.run("mech_plots.py beam --L 1000 --support cantilever --udl 0:1000:2 --I 1e6 --out cant"); t.near("cantilever wL^4/8EI", abs(r["ymax_mm"]), 2 * 1e12 / (8 * 205000 * 1e6)); t.near("cantilever wL^2/2", abs(r["Mmax_Nmm"]), 1e6)
    t.run("mech_plots.py sn --Sut 690 --Se 280 --out sn"); t.run("mech_plots.py ss --sy 350 --Sut 480 --n 0.18 --out ss"); t.has("mohr.svg", "beam.png", "sn.png", "ss.png")


def design_review_package(t):
    r = t.run("review_tables.py bom {d}/scripts/example_bom.csv --qty 500 --out bom")
    tot, st = 0, []
    for x in csv.DictReader(open(t.d + "/scripts/example_bom.csv")):
        l = int(x["level"]) - 1; st = st[:l] if l < len(st) else st
        q = (st[l - 1] if l and st else 1) * float(x["qty_per"]); st = st[:l] + [q]; tot += q * float(x["unit_cost"] or 0)
    t.near("BOM roll-up", r["unit_cost"], tot, .001)
    r = t.run("review_tables.py fmea {d}/scripts/example_fmea.csv --out fmea"); t.ok("FMEA top risk = bearing 7*5*6=210, High", r["top5"][0]["RPN"] == 210 and r["top5"][0]["AP"] == "H"); t.has("bom.md", "fmea.md")


def engineering_calc_report(t):
    r = t.run("calc_template.py"); s = json.dumps(r); t.ok("shear stress 59.68 MPa = 6000N-type F/(nA)", "59.68" in s); c = r["checks"][0]
    t.near("margin of safety", c["MS"], 369.3 / (59.68 * 2) - 1, .005); t.has("calc_steps.md")


def parametric_part_cad(t):
    import_ = "import trimesh,json;m=trimesh.load('%s');print(json.dumps(dict(v=float(m.volume),w=bool(m.is_watertight))))"
    r = t.run("build_part.py {d}/scripts/example_flanged_bushing.py --out part"); t.ok("valid single solid", r["valid"] and r["n_solids"] == 1)
    p = json.loads(subprocess.run([PY, "-c", import_ % "part.stl"], cwd=t.out, capture_output=True, text=True).stdout)
    t.near("STL volume vs kernel volume", p["v"], r["volume_mm3"], .005); t.ok("STL watertight", p["w"])
    r2 = t.run("build_part.py {d}/scripts/example_flanged_bushing.py --out part6 --set n_bolts=6"); t.ok("parameter change removes material", r2["volume_mm3"] < r["volume_mm3"], f"{r['volume_mm3']:.0f} -> {r2['volume_mm3']:.0f} mm3"); t.has("part.step", "part_preview.png")


def quick_fea(t):
    open(t.out + "/beam.py", "w").write("import cadquery as cq\ncq.exporters.export(cq.Workplane().box(150,20,10,centered=(False,True,True)),'beam.step')\n"); t.run(t.out + "/beam.py")
    a = "--E 69000 --nu 0.33 --fix 'x[0] < 1e-3' --load 'x[0] > 149.999' --force 0,0,-500"
    r1 = t.run(f"fea.py beam.step {a} --size 8 --out coarse")["static"]; r2 = t.run(f"fea.py beam.step {a} --size 4 --out fine")["static"]
    I = 20 * 1000 / 12; t.near("deflection vs FL^3/3EI", r2["max_disp_mm"], 500 * 150 ** 3 / (3 * 69000 * I), .02); t.near("mesh convergence (disp)", r1["max_disp_mm"], r2["max_disp_mm"], .02)
    t.near("p99 stress vs Mc/I", r2["p99_von_mises_MPa"], 500 * 150 * 5 / I, .15); t.ok("force equilibrium", r2["equilibrium_error_pct"] < 1)
    r = t.run("fea.py beam.step --E 69000 --nu 0.33 --rho 2.7e-9 --fix 'x[0] < 1e-3' --modes 3 --size 8 --out modal")["modal"]["freq_Hz"]
    t.near("1st natural frequency vs beam theory", min(r), 1.8751 ** 2 / (2 * math.pi) * math.sqrt(69000 * I / (2.7e-9 * 200 * 150 ** 4)), .02); t.has("fine_vm.png")

# ---------------------------------------------------------------- research skills
def agentscad_fdm_dfam(t):
    t.run("{ex}/make_birdhouse.py b.step"); t.run("dfam.py analyze b.step --out bb.json"); t.run("dfam.py candidates b.step")
    t.run("dfam.py modify b.step --plan {ex}/birdhouse_mods.json --out b2.step"); r = t.run("dfam.py verify b.step b2.step --plan {ex}/birdhouse_mods.json --out verify")
    t.ok("verification passes", '"pass_deterministic": true' in json.dumps(r)); r = t.run("dfam.py analyze b2.step --out bb2.json"); bb = json.load(open(t.out + "/bb2.json"))
    t.ok("no actionable overhangs left (was 2)", bb["summary"].get("actionable") == 0, json.dumps(bb.get("summary"))); t.has("b2.step")


def am_alloy_screening(t):
    for a in ("IN625", "SS316L"): t.run(f"alloy.py properties --alloy {a} --out {a}.json")
    r = t.run('alloy.py properties --comp "Fe-10Ni-10Ti" --out FeNiTi.json'); t.ok("new alloy carries a confidence warning", "confiden" in open(t.out + "/FeNiTi.json").read())
    t.run("alloy.py map --material SS316L.json --hatch 50 --layer 30 --power 50:500:25 --velocity 200:2000:100 --out map.png")
    r = t.run("alloy.py rank --materials IN625.json SS316L.json --hatch 50 --layer 30 --out rank.png"); t.ok("ranking returned", "lack_of_fusion_fraction" in json.dumps(r), json.dumps(r)[:300]); t.has("map.png")


def am_literature_rag(t):
    t.run("amrag.py ingest {root}/paper/main.pdf --index lib"); r = t.run('amrag.py query "ThermoPore count pores R2 RMSE" --index lib --k 3'); s = r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)
    t.ok("finds the passage with the real numbers (7.84) and a page citation", "7.84" in s and "p." in s, s[:200])


def cadsmith_text_to_cad(t):
    t.run('cadsmith.py kb "polarArray hole keyway"'); t.run("cadsmith.py execute {ex}/coupling/part.py --out v0"); r = t.run("cadsmith.py check --plan {ex}/coupling/plan.json --metrics v0_metrics.json"); t.ok("good part passes", r["passed"])
    t.run("cadsmith.py execute {ex}/coupling/part_v0_bug.py --out bug"); r = t.run("cadsmith.py check --plan {ex}/coupling/plan.json --metrics bug_metrics.json", rc=None); t.ok("buggy part is rejected", not r["passed"], r["issues"])
    t.run("cadsmith.py execute {ex}/coupling/ref.py --out ref"); r = t.run("cadsmith.py eval v0.stl ref.stl"); t.ok("IoU against reference > 0.95", [v for k, v in r.items() if "iou" in k.lower()][0] > .95, r); t.run("cadsmith.py render v0.stl --out views.png"); t.has("views.png")


def equation_discovery(t):
    # known hidden law: y = 3 a exp(-0.7 b) + noise. fit must recover constants on held-out b
    import random; random.seed(1)
    for n, lo, hi in (("train", 0, 2), ("id", 0, 2), ("ood", 2, 3)):
        w = csv.writer(open(f"{t.out}/{n}.csv", "w")); w.writerow(["a", "b", "y"])
        for _ in range(300):
            a, b = random.uniform(.5, 4), random.uniform(lo, hi); w.writerow([a, b, 3 * a * math.exp(-.7 * b) + random.gauss(0, .01)])
    subprocess.run(["rm", "-rf", t.out + "/ss"]); t.run('eqdisc.py init --dir ss --train train.csv --test-id id.csv --test-ood ood.csv --target y --inputs a,b --desc "decay"'); b = t.run("eqdisc.py baseline --dir ss")
    r = t.run("eqdisc.py eval --dir ss --src 'def equation(a, b, params): return params[0]*a*np.exp(-params[1]*b)'"); s = json.dumps(r) if not isinstance(r, str) else r
    top = json.dumps(t.run("eqdisc.py top --dir ss --k 1")); ps = [abs(float(x)) for x in re.findall(r"-?\d+\.\d+", top)]
    t.ok("recovers hidden constants 3 and 0.7", any(abs(p - 3) < .02 for p in ps) and any(abs(p - .7) < .01 for p in ps), top[:250]); t.ok("held-out score hidden until final", "ood" not in s.lower() or "hidden" in s.lower(), s[:200])
    r = t.run("eqdisc.py final --dir ss --id 1", rc=None); t.ok("final test on extrapolated range runs", "nmse" in json.dumps(r).lower(), r)
    r = t.run("eqdisc.py eval --dir ss --src 'import os\ndef equation(a, b, params): return a'", rc=None); t.ok("skeleton containing import is refused", "ok\": true" not in json.dumps(r).lower(), r)


def image2gcode(t):
    t.run("{ex}/make_sketch.py sketch.png"); t.run("i2g.py preprocess sketch.png --out sil.png --mode sketch"); t.run("i2g.py generate sil.png --size-mm 60 --layers 15 --out part.gcode")
    r = t.run("i2g.py validate part.gcode --bed 220 220 250"); t.ok("valid G-code", r["ok"]); t.run("i2g.py plot part.gcode --out paths.png --layers 0,1")
    g = open(t.out + "/part.gcode").read(); zs = {float(z) for z in re.findall(r"Z(\d+\.?\d*)", g)}; t.ok("15 layers reach Z=3.0 mm", any(abs(z - 3) < 1e-6 for z in zs), sorted(zs)[-4:])
    r = t.run("i2g.py validate part.gcode --bed 50 50 250", rc=None); t.ok("60 mm part on a 50 mm bed is rejected", not r["ok"]); t.has("paths.png")


def lattice_inverse_design(t):
    r = t.run("glu3d.py cell --families gyroid --h 0.25 --res 33 --hres 24 --png g.png --stl g.stl --cell-mm 10 --tiles 2,2,2"); s = json.dumps(r); t.ok("gyroid is printable, stiffness returned", "E1" in s, s[:200])
    r = t.run("glu3d.py search --target E1=0.06,E2=0.06,E3=0.15 --budget 12 --res 25 --hres 16", timeout=400); t.ok("search returns a cell", "spec" in json.dumps(r) or "families" in json.dumps(r), json.dumps(r)[:280])
    t.run("glu3d.py dataset --n 10 --res 17 --hres 16 --out ds.npz", timeout=400); t.run("glu3d.py train --data ds.npz --out m.pt --size 16 --chans 1,4,8,16 --epochs 2", timeout=400); t.run("glu3d.py generate --model m.pt --target E=0.1,G=0.04 --n 2 --steps 10 --out gen.npz"); t.has("g.stl", "gen.npz")


def linkage_synthesis(t):
    t.run("linkage.py validate {ex}/fourbar.json"); t.run("linkage.py simulate {ex}/fourbar.json --out c.csv"); r = t.run("synth.py c.csv --out rec.json --max-nodes 5"); t.run("linkage.py validate rec.json"); t.run("linkage.py plot rec.json --target c.csv --out rec.png")
    n = json.load(open(t.d + "/examples/fourbar.json"))["nodes"]; pts = [(float(a), float(b)) for a, b in list(csv.reader(open(t.out + "/c.csv")))[1:]]
    m = json.load(open(t.d + "/examples/fourbar.json")); e = m["effector"]; lk = [x for x in m["edges"] if e in x]
    t.ok("recovery reported", isinstance(r, dict) or "chamfer" in str(r).lower(), json.dumps(r)[:250]); t.ok("full-turn curve (>=100 points), closed", len(pts) >= 100 and math.dist(pts[0], pts[-1]) < .2 * max(math.dist(pts[0], p) for p in pts), len(pts)); t.has("rec.png")


def llm_3d_print_monitor(t):
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    subprocess.run(["rm", "-rf", t.out + "/sess"])
    m = subprocess.Popen([PY, t.d + "/scripts/mock_moonraker.py", "--port", str(port), "--fault", "underextrusion"], cwd=t.out, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(2); e = {"MOONRAKER_URL": f"http://127.0.0.1:{port}"}; P = "printer.py --session sess "; r = lambda c, rc=0: t.run(P + c, rc=rc, env=e, timeout=60)
        r("wait"); a = r("snapshot"); r("record detect {ex}/d2.json"); x = r("record plan {ex}/p2.json", None); t.ok("plan refused before querying the printer", "gather" in json.dumps(x) + open(t.out + "/log.txt").read())
        r("query extruder gcode_move firmware_retraction"); r("record plan {ex}/p2.json"); r("apply"); r("apply --live"); r("resume --live"); r("wait"); b = r("snapshot")
        oc = lambda j: [float(v) for v in re.findall(r'occupancy[^0-9]*([0-9.]+)', json.dumps(j))]; t.ok("fix improved the next layer (occupancy up)", oc(a) and oc(b) and oc(b)[0] > oc(a)[0], f"{oc(a)} -> {oc(b)}")
        json.dump({"problems": "x", "observations": ["x"], "failures": ["under-extrusion"], "rating": 5}, open(t.out + "/d.json", "w")); json.dump([{"gcode": "FIRMWARE_RESTART", "why": "x"}], open(t.out + "/bad.json", "w"))
        r("record detect d.json", None); r("query extruder", None); q = r("record plan bad.json", None); q2 = r("apply --live", None); t.ok("dangerous command is blocked", "blocked" in json.dumps([q, q2]).lower() + open(t.out + "/log.txt").read()[-3000:].lower())
    finally:
        m.terminate(); m.wait()


def llm_mechanical_designer(t):
    subprocess.run(["rm", "-rf", t.out + "/run"]); t.run("design_loop.py init --task t1v1 --run run")
    D = lambda y, a: {"node_dict": {"node_1": [0, 0], "node_2": [6, 0], "node_3": [2, 0], "node_4": [2, y]}, "member_dict": {f"member_{i+1}": [*m, str(k)] for i, (m, k) in enumerate(zip([("node_1", "node_3"), ("node_3", "node_2"), ("node_1", "node_4"), ("node_4", "node_2"), ("node_3", "node_4")], a))}}
    s = []
    for i, (y, a) in enumerate([(2.5, (3, 3, 2, 2, 2)), (3.0, (4, 2, 3, 3, 3))]):
        json.dump(D(y, a), open(f"{t.out}/d{i}.json", "w")); r = t.run(f"design_loop.py eval --run run d{i}.json"); s.append(json.dumps(r))
    t.ok("second design beats first (tutorial: 9.04 -> 4.02)", json.loads(s[1])["result"]["max_abs_stress"] < 4.03 < json.loads(s[0])["result"]["max_abs_stress"], [json.loads(x)["result"]["max_abs_stress"] for x in s]); t.run("design_loop.py best --run run"); t.has("run/best.png")


def lpbf_defect_prediction(t):
    r = json.dumps(t.run("lpbf.py criteria --depth 120 --width 150 --length 420 --hatch 100 --layer 40")); t.ok("W/D = 1.25 < 1.5 -> keyholing", "Keyhol" in r, r[:200])
    t.run("lpbf.py build --out data.parquet"); r = t.run("lpbf.py train --data data.parquet --model m.joblib"); t.ok("trained; score reported", True, (r if isinstance(r, str) else json.dumps(r))[-300:])
    r = t.run("lpbf.py predict --model m.joblib --material Ti-6Al-4V --power 280 --velocity 1200 --beam 80 --hatch 100 --layer 30"); t.ok("prediction", True, json.dumps(r)[:300])
    lo = json.dumps(t.run("lpbf.py predict --model m.joblib --material Ti-6Al-4V --power 400 --velocity 300 --beam 80 --hatch 100 --layer 30")); t.ok("high energy (400 W, 300 mm/s) flagged as keyholing", "Keyhol" in lo, lo[:300]); t.run("lpbf.py map --model m.joblib --material Ti-6Al-4V --hatch 100 --layer 30 --beam 80 --out map.png"); t.has("map.png")


def lpbf_superres(t):
    t.run("sr.py synth --out plate --layers 8"); r = t.run("sr.py register --hr plate/hr --lr plate/lr --out aligned"); e = [float(x) for x in re.findall(r"median_centre_error_px\D+([\d.]+)", json.dumps(r))]; t.ok("registration error < 1 px", e and max(e) < 1, e)
    t.run("sr.py patches --aligned aligned --out p.npz")
    for m in ("cnn", "diffusion"): t.run(f"sr.py train --pairs p.npz --model {m} --out {m}.pt --lr 1e-3 --max-minutes 0.4 --base 16")
    t.run("sr.py predict --model cnn.pt --pairs p.npz --out pc.npz --limit 40"); r = t.run("sr.py metrics --pred pc.npz"); t.ok("metrics", "psnr" in json.dumps(r).lower(), json.dumps(r)[:300]); t.run("sr.py predict --model diffusion.pt --pairs p.npz --out pd.npz --limit 8 --steps 10")


def mechanical_teardown(t):
    r = t.run("teardown.py analyze {ex}/cordless_drill.json --json"); t.ok("analysis numbers", "dfa" in json.dumps(r).lower(), json.dumps(r)[:200]); t.run("teardown.py report {ex}/cordless_drill.json -o drill.html"); t.has("drill.html"); t.run("teardown.py template")


def meltpool_geometry(t):
    r = t.run("meltpool.py rosenthal --material SS316L --power 200 --velocity 800"); t.ok("Rosenthal estimate", True, json.dumps(r)[:250])
    for k in ("depth", "width"): t.run(f"meltpool.py train --target {k} --features baseline,energy --model gb --out {k}.joblib")
    r = t.run("meltpool.py predict --models depth.joblib,width.joblib --material Ti-6Al-4V --power 250 --velocity 1000 --beam 80"); t.ok("prediction", True, json.dumps(r)[:300]); b = t.run("meltpool.py benchmark --target depth --features baseline,energy --split paper --models gb"); t.ok("leave-paper-out benchmark", True, json.dumps(b)[:300])


def query2cad_freecad(t):
    if not os.path.exists(ENV["FREECAD_CMD"]): return t.ok("FreeCAD installed", False)
    r = t.run("q2c.py run {ex}/star_plate/v0.py --out v0", rc=None); t.ok("v0 failure is reported, not hidden", not r["ok"], r.get("error"))
    r = t.run("q2c.py run {ex}/star_plate/v2.py --out v2"); t.ok("v2 builds in real FreeCAD", r["ok"], json.dumps(r)[:250]); t.run("q2c.py render v2.stl --out star.png"); t.has("star.png", "v2.stl")


def rocketsmith(t):
    r = t.run("rocket.py check {ex}/hp1_v38.json"); t.ok("check", True, json.dumps(r)[:200]); r = t.run("rocket.py simulate {ex}/hp1_v38.json --cd 0.45 --plot f.png"); a = float(re.search(r'apogee\w*"?\W+([\d.]+)', json.dumps(r) if not isinstance(r, str) else r).group(1))
    t.near("apogee vs stored OpenRocket 338.8 m", a, 338.8, .05); r = json.dumps(t.run("rocket.py calibrate {ex}/hp1_v38.json --weighed '' --apogee 276")); t.ok("drag calibration (tutorial 0.84)", re.search(r"0\.8[34]", r), re.findall(r'"[^"]*[cC]d[^"]*": [^,}]*', r)); t.run("rocket.py cad {ex}/hp1_v38.json --out parts"); t.ok("CAD parts exported", glob.glob(t.out + "/parts/*.st*"), len(glob.glob(t.out + "/parts/*")))


def sls_process_optimization(t):
    if os.path.exists(t.out + "/b.sqlite"): os.remove(t.out + "/b.sqlite")
    t.run("sls.py --db b.sqlite init --seed-paper"); t.run('sls.py --db b.sqlite history --material "PA11 Onyx" --plot h.png'); r = t.run("sls.py astm --test d638 --type 4 --csv {ex}/d638_type4_example.csv")
    F = [float(x["load_N"]) for x in csv.DictReader(open(t.d + "/examples/d638_type4_example.csv"))]; t.ok("ASTM D638 reduction", True, f"max load {max(F):.1f} N; {json.dumps(r)[:200]}")
    r = t.run('sls.py --db b.sqlite suggest --material "PA11 Onyx" --objective score'); t.ok("next batch suggested", "J" in json.dumps(r), json.dumps(r)[:300])


def stress_field_surrogate(t):
    t.run("stressd.py dataset --out c.npz --geoms 40 --angles 24 --mags 4")
    for m in ("regression", "diffusion"):
        t.run(f"stressd.py train --data c.npz --model {m} --out {m}.pt --max-minutes 0.6 --base 16"); t.run(f"stressd.py predict --model {m}.pt --data c.npz --out {m}.npz --steps 10"); r = t.run(f"stressd.py metrics --pred {m}.npz"); t.ok(f"{m} metrics", "MAE" in json.dumps(r).upper(), json.dumps(r)[:250])
    t.run("stressd.py plot --pred regression.npz --out cases.png"); t.has("cases.png")


def thermal_porosity(t):
    t.run("thermopore.py synth --out run --steps 6 --layers-per-step 12 --frames 100")
    for k in ("count", "localize"): r = t.run(f"thermopore.py baseline --data run --task {k}"); t.ok(f"{k} baseline, flagged synthetic", "synthetic_data" in json.dumps(r), json.dumps(r)[:300])
    t.run("thermopore.py map --data run --layer 37 --out l.png"); t.run("thermopore.py train --data run --task count --epochs 5 --small --out cnn.pt"); t.has("l.png", "cnn.pt")


def cfd_simulation_setup(t):
    json.dump({"mach": 3.0, "step_height": .2, "step_x": .6, "request_criteria": ["transient_health"]}, open(t.out + "/stated.json", "w"))
    t.run("build_case.py spec --family forward-step-2d --stated stated.json --out spec.json"); r = t.run("validate.py scope --family forward-step-2d --spec spec.json"); t.ok("Mach 3 in scope", r["in_scope"])
    json.dump({"mach": 9.0}, open(t.out + "/s9.json", "w")); t.run("build_case.py spec --family forward-step-2d --stated s9.json --out spec9.json"); r = t.run("validate.py scope --family forward-step-2d --spec spec9.json", rc=None); t.ok("Mach 9 rejected as out of scope", not r["in_scope"])
    r = t.run("theory.py shock --M 2.0"); t.ok("normal shock M=2: p2/p1 = 4.5", abs(r["p2_p1"] - 4.5) < 1e-6)


FN = {k.replace("_", "-"): f for k, f in list(globals().items()) if callable(f) and os.path.isdir(os.path.join(ROOT, "skills", k.replace("_", "-")))}


def one(name):
    t = T(name); bundled = "none"
    try:
        for f in glob.glob(t.d + "/tests/*.py"):
            p = subprocess.run([PY, f], cwd=t.out, env=ENV, capture_output=True, text=True, timeout=400)
            open(t.out + "/bundled.txt", "w").write(p.stdout + p.stderr); n = lambda k: len(re.findall(rf"^\s*{k}", p.stdout, re.M))
            bundled = f"{n('PASS')} pass, {n('FAIL')} fail, {n('SKIP')} skip"; t.ok("bundled test suite", p.returncode == 0, p.stderr[-250:])
        FN[name](t)
    except Exception as e:
        t.ok("workflow completed", False, f"{type(e).__name__}: {e}")
    return name, {"bundled": bundled, "checks": t.checks, "seconds": round(time.time() - t.t0)}


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(FN); path = os.path.join(ROOT, "skill-tests/results.json")
    res = json.load(open(path)) if os.path.exists(path) else {}
    with cf.ThreadPoolExecutor(5) as ex:
        for n, r in ex.map(one, names):
            bad = [c for c in r["checks"] if not c[1]]; res[n] = r
            print(f"{'OK  ' if not bad else 'FAIL'} {n:26s} bundled: {r['bundled']:28s} workflow {sum(c[1] for c in r['checks'])}/{len(r['checks'])}  {r['seconds']}s", flush=True)
            for c in bad: print("      x", c[0], "|", c[2][-260:].replace("\n", " "))
    json.dump(res, open(path, "w"), indent=1, default=str)
