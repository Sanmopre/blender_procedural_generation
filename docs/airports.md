# Airports

![Terminal, passenger bridges and stands of Seville airport](photos/airport_apron.jpg)

`scripts/airport.py` builds the airport of a real place from the map, for the tileset pipeline or any other program. No airport is drawn
by hand: what each building is, where the stands are and what stands on them follow from the map. The pictures show Seville airport in
[Iris](https://github.com/Sanmopre/Iris).

| | |
|---|---|
| **Buildings** | terminals with halls, gates, check-in and shops behind glass; control tower; hangars with several doors and aircraft in maintenance; cargo sheds with docks; fire station; car parks with ramps and parked cars; offices, sheds, canopies with solar panels, fuel tanks |
| **Aprons** | concrete slabs with joints, stains and tyre marks, taxi lines, stand markings and numbers, service roads, red keep-clear lines |
| **Stands** | passenger bridges for airliners, boards with the stand number, and round each parked aircraft the machines that serve it |
| **Aircraft** | airliner, turboprop, business jet and light aircraft, in the colours of invented airlines |
| **Machines** | pushback tugs, baggage and container trains, belt and high loaders, stairs, catering, fuel and hydrant trucks, ground power, buses, fire engines and more, 20 kinds |
| **Around** | floodlight masts, fences, radar, windsocks, car parks and kerbside, planting |

![A hangar with aircraft in maintenance](photos/airport_hangar.jpg)

![The terminal from the road](photos/airport_front.jpg)

![The hall behind the gates](photos/airport_hall.jpg)

![The apron at night](photos/airport_night.jpg)

## How the plan is made

`scripts/airport_plan.py` works without Blender, in seconds:

1. **What each building is.** Its name decides first ("Terminal", "Hangar", "carga"), then its type in the map, then its place: a large
   building beside gates is a terminal, one beside an apron a cargo shed.
2. **Stands.** Nose-in stands along the terminal where the gates are, stands at the ends of taxi lines, and rows on free aprons, each for
   the largest aircraft that fits with its clearances.
3. **What stands there.** Each piece takes its ground, and nothing else may touch it. Taxi lines, roads and the way of each aircraft stay free.
4. **Ground.** The terrain is levelled a little around the buildings. Every spot of the ground belongs to one surface, so nothing overlaps.

The place is then cut in blocks of 130 m that Blender builds one by one, with the same four levels of detail as the towns.

```bash
python scripts/airport.py request.json out/airport --plan-only     # the plan and a drawing of it, work/plan.png
python scripts/airport.py request.json out/airport --jobs 3        # the models: blocks/*.glb and district.json
```

The request is described at the top of `scripts/airport.py`. The share of stands with a parked aircraft is a number in it: `0` leaves them all
empty, for traffic of your own.

Runways, taxiways and their lights are made by the
[tileset pipeline](https://github.com/Sanmopre/spain_tileset_generator), which writes the request from OpenStreetMap or Overture data.
