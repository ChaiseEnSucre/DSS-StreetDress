# StreetDress

Doujin Shop Simulator mod (BepInEx 5) that dresses up the street around the shop.

![The street at night](night.png)

![Windows, vapour and starry sky](windows.png)

## What it adds
- Street details: air conditioners, pipes, power cables, bins, crates, stools, rooftop rails
- Framed windows in relief on the street buildings
- Light vapour from some air conditioners
- Slow, drifting ground mist at night
- A dark blue starry night sky (the day sky stays as in the game)

## Settings
`BepInEx/config/dss.streetdress.cfg`: street dressing, vapour, night mist (1 to 5), starry sky, better windows.

## Repository layout
- `StreetDress/`: the plugin source
- `UnityShader/`: Unity 6000.3 project that builds the interior window shader bundle (`dss_interior`)
- `interior/`: room and curtain atlases used by the window shader
- `tools/blender/`: Blender 5.3 scripts used to place the props and export them for the game

The ready-to-use `assets` folder (meshes and textures) is in the Releases.

## Credits
Props and textures from Poly Haven (CC0). Unofficial fan mod.
