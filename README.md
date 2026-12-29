# Package singulation: an Isaac Sim station for Viam

A simulated parcel induction station for the Viam simulation sandbox, on the [`viam-labs:isaac-sim`](https://app.viam.com/module/viam-labs/isaac-sim) module.
Mailers and cartons slide down a chute onto a table in a pile. The task is to put them on a belt one at a time, label down, so that a reader under the belt can read each label.

The repository holds the station and the task: the scene, the scripts that feed it, and the rule that scores it. It does not hold a program that does the task; that is yours to write.

> **Status: work in progress.** The scene has not been run in the sandbox yet, and there is no `machine.json` yet. Setup steps and measured results follow once it has been tested.

## What counts as singulated

An item is judged when it crosses the reader line. It counts when all of these hold:

| Rule | Limit |
|---|---|
| its label faces down | within 30 degrees |
| it lies on the belt itself, not on another item | lowest point within 4 mm of the belt |
| its whole label is over the belt | |
| there is clear belt before and behind it | at least 150 mm |

The rule is `cell/score.py`. `scripts/line.py` feeds the station and applies it.

## Build and check the scene

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-build.txt
.venv/bin/python scripts/build_assets.py
.venv/bin/python -m pytest
```

## Licence

Apache 2.0. See `NOTICE` and `docs/licences.md`.
