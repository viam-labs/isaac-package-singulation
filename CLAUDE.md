# Package singulation: notes for a Claude session

This repository is a simulated parcel induction station for the Viam simulation sandbox (`viam-labs:isaac-sim` module). It holds the scene, the machine
config and the scripts that feed and score the station. It does not hold a program that does the task.

## The task

Mailers and cartons (40 kinds) come down a chute and pile up on a table. Put them on the belt behind the table one at a time, label down. An item is
judged when it crosses the reader line at y = 0.81 m. It is singulated when its label faces down (within 30 degrees), it lies on the belt itself (lowest
point within 4 mm), its whole label is over the belt, and there is at least 150 mm of clear belt before and behind it. The rule is `cell/score.py`;
`scripts/line.py` applies it. Score of a run (`share`): items singulated out of items that left the pile, leaving out those the script could not judge.

Dimensions are in `cell/layout.py`: x runs into the station, y along the belt, z up, the origin on the floor at the open side of the table.

## Set the station up in the sandbox

Use the Viam MCP tools if you have them (`list_machines`, `create_machine`, `start_simulation`, `read_simulation`, `read_machine_status`,
`read_machine_logs`, `run_docommand`, `stop_simulation`); the Viam app's buttons do the same. Shell commands assume `python3` and the `viam` CLI, logged in.

1. **Check what else is running.** An organization may be limited in how many simulations it can run. `list_machines` for the organization, then
   `read_simulation` for any machine that was online recently. Do not stop a simulation you did not start.
2. **Create a machine** in the user's organization and location (ask which if it is not given). Note its machine id.
3. **Make a key for the scripts and set up Python.** Ask the user before you create the key. Its value is printed once; keep it out of the repository and out of your reports.

   ```sh
   viam machines api-key create --machine-id <machine id> --name scripts     # prints Key ID and Key Value
   export VIAM_API_KEY_ID=<key id> VIAM_API_KEY=<key value>
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```

4. **Set the machine's config** to `machine.json`, whole:

   ```sh
   .venv/bin/python scripts/set_config.py --machine-id <machine id>
   ```

   It prints an `export VIAM_ADDRESS=...` line; run that line. The machine must be able to read the scene package that `machine.json` names. If the package
   is private to another organization, build and upload your own copy instead ("Change the scene" in `README.md`) and set that config with `--config machine.mine.json`.
5. **Start the simulation** and wait. `read_simulation` goes from `provisioning` to `started`; that and the components together took one to three minutes in our tests.
6. **Check the resources.** `read_machine_status` must list all of these as `ready`: `sim-world`, `reader-eye`, `chute-eye`, `pile-camera`, `belt-camera`,
   `overview-camera`, `close-camera`, `reader-camera`. If `read_machine_logs` shows `StreamTerminatedError`, or resources stay unready after five minutes,
   stop the simulation and start it again.
7. **Check the world answers:** `run_docommand` on `sim-world` with `{"command": "status"}` returns `"playing": true` and a `real_time_factor` close to 1.
8. **Look at it:** `.venv/bin/python scripts/stills.py out/stills --all` saves one picture from each camera. The station is still empty then: items come only while `scripts/line.py` runs.
9. **Run the station** for two minutes. In a second shell with the same exports, let the helper put items on the belt correctly:

   ```sh
   mkdir -p out
   .venv/bin/python scripts/line.py --minutes 2 > out/line.log 2>&1 &
   sleep 12; .venv/bin/python scripts/place.py --case good --n 30
   ```

   Expect an `ITEM` line for each item with `"reasons": []`, and a `RESULT` line whose `share` is close to 1 and whose `eye_count` matches `crossed`
   (a few items may be reported as `"unjudged"` or `"undecided"`: the script did not read them in time, or not precisely enough; `eye_count` can be one or two higher: items that had crossed but were still on the belt).
10. **Stop the simulation** when the work is done, and check with `read_simulation` that it stopped. It is billed by the minute.

## Things that will trip you up

- The world answers about 15 commands a second in all, whoever sends them. Reading 40 poses takes nearly three seconds. `scripts/line.py` needs about half of that.
- `get_prop_pose` reads one item and has no time stamp. The belt moves 50 mm between two reads.
- `scripts/place.py` moves items directly. It shows that the end state can be reached and that the score works; it does not do the task.
- With the Viam Python SDK, import every component class you will use before `RobotClient` connects.
- A camera renders every frame while it is being read and for half a second after. Read cameras when needed, not continuously.
- Changing the world's attributes or its props needs the simulation stopped and started.

## Working on the repository

- `.venv/bin/pip install -r requirements-build.txt && .venv/bin/python -m pytest` needs no simulator.
- The files under `assets/` are generated: change `cell/`, run `scripts/build_assets.py`, and upload with `scripts/upload_assets.py --org-id <org> --version <new version>`.
- Do not state a number in the documents that was not measured.
- Do not commit API keys, machine addresses, or anything under `out/`.
