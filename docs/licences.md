# Assets and their licences

| Asset | Where it comes from | Licence | In this repository |
|---|---|---|---|
| Table, chute, belts, reader, bin, frames, hall, racks, lamps (`assets/station.usda`) | written by `cell/usd.py` | Apache 2.0 | yes |
| Mailers, cartons, flats, padded mailers (`assets/item_*.usda`) | written by `cell/usd.py` from the table `cell/items.json` | Apache 2.0 | yes |
| Textures (`assets/tex/*.png`) | drawn by `scripts/make_textures.py` from random numbers; no source images | Apache 2.0 | yes |
| Label text and barcodes | made up; not real parcels, names or addresses | Apache 2.0 | yes |
| Helper code in `cell/usd.py`, `cell/client.py`, `scripts/` | in part from `viam-labs/isaac-conveyor-tray-packing` | Apache 2.0 | yes |
| OmniPBR material | named in the asset files; supplied by the Isaac Sim installation that renders them | NVIDIA | no (reference by name only) |

`tests/test_assets.py` checks that no file under `assets/` points outside the folder.
