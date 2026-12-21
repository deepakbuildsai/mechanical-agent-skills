<img src="assets/banner.svg" alt="AI Agents for Mechanical Engineers: use them, build them, prove them right" width="100%">

# AI Agents for Mechanical Engineers

![Code: MIT](https://img.shields.io/badge/code-MIT-1f6feb) ![Lessons: CC BY-NC 4.0](https://img.shields.io/badge/lessons-CC%20BY--NC%204.0-e8a33d) ![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab) ![18 skills](https://img.shields.io/badge/skills-18-2da44e)

**A chatbot tells you an answer. An agent does the work, and a good agent also shows you the check.**

This is an open library of 18 **AI agent skills** for mechanical engineering. They let an agent size shafts, run FEA, check tolerances and more, using scripts you can open, run and test yourself. It is for mechanical engineering students and working engineers, and is made for any AI agent that can read files and run commands.

[Quick start](#quick-start) · [Skills](#skills) · [Worked examples](examples/) · [Learning path](lessons/) · [Contribute](#contributing) · [Course](#learn-with-the-course)

## Would you trust this shaft?

A machined steel shaft carries 70 N·m of alternating bending and 120 N·m of steady torque. The target safety factor is 1.5.

| Step | Result |
|---|---|
| The skill calculates the minimum diameter | 23.28 mm |
| Round up to a practical size | 25 mm |
| A separate calculation checks fatigue at 25 mm | Safety factor 1.85 ✓ |
| Change one assumption: a sharp shoulder instead of a rounded one | 27.08 mm needed, so **25 mm is no longer enough** |

The arithmetic was right both times. The assumption changed the answer. That is why the skills here report their inputs and checks along with the result.

<sub>Sut 690 MPa, Sy 580 MPa, DE-Goodman, 99% reliability. Rounded shoulder: Kf 1.7, Kfs 1.5. Sharp shoulder: Kf 2.7, Kfs 2.2.</sub>

## What the skills produce

| Build a part | Check its stress | Test the tolerances |
|:---:|:---:|:---:|
| <img src="assets/example-cad.png" alt="CAD model of a flanged coupling with bolt holes and a keyway" width="260"> | <img src="assets/example-fea.png" alt="Stress plot of a cantilever beam, highest at the fixed end" width="260"> | <img src="assets/example-tolerance.png" alt="Histogram of an assembly gap, with part of it beyond the upper limit" width="260"> |
| `cadsmith-text-to-cad` | `quick-fea` | `tolerance-stackup` |
| A flanged part, measured against its specification | FEA deflection within 1% of the hand calculation | About 26% of simulated assemblies miss the limit |

These images come from running the skills in this repo. The FEA and tolerance cases are explained step by step in [examples/](examples/).

## How it works

A skill is a folder with instructions (`SKILL.md`) and, in most cases, scripts. The numbers come from code you can test instead of the AI's memory.

```mermaid
flowchart LR
    A["You ask in<br/>plain English"] --> B["Agent picks a skill<br/>and reads SKILL.md"]
    B --> C["Script does<br/>the calculation"]
    C --> D["Agent reports the result,<br/>assumptions and checks"]
    D --> E["You review<br/>and decide"]
```

## Quick start

You need Python 3.12. From the repo's main folder:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**1. Try a skill without AI.** This sizes the shaft above:
```bash
python skills/machine-element-sizing/scripts/me_sizing.py shaft --Ma 70000 --Tm 120000 --Kf 1.7 --Kfs 1.5 --Sut 690 --Sy 580
```

**2. Use the skills with an AI agent.** Copy the folders in `skills/` to the place where your agent loads skills from (see your agent's documentation), and start the agent in this folder with the environment active. If your agent has no skills feature, ask it to read the skill's `SKILL.md` first.

**3. Ask in plain English:**
> Size a machined steel shaft for 120 N·m steady torque and 70 N·m alternating bending, safety factor 1.5. Sut is 690 MPa and Sy is 580 MPa. List your assumptions.

Your agent needs to be able to read files and run commands. If a skill does not work with your agent, please [open an issue](https://github.com/deepakbuildsai/mechanical-agent-skills/issues/new/choose).

## Skills

**Beginner: everyday calculations**

| Skill | What to ask for |
|---|---|
| [machine-element-sizing](skills/machine-element-sizing) | Size a bolt, shaft, bearing, spring, weld or gear |
| [material-selection](skills/material-selection) | Choose a material for a light, stiff or cheap part |
| [thermal-fluids-calc](skills/thermal-fluids-calc) | Pressure drop, heat exchangers, fins |
| [tolerance-stackup](skills/tolerance-stackup) | Check whether a gap stays within limits |
| [engineering-calc-report](skills/engineering-calc-report) | Turn calculations into a checkable report |

**Intermediate: design and review**

| Skill | What to ask for |
|---|---|
| [parametric-part-cad](skills/parametric-part-cad) | Create a part and export STEP/STL |
| [quick-fea](skills/quick-fea) | Stress, deflection and natural frequency of a part |
| [drawing-gdt-review](skills/drawing-gdt-review) | Review a drawing for missing or wrong tolerances |
| [dfm-review](skills/dfm-review) | Check whether a part can be made cheaply |
| [design-review-package](skills/design-review-package) | FMEA, BOM cost and review checklist |
| [mechanical-teardown](skills/mechanical-teardown) | Work out how a product is made and what it costs |

**Advanced: agent workflows**

| Skill | What to ask for |
|---|---|
| [cadsmith-text-to-cad](skills/cadsmith-text-to-cad) | Build a part from text and verify its dimensions |
| [cfd-simulation-setup](skills/cfd-simulation-setup) | Set up and judge an OpenFOAM simulation |
| [llm-3d-print-monitor](skills/llm-3d-print-monitor) | Watch a 3D print and make limited corrections |

**Extras: CAD and design**

| Skill | What to ask for |
|---|---|
| [sketch-to-cad](skills/sketch-to-cad) | Rebuild a part as dimensioned CAD from a sketch or photo |
| [agentscad-fdm-dfam](skills/agentscad-fdm-dfam) | Change a STEP part so it prints on an FDM printer without supports |
| [llm-mechanical-designer](skills/llm-mechanical-designer) | Let the AI propose truss designs while FEA scores each one |
| [mechanics-visuals](skills/mechanics-visuals) | Draw Mohr's circle, beam diagrams, S-N and stress-strain curves |

<details>
<summary><b>Planned skills</b> (not built yet)</summary>

- `independent-checker`: redo key results by a second method and test unseen load cases
- `excel-calc-review`: find unit errors and broken formulas in calculation sheets
- `engineering-doc-search`: page-cited answers from your own standards and datasheets
- `failure-investigation`: 5-Whys, fishbone and 8D report
- `revision-compare`: compare CAD, BOM and drawing revisions
- `test-data-doe`: test plans, statistics and pass/fail reports

</details>

## Contributing

New skills, fixes and wrong-result reports are welcome. Every skill here must show how its answer was checked. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add a skill, or [open an issue](https://github.com/deepakbuildsai/mechanical-agent-skills/issues/new/choose) to report a wrong result or request a skill.

## Learn with the course

<a href="https://deepakbuildsai.com/course/"><img src="assets/course-card.svg" alt="Course by Deepak Bhole, coming soon: learn to build agents you can trust. Join the waiting list at deepakbuildsai.com." width="100%"></a>

This repo is free to use on its own. The course adds guided lessons, exercises and a project. **[See the course and join the waiting list](https://deepakbuildsai.com/course/)**.

## Need this for your company?

[**Raft Innovations**](https://raftinnovations.com/) builds AI agents, workflow automation and full products for factories, hospitals and engineering teams. It is co-founded by [Deepak Bhole](https://deepakbuildsai.com/), who maintains this repo. **[Visit raftinnovations.com](https://raftinnovations.com/)**

## What's new

- **22 December 2026:** initial release with 18 skills, worked examples, lessons and skill tests.

## Tests

```bash
python skill-tests/run_all.py                          # every skill that has scripts
python skill-tests/run_all.py machine-element-sizing   # one skill
```

On 22 December 2026, all 15 skills that have scripts passed. `drawing-gdt-review`, `dfm-review` and `sketch-to-cad` are instructions only, so they have no automated test.

<details>
<summary><b>Extra tests</b></summary>

- `skill-tests/cfd_real.sh` runs a real OpenFOAM 14 case. It needs Docker, and Linux or macOS.

</details>

## Safety
These tools support engineering work and do not replace it. Check every result, and have a qualified engineer review anything that affects safety. Do not share confidential company data with an AI tool unless your company allows it.

## Licence
- **Code** (`skills/`, `skill-tests/` and code snippets in the lessons and examples): MIT, see [LICENSE](LICENSE).
- **Lessons and written examples** (`lessons/` and `examples/`): copyright (c) 2026 Deepak Bhole, [CC BY-NC 4.0](LICENSE-CC-BY-NC-4.0.txt). You may share and adapt them with credit, but not for commercial use.

## Credits
- **Adapted:** the 18 skills listed under [Skills](#skills) are based on [mechanical-engineering-skills](https://github.com/BaratiLab/mechanical-engineering-skills) by BaratiLab.
- **Original:** the lessons, worked examples and skill tests are by [Deepak Bhole](https://deepakbuildsai.com/), co-founder of [Raft Innovations](https://raftinnovations.com/). New skills made for this project will be marked "Original" in that list.
