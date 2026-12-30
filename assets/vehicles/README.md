# Parked vehicles

Real cars, vans and lorries in three levels of detail, made by `scripts/make_vehicles.py` and put into the streets by
`blender/vehicle_kits.py`. Changed from the originals: turned, thinned out, hidden faces left out, number plates and
colours of our own.

From [OpenX Assets](https://github.com/vevalabs/openx-assets) 2026.10.15 by Dogan Ulus, licence
**MPL-2.0 AND CC-BY-4.0** ([MPL-2.0](../../LICENSES/MPL-2.0.txt), [CC-BY-4.0](../../LICENSES/CC-BY-4.0.txt)), which build on models by:

| File | Original | Author of the first model (CC BY 4.0) |
|---|---|---|
| `golf` | generic_hatchback_2007 | [Daniel Zhabotinsky](https://sketchfab.com/DanielZhabotinsky) |
| `hatch` | generic_hatchback_2011 | [Daniel Zhabotinsky](https://sketchfab.com/DanielZhabotinsky) |
| `countryman` | mini_countryman_2017 | [razor24](https://sketchfab.com/razor24) |
| `compact` | generic_compact_2007 | [Daniel Zhabotinsky](https://sketchfab.com/DanielZhabotinsky) |
| `corolla` | toyota_corolla_2014 | [Armored Wave](https://sketchfab.com/armoredwave) |
| `model3` | tesla_model3_2017 | [wintrez](https://sketchfab.com/wintrez) |
| `sedan94` | generic_sedan_1994 | [Daniel Zhabotinsky](https://sketchfab.com/DanielZhabotinsky) |
| `sedan99` | generic_sedan_1999 | [Daniel Zhabotinsky](https://sketchfab.com/DanielZhabotinsky) |
| `duster` | dacia_duster_2010 | [razor24](https://sketchfab.com/razor24) |
| `tucson` | hyundai_tucson_2015 | [razor24](https://sketchfab.com/razor24) |
| `x4` | bmw_x4_2014 | [mk2design](https://sketchfab.com/mk2design) |
| `v60` | volvo_v60_polestar_2013 | [myedsu](https://sketchfab.com/myedsu) |
| `ducato` | fiat_ducato_2014 | [razor24](https://sketchfab.com/razor24) |
| `daily82` | iveco_daily_1982 | [kekomag](https://sketchfab.com/kekomag) |
| `titan`, `titan_cab` | mazda_titan_1992 | [kekomag](https://sketchfab.com/kekomag) |
| `shacman` | shacman_x6000_2019 | [mormphy](https://sketchfab.com/mormphy) |

From [3dcity-assets](https://github.com/mvb78/3dcity-assets) by Michael van Bonn, [3dcity.live](https://3dcity.live), licence CC BY 4.0: `bus` (solo-bus-max).

The licence of these files stays theirs: whoever passes the vehicles on, also inside an exported GLB, names these authors.
To make them again: unpack `openx-assets-glb.zip` of that release and a copy of 3dcity-assets, then
`python scripts/make_vehicles.py <openx>/vehicles <3dcity>/models`.
