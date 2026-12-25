# Halcyon

A ship in a bottle that runs in the browser. Pick the weather, and the sea, sails, and ship respond to it.

**[See it live](https://ship-in-a-bottle.space.fast/)** (it's about a 36 MB download, so give it a moment)

![The Halcyon under sail in a glass bottle on a desk](docs/halcyon.jpg)

The ship, bottle, and water are made entirely with code. There are 1,177 separate ropes on the ship.

![The same bottle in the Tempest weather](docs/tempest.jpg)

## Run it

You need Node 20.19 or later, and a browser with WebGL2.

```sh
npm install
npm run dev
```

Then open http://localhost:5178.

`npm run build` makes the static site in `dist/`, and `npm test` runs the physics and camera tests (they take a minute or two).

## How it works

- **Water:** a nonlinear wave solver runs live in a web worker, with waves reflecting off the inside of the glass. See [docs/PHYSICS-WATER.md](docs/PHYSICS-WATER.md).
- **Ship:** she floats, rolls, and pitches from the water pressure on her hull, and each sail is simulated as cloth in the wind. See [docs/PHYSICS-SHIP.md](docs/PHYSICS-SHIP.md).
- **Drawing:** [three.js](https://threejs.org/) and WebGL2, with custom shaders for the glass, water, and weather.
- **Models:** Python scripts in `blender/` build the ship and the room in Blender. The finished files are in `public/assets/`, so you don't need Blender to run it.
- **Sound:** generated in the browser, with no audio files.

The physics uses established methods, but it includes approximations. Both documents list them.

| Folder | What's in it |
|---|---|
| `src/sim` | Water, ship, sail, and wind simulation |
| `src/render`, `src/shaders` | Drawing |
| `src/ui` | Controls and sound |
| `blender` | Scripts that build the ship and room |
| `tests` | Physics and camera tests |
| `tools` | Screenshot and speed-measuring scripts |

The Blender scripts were written on a Mac and use a few macOS fonts for the lettering, so rebuilding the models elsewhere needs those font paths changed.

## Credits

Some of the room around the bottle uses other people's work, all of it free to share:

- [Poly Haven](https://polyhaven.com/) (CC0): the compass, pocket watch, spectacles, background furniture, and several wood, leather, and fabric textures.
- [Cleveland Museum of Art Open Access](https://www.clevelandart.org/open-access) (CC0): the paintings and carpet.
- [Natural Earth](https://www.naturalearthdata.com/) (public domain): the coastlines on the chart and globe.
- [Libre Caslon Text](https://github.com/impallari/Libre-Caslon-Text) (SIL Open Font License): the interface font. Its licence is in [public/fonts/OFL.txt](public/fonts/OFL.txt).

## Licence

The code is [MIT](LICENSE). The items under Credits keep their own licences.
