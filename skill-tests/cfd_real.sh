#!/bin/bash
# Real OpenFOAM 14 solve through the skill's gates: Mach-3 forward step. Usage: cfd_real.sh [dx]
set -e
R=$(cd "$(dirname "$0")/.." && pwd); W=$R/skill-tests/out/cfd-real-${1:-0.0125}; S=$R/skills/cfd-simulation-setup/scripts; PY=${PYTHON:-python3}; DX=${1:-0.0125}
rm -rf "$W"; mkdir -p "$W"; cd "$W"
of(){ docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp -v "$W":/w -w /w microfluidica/openfoam:14 bash -lc "$1"; }
of 'cp -r $FOAM_TUTORIALS/shockFluid/forwardStep template'
echo "{\"mach\":3.0,\"step_height\":0.2,\"step_x\":0.6,\"dx\":$DX,\"request_criteria\":[\"transient_health\"]}" > stated.json
$PY $S/build_case.py spec --family forward-step-2d --stated stated.json --out spec.json > /dev/null
$PY $S/validate.py scope --family forward-step-2d --spec spec.json | grep in_scope
$PY $S/build_case.py forward-step --spec spec.json --case case --template template | tee build.json | grep -E 'cells|missing|recipe_sha'
cat >> case/system/controlDict <<'F'
functions
{
    fieldMin { type volFieldValue; cellZone all; libs ("libfieldFunctionObjects.so"); fields (p T rho); operation min; writeControl timeStep; writeInterval 20; writeFields false; }
    domainMass { type volFieldValue; cellZone all; libs ("libfieldFunctionObjects.so"); fields (rho); operation volIntegrate; writeControl timeStep; writeInterval 1; writeFields false; }
    inletFlux { type surfaceFieldValue; libs ("libfieldFunctionObjects.so"); select patch; patch inlet; fields (phi); operation sum; writeControl timeStep; writeInterval 1; writeFields false; }
    outletFlux { $inletFlux; patch outlet; }
    wallFlux { $inletFlux; patch obstacle; }
    #includeFunc graphUniform(funcName=frontLine, start=(0 0.1 0), end=(0.6 0.1 0), nPoints=480, fields=(p rho T))
}
F
sed -i 's/^writePrecision.*/writePrecision 14;/' case/system/controlDict
time of 'cd case && ./Allrun.agent' || { tail -25 case/log.*; exit 1; }
tail -3 case/log.foamRun; find case/postProcessing -type f | sort | sed -n '1,8p;$p'
