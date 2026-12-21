"""Turn a cfd_real.sh run into evidence and let the skill's gates decide.  cfd_judge.py <run dir>"""
import glob, json, math, os, subprocess, sys
import numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); S = R + "/skills/cfd-simulation-setup/scripts/"; os.chdir(sys.argv[1])
def sh(*a): return subprocess.run([sys.executable, *a], capture_output=True, text=True)
def js(n, *a):
    p = sh(*a); open(n, "w").write(p.stdout); return json.loads(p.stdout) if p.stdout.strip().startswith("{") else p.stderr
PP = "case/postProcessing/"; dat = lambda n: np.loadtxt(glob.glob(PP + n + "/0/*.dat")[0])
M, i, o, w, mn = dat("domainMass"), dat("inletFlux"), dat("outletFlux"), dat("wallFlux"), dat("fieldMin")
n = min(map(len, (M, i, o, w))); t = M[:n, 0]
# exact dt from the solver log: the .dat time column has 6 significant digits, which fakes a 1e-4 mass error
import re; ld = [float(x) for x in re.findall(r'deltaT = (\S+)', open('case/log.foamRun').read())]; dt = np.array(([ld[0]] + ld)[-n:])
with open("mass.csv", "w") as f:
    f.write("t,dt,M,Phi,segment,inflow,outflow\n")
    for k in range(n): f.write(f"{t[k]:.14g},{dt[k]:.14g},{M[k,1]:.14g},{i[k,1]+o[k,1]+w[k,1]:.14g},0,{abs(i[k,1]):.14g},{abs(o[k,1]):.14g}\n")
with open("minmax.dat", "w") as f:
    for r in mn: [f.write(f"{r[0]} {nm} {v}\n") for nm, v in zip("p T rho".split(), r[1:])]
last = sorted(glob.glob(PP + "frontLine/*/"), key=lambda d: float(d.split("/")[-2]))[-1]; g = glob.glob(last + "*")[0]
rows = [l.replace(",", " ").split() for l in open(g) if l.strip() and l.strip()[0].isdigit()]
with open("front.csv", "w") as f: f.write("x,p,rho,T\n"); [f.write(",".join(r[:4]) + "\n") for r in rows]
E = S + "evidence.py"
js("ev_log.json", E, "log", "case/log.foamRun"); js("ev_mesh.json", E, "mesh", "case/log.checkMesh"); js("ev_mm.json", E, "minmax", "minmax.dat"); js("ev_mass.json", E, "closure", "mass.csv"); js("ev_front.json", E, "front", "front.csv", "--step-x", "0.6")
h = json.loads(sh(S + "build_case.py", "recipe-hash", "--case", "case").stdout); b = json.load(open("build.json")) if open("build.json").read(1) == "{" else {}
sha = h.get("recipe_sha256") or h.get("sha256"); json.dump({"checks": {"recipe_hash_ok": sha == b.get("recipe_sha256"), "initial_state_ok": "uniform ( 3 0 0 )" in open("case/0/U").read().replace("(3 0 0)", "( 3 0 0 )"), "inflow_mach": 3.0, "horizon_reached": bool(t[-1] >= 4 - 1e-6), "wall_flux_rel": float(np.abs(w[:, 1]).max() / np.abs(i[:, 1]).max())}}, open("ev_x.json", "w"))
print(sh(E, "merge", "--family", "forward-step-2d", "--criteria", "transient_health", "--state", f"t={t[-1]},end_time=4,iteration=1,refinements=0,max_co=0.2", "--out", "evidence.json", "ev_log.json", "ev_mesh.json", "ev_mm.json", "ev_mass.json", "ev_front.json", "ev_x.json").stderr)
v = json.loads(sh(S + "validate.py", "verdict", "--evidence", "evidence.json").stdout); print(v["decision"], v["status"], v["checks_passed"], v["reasons"])
for k, r in v["results"].items(): print(f"  {r['status']:8s}{k} = {r['value']}")
print("front x:", json.load(open("ev_front.json"))["measurements"], "| steps", n)
ex = json.load(open("evidence.json")); ex["request_criteria"] = ["transient_health", "grid_sensitivity"]; json.dump(ex, open("ev2.json", "w")); v = json.loads(sh(S + "validate.py", "verdict", "--evidence", "ev2.json").stdout); print("asked about mesh dependence ->", v["decision"], v["reasons"])
