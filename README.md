# Cleanroom AMR Material Transfer Simulator

AMR (Autonomous Mobile Robot) route planning for pharmaceutical cleanrooms. The robot moves material from a Grade D warehouse to Grade B staging without breaking GMP (Good Manufacturing Practice) zoning rules, and it learns when to wait versus reroute at a blocked airlock.

> **Scope:** simulated proof of concept. Facility layout, timings, and blockage statistics are illustrative assumptions, not site data. Not validated for GMP use.

![3D digital twin: pallet stacker AMR in the Grade D warehouse](assets/still_chase.jpg)

**Demo video (3D digital twin, about 60 s):** [assets/demo.mp4](assets/demo.mp4)
**Original 2D demo:** [assets/demo_2d.mp4](assets/demo_2d.mp4)

## What it does

| Capability | How |
|---|---|
| Zone-constrained path planning | A* on a 4-connected grid with hard GMP rules (below) |
| Unsafe shortcut detection | Independent compliance checker audits any path from any planner |
| Airlock purge dwell | Executor holds 4 s inside each MAL (Material Airlock); checker verifies it |
| Wait-or-reroute decisions | Tabular Q-learning (RL, Reinforcement Learning) on an optimal-stopping formulation |
| Audit trail | Timestamped event log for every mission |

### GMP rules enforced

- **R1** Never enter Grade A (isolator) or walls
- **R2** Never use a PAL (Personnel Airlock); material moves through MALs only
- **R3** Change cleanroom grade only through a MAL
- **R4** Dwell 4 s in each MAL for interlock purge
- **R5** Never enter an occupied MAL

## Demo scenes

1. **Facility digital twin and route approval:** the naive shortest path (27 cells) crosses PAL-1 and PAL-2. The checker rejects it and the compliant route (45 cells, via MAL-1 and MAL-3) is approved.
2. **Brief airlock hold (6 s):** a cleaning cart occupies MAL-1. The policy waits, the cart leaves, and the pallet stacker purges through MAL-1 and MAL-3 to Grade B staging.
3. **Long-term occupation (120 s):** the robot cannot see the duration. After 10 s the Q-learning policy reroutes via MAL-2.

![Facility overview](assets/still_overview.jpg)

### 3D render pipeline

The simulation drives a Blender Cycles digital twin: an autonomous pallet stacker carrying a wrapped Euro pallet, a polished-concrete Grade D warehouse with pallet racks, Grade C and Grade B cleanroom suites, MAL and PAL airlocks with interlocked sliding doors and status lights, and a Grade A isolator. Every robot pose, door state, and lamp colour comes from the simulation timeline.

```bash
python render3d/export_scenes.py                 # sim timelines -> JSON
python render3d/plan_frames.py                   # poses, doors, lamps, camera per frame
blender -b -P render3d/render_frames.py -- /tmp/r3d
blender -b -P render3d/overview.py -- /tmp/r3d
python render3d/composite.py /tmp/r3d            # HUD, minimap, watermark -> assets/demo.mp4
```

Requires Blender 4.2 LTS and ffmpeg. CPU rendering at 960x540, 12 samples with denoising, about 20 s per frame on 2 cores.

![Shortcut refused (2D)](assets/scene2_shortcut_refused.png)

## Results

Reproduce with `python scripts/evaluate.py` (writes `assets/results.json`). Delay is measured against an unblocked mission, over 5,000 sampled blockages.

| Policy | Mean delay (s) | 95th percentile (s) |
|---|---|---|
| Always wait | 56.6 | 142 |
| Reroute immediately | 62.0 | 62 |
| **Q-learning policy** | **39.6** | **72** |
| Oracle (knows duration, upper bound) | 34.5 | 62 |

- 30% lower mean delay than always waiting; 36% lower than rerouting immediately
- 49% lower 95th-percentile delay than always waiting
- Learned threshold (wait 10 s, then reroute) matches the brute-force optimum, and is identical across 5 training seeds
- Compliance audit: 500 full missions with random blockages, **0 violations**

![Results](assets/results.png)

**Assumptions:** 1 cell = 0.5 m, robot speed 0.5 m/s (1 step = 1 s), reroute via MAL-2 costs +62 s, blockages are 50% short (3 to 10 s) and 50% long (60 to 150 s).

### Why exploring starts

Plain epsilon-greedy Q-learning got stuck rerouting immediately, because it rarely chains enough random WAIT actions to discover that short blockages clear. Starting episodes at a random wait count (conditioned on the airlock still being blocked) fixed this. That is a standard exploring-starts technique.

## Run it

```bash
pip install -r requirements.txt
python -m pytest -q              # 5 tests
python scripts/evaluate.py       # metrics
python scripts/render_demo.py    # regenerates assets/demo.mp4 (needs ffmpeg)
```

## Layout

```
cleanroom_amr/
  facility.py    grid, zones, airlocks
  planner.py     GMP-constrained A*, naive baseline
  compliance.py  independent path and timeline auditor
  decision.py    blockage model, Q-learning, baselines, evaluation
  sim.py         mission executor with audit log
  experiment.py  shared setup used by demo, evaluation, tests
  robots.py      2D robot body designs (robot_options.png)
render3d/        Blender digital twin: scene builder, frame planner, renderer, compositor
scripts/         evaluate.py, render_demo.py (2D), robot_options.py
tests/           pytest suite
```

## Next phase

- Port the planner to ROS2 (Robot Operating System 2) Nav2 using keepout filter masks
- Gazebo or Isaac Sim digital twin with door interlock signals
- Replace the synthetic blockage model with logged MES (Manufacturing Execution System) door events
- Validate on a TurtleBot 4 in a taped-out mock suite
- 21 CFR (Code of Federal Regulations) Part 11 style signed audit records

## Author

Arewa Ojelade, Axiom Labs. MIT License.
