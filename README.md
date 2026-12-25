# Raft

A wooden raft floating in an endless ocean, in first person. A slow current carries it to a derelict
boat, where you find a map and a pair of oars. The map shows you an island; the oars take you there, and
a chest lies where the map has its cross. There is no treasure in it: it opens onto a deep shaft with a
ladder. Climb down or walk away. At the other end is the same beach, at night and upside down, and the
raft is gone.

![Preview](Docs/preview.jpg)

*Preview drawn by an offline renderer using this project's models, water and sky shaders, not a Unity screenshot.*

## Play

1. Install **Unity 6000.7.1f1** (Unity 6.7 LTS) in Unity Hub.
2. **Add project from disk**, pick this folder and open it.
3. The first open builds the scene by itself (`Assets/Scenes/Raft.unity`). Press **Play**.
   If you built the scene before the ladder led anywhere, Unity offers to rebuild it.

| | Keyboard / mouse | Gamepad |
|---|---|---|
| Walk | WASD or arrows | Left stick |
| Look | Mouse | Right stick |
| Jump | Space | A / Cross |
| Take the map or the oars, sit down to row, stand up, open the chest, climb down, let go | E | X / Square |
| While rowing | W/S row, A/D turn | Left stick |
| Leaning over the open chest | S steps back | Left stick |
| On the ladder | W up, S down | Left stick |
| Hanging out of the chest at the far end | W climbs back in | Left stick |
| Free the mouse | Esc (click to grab it again) | |
| For testing: speed up time 2x, 4x, 8x, back to normal | F1 (not in release builds) | |

The boat starts as a speck on the horizon and takes about three and a half minutes to reach.
The current holds the raft beside it until you take the oars. Fall overboard and you are put back on the raft.

The map lies on the boat's rear bench. Taking it holds your gaze for about 13 seconds: you read it, then
look up as the haze clears off the island. Rowing there takes a few minutes. The raft grounds on the
beach and you can walk ashore. The chest is half buried in the sand right by the landing.

Climbing through the shaft takes about 50 seconds. The daylight fades on the way down, and in the dark halfway
the shaft and the player are turned upside down together, which cannot be seen. The player then comes out
of the same chest feet first, with the beach overhead and the stars below. Let go, and the world turns the right way up.
The raft is not there at night, so the only way back is the same: climb down again and you come out by day,
with the raft where you left it. Wade out too deep at night and you are washed back ashore.

## Tweak

| What | Where |
|---|---|
| Wave size, sky colours | `Ocean` object |
| How the raft and boat ride the waves | `Floater` on `Raft` and `Derelict Boat` |
| Drift speed, rowing power, turning | `Raft Motion` on `Raft` |
| Where the boat waits | Move `Derelict Boat` |
| Where the island is | Move `Island` (it is hidden until the map is read) |
| Length of the map scene, zoom, haze | `Treasure Map` on `Derelict Boat > Hull > Map` |
| Climbing speed, how long the shaft is | `Chute` on `Island > Chute` |
| Night: moon, sky, how dark it is | `Day And Night` on `Sun` |
| Lamps, darkness in the shaft | `Assets/Raft/Materials/Chute.mat` |
| How calm the sea is around the island | `Shelter` on `Ocean` |
| Walk speed, mouse speed, camera rocking | `Player` object |
| Water colour | `Assets/Raft/Materials/Ocean.mat` |

**Raft > Rebuild Scene** in the menu bar recreates the scene from scratch.

## Models

Made in Blender by script. Each script models, bakes the textures and exports the FBX; the `.blend`
files are the finished models.

```
pip install bpy==5.3.1 numpy pillow
python Blender/build_raft.py
python Blender/build_boat.py    # boat and oars
python Blender/build_island.py  # island, plants
python Blender/build_map.py     # map, drawn from the island's real coastline
python Blender/build_chest.py   # chest and the sand around it
python Blender/build_chute.py   # shaft and ladder
python Blender/unity_meta.py    # after adding a texture or model: import settings for Unity
```
