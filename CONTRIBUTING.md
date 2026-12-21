<!-- Copyright (c) 2026 Deepak Bhole. SPDX-License-Identifier: MIT -->

# Contributing

Thanks for helping. This repo collects AI agent skills for everyday mechanical engineering work. What makes a skill useful here is that **every number can be checked**. A skill that gives a confident wrong answer is worse than no skill.

## Ways to help

- **Report a wrong result.** If a skill gave a number that looks wrong, [open an issue](https://github.com/deepakbuildsai/mechanical-agent-skills/issues/new/choose) with the inputs and what you expected. This is the most valuable help.
- **Request a skill.** Describe the task you do by hand today and how you check the answer.
- **Improve a skill.** Fix a bug, add a check, or make the instructions clearer.
- **Add a new skill.** See below.

For anything bigger than a small fix, open an issue first so we can agree on the approach before you spend time on it.

## What a skill looks like

```
skills/your-skill-name/
├── SKILL.md          instructions for the agent (required)
├── scripts/          the code that does the calculation
├── references/       formulas, tables and data the skill uses, with sources
├── examples/         sample inputs (optional)
└── LICENSE           MIT, with your name (required for new skills)
```

`SKILL.md` starts with front matter. The `description` tells the agent when to use the skill, so name the tasks and words a user would actually type:

```markdown
---
name: your-skill-name
description: Sizes ... Use when the user asks for ..., ... or ....
---
<!-- Copyright (c) 2026 Your Name. SPDX-License-Identifier: MIT -->

# Your Skill Name
```

Use `quick-fea` or `tolerance-stackup` in `skills/` as models.

## Rules for a new skill

1. **Calculations live in scripts, not in the agent's head.** The agent reads `SKILL.md`, runs the script and reports the result.
2. **Every result comes with its check.** The script or the instructions must compare the answer against something independent: a hand calculation, a second method, a known textbook case or a convergence run.
3. **State assumptions and units.** The output lists the inputs, units and simplifications used.
4. **Cite your data.** Material properties, factors and formulas in `references/` say where they come from.
5. **Add a test** in `skill-tests/run_all.py`. Write a function named after your skill folder, with dashes turned into underscores, and it is picked up automatically. The test should check results against an independent calculation, not just that the script runs:

   ```python
   def your_skill_name(t):
       r = t.run("your_script.py --load 1000 --length 200")
       t.near("deflection vs FL^3/3EI", r["deflection_mm"], 1000 * 200**3 / (3 * 210000 * 1e4))
   ```

6. **Keep dependencies light.** Add any new package to `requirements.txt` and say in `SKILL.md` what it needs.
7. **No confidential data.** Do not include company drawings, customer data or anything you do not have the right to share.

## Before you open a pull request

```bash
python skill-tests/run_all.py your-skill-name   # your skill
python skill-tests/run_all.py                   # everything, if you changed shared code
```

Then, in the same pull request:

- Add your skill to the table in `README.md`, marked **Original**, and update the skill counts.
- Add a dated line to "What's new" in `README.md`.
- Try the skill with an agent at least once and paste the prompt and a short summary of the result into the pull request.

## Licence and credit

Code in this repo is MIT. By contributing, you agree your contribution is released under the MIT licence. You keep the copyright: put your name in the header of the files you write and in your skill's `LICENSE`. Files you change keep their original copyright line, and yours goes below it.

The 18 starting skills come from [BaratiLab's mechanical-engineering-skills](https://github.com/BaratiLab/mechanical-engineering-skills). Fixes to them are welcome here. Where a fix also applies upstream, consider sending it there too.

## Safety

These skills support engineering work and do not replace it. Do not present a skill's output as approved or certified, and keep the "check every result" message in anything you add.
