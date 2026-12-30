# Package singulation: an Isaac Sim station for Viam

A simulated parcel induction station for the Viam simulation sandbox, on the [`viam-labs:isaac-sim`](https://app.viam.com/module/viam-labs/isaac-sim) module.
Mailers and cartons slide down a chute onto a table in a pile. The task is to put them on a belt one at a time, label down, so that a reader under the belt can read each label.

The repository holds the station and the task: the scene, the machine config, the script that feeds it, and the rule that scores it. It does not hold a program that does the task; that is yours to write.

![The station](docs/img/overview.jpg)

![Items arriving](docs/gif/feeding.gif)

## What is in the scene

| Thing | Details |
|---|---|
| Items | 40 different ones: 24 poly mailers, 10 cartons, 3 padded mailers, 3 flats. 143 to 341 mm long, 8 to 136 mm thick, 0.03 to 0.90 kg. Each has its own shipping label with a Code 128 barcode. They are rigid: a mailer does not bend |
| Chute | 1.3 m long at 30 degrees, steel |
| Table | 0.41 x 0.45 m, top at 0.76 m; a 23 cm back plate, an 8 cm lip on the open side |
| Belts | two, one behind the other, 0.41 m wide, 0.75 m/s, with a 20 mm gap between them |
| Reader | under the gap between the belts, at y = 0.81 m. It is a model only: it does not decode labels |
| Photo-eyes | `reader-eye` across the gap counts items; `chute-eye` across the chute shows when items back up |
| Cameras | `pile-camera` (straight down on table and chute) and `belt-camera` (straight down on the first belt), 1920 x 1200; `overview-camera`, `close-camera`, `reader-camera` for views, 1920 x 1080 |
| Bin | under the end of the second belt |

Axes: x runs into the station from its open side, y along the belt, z up; the origin is on the floor at the open side. Dimensions are in `cell/layout.py`.
Items that are not in play wait on the floor behind the back wall.

![The pile, from the pile camera](docs/img/pile.jpg)

## Run it

You need a Viam account, the [`viam` CLI](https://docs.viam.com/dev/tools/cli/) logged in, and Python 3.10 or newer.

1. Create a machine in the Viam app. Make a key for the scripts and set up Python:

   ```sh
   viam machines api-key create --machine-id <machine id> --name scripts
   export VIAM_API_KEY_ID=<key id> VIAM_API_KEY=<key value>
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```

2. Give the machine its config, `machine.json`:

   ```sh
   .venv/bin/python scripts/set_config.py --machine-id <machine id>
   ```

   Run the `export VIAM_ADDRESS=...` line that it prints.
   The scene package that `machine.json` names, `package-singulation-scene`, is public, so any organization can load it. To use a changed scene, see "Change the scene".
3. Start the simulation from the machine's page. Starting took one to three minutes in our tests.
4. Feed the station:

   ```sh
   .venv/bin/python scripts/line.py --minutes 5
   ```

   Items come down the chute until about 10 lie there, and more follow as they are taken away. The script judges every item that crosses the reader and takes it back from the bin.
5. Optional: `.venv/bin/python scripts/stills.py out/stills --all` saves one picture from each camera. Without `--all` it saves one from the belt camera each time an item crosses the reader.

Stop the simulation from the machine's page when you are done. It is billed by the minute.

`CLAUDE.md` has the same steps written for a Claude session.

The belts run from the moment the simulation starts. Items arrive only while `scripts/line.py` runs: it sets each one on the lower end of the chute, 0.12 to 0.26 m up the slope from the table, and gravity does the rest.

### Seeing the end state

`scripts/place.py` moves items from the table to the belt directly, so you can see correct flow. It does not do the task: nothing takes hold of an item.

```sh
.venv/bin/python scripts/line.py --minutes 2 &
sleep 12; .venv/bin/python scripts/place.py --case good --n 30
```

![Items on the belt](docs/gif/belt.gif)

## What counts as singulated

An item is judged when it crosses the reader line. It counts when all of these hold:

| Rule | Limit |
|---|---|
| its label faces down | within 30 degrees |
| it lies on the belt itself, not on another item | lowest point within 4 mm of the belt |
| its whole label is over the belt | |
| there is clear belt before and behind it | at least 150 mm (our choice) |

The rule is `cell/score.py`. `scripts/line.py` applies it. When it cannot tell, it says so instead of guessing: "gap too close to call", or "crossed, not judged" for an item it did not read in time.

## Things to know before you write your program

- **15 commands a second, in all.** The world component answers about one command per simulation loop, whoever sends it. `scripts/line.py` used 3 to 11 of them a second in our runs.
- **Poses are read one at a time and carry no time stamp.** The belt moves 50 mm between two reads.
- **Pictures cost time.** A camera renders every frame while it is read and for half a second after.

## Measured in the sandbox

Module `viam-labs:isaac-sim` 0.0.8, 2026-12-29. Details are in `docs/sandbox-test.md`.

| Check | Result |
|---|---|
| Every item once across both belts, one at a time | 40 of 40 crossed, `reader-eye` counted 40, 0.750 m/s |
| Twenty starts from an empty table, 8 items each | 4 of 160 left the table by themselves |
| Three minutes of flow, items taken off the table | 88 fed, 1 onto the belt by itself, 0 on the floor |
| Five minutes with nobody taking items | none left the table |
| Two minutes with 30 items set down correctly by `scripts/place.py` | 30 of 30 crossed, none failed, 3 not read in time; one other item fell to the floor |
| Real-time factor while feeding | 1.00 |

## Limits

- Items are rigid. Real poly mailers bend, drape and wrinkle.
- Items do not slide down the whole chute. They appear near its lower end, a few centimetres above the chute or the pile, in view of the `pile-camera`. Let go 1.1 m up the slope, most items slide across the empty table onto the belt (36 of 42).
- The average size and mass of the items and the dynamic friction of each material on smooth steel follow a published study [1]. Its real mix has more very light items. Friction on the belt differs from it (see `cell/usd.py`), static friction is simply 1.1 times dynamic, and nothing was measured on our own parcels.
- The mix of kinds is a guess.
- Now and then an item runs onto the belt by itself, about 2 in 100 after a start from an empty table. Falling to the floor is rarer: 1 item in all the runs above.
- Cameras are ideal pinhole cameras: no lens distortion, noise or motion blur.
- The belts run at a fixed speed and cannot be stopped while the simulation runs.
- `scripts/line.py` keeps the pile at about 10 items. In a trial without that limit, on an earlier build with lower table sides, items were pushed off the table; the `chute-eye` alone did not stop the feed early enough.

## Change the scene

Everything under `assets/` is written by code in this repository:

```sh
.venv/bin/pip install -r requirements-build.txt
.venv/bin/python scripts/build_assets.py
.venv/bin/python -m pytest
```

To run your copy, upload it to your own organization. This also writes a config that uses it:

```sh
.venv/bin/python scripts/upload_assets.py --org-id <your org id> --version 0.0.1
.venv/bin/python scripts/set_config.py --machine-id <machine id> --config machine.mine.json
```

## Files

| Path | What |
|---|---|
| `machine.json` | the machine config |
| `assets/` | the scene: `station.usda`, `item_00.usda` to `item_39.usda`, textures |
| `cell/` | dimensions, items, the code that writes the scene, the scoring rule, the client the scripts share |
| `scripts/set_config.py`, `line.py`, `stills.py`, `place.py` | write the config; feed and score; pictures; put items on the belt by hand |
| `scripts/build_assets.py`, `make_textures.py`, `build_config.py`, `upload_assets.py` | rebuild the scene and the config |
| `scripts/trials/` | the scripts behind `docs/sandbox-test.md` |
| `tests/` | checks that need no simulator |

## Source

[1] M. Schadler, M. Schedler, M. Knödl, D. Prims, C. Landschützer, A. Katterfeld: Characteristics of "polybags" used for low-value consignments in the mail, courier, express and parcel industry. Logistics Journal, 2022. <https://logistics-journal.de/archiv/2022/5481>

## Licence

Apache 2.0. The material definition is not in this repository and keeps its own terms; see `NOTICE` and `docs/licences.md`.
