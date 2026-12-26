# Raft

Adrift on a crate in an endless ocean, in first person, with the rest of the cargo floating all around.
There is nothing to do but look, until a slow current brings you to an old boat. In it you find a map and
a pair of oars. The map shows you an island; you row the boat there, and a chest lies where the map has
its cross. There is no treasure in it: it opens onto a deep shaft with a
ladder. Climb down or walk away. At the other end you come out of the ground upside down, and not on the
island: you are in the Watcher's field, with ten lamps to light and something that does not want you to.

![Preview](Docs/preview.jpg)

*Preview drawn by an offline renderer using this project's models, water and sky shaders, not a Unity screenshot.*

![The Watcher's field](Docs/watcher.jpg)

*The other end of the ladder, drawn the same way.*

## Play

1. Install **Unity 6000.7.1f1** (Unity 6.7 LTS) in Unity Hub.
2. **Add project from disk**, pick this folder and open it.
3. The first open builds the scene by itself (`Assets/Scenes/Raft.unity`). Press **Play**.
   If your scene is from before the start on a crate, or from before there was sound by day, Unity offers to rebuild it.

| | Keyboard / mouse | Gamepad |
|---|---|---|
| Walk (not on the crate) | WASD or arrows | Left stick |
| Look | Mouse | Right stick |
| Jump | Space | A / Cross |
| Climb aboard, take the map or the oars, row, stand up, step ashore, open the chest, climb down, let go | E | X / Square |
| While rowing | W/S row, A/D turn | Left stick |
| Leaning over the open chest | S steps back | Left stick |
| On the ladder | W up, S down | Left stick |
| Hanging out of the ground at the far end | W climbs back in | Left stick |
| In the field: run | Shift | Press the left stick |
| In the field: flashlight | F or click | Right shoulder |
| In the field: light a lamp | Hold E | Hold X / Square |
| Free the mouse (in the field: pause) | Esc (click to go on) | Start |
| For testing: speed up time 2x, 4x, 8x, back to normal | F1 (not in release builds) | |

The boat starts as a speck on the horizon and takes about 50 seconds to reach.
You cannot leave the crate before that. The current holds it beside the boat until you climb aboard.
Fall overboard after that and you climb back into the boat.

The map lies on the boat's rear bench. Taking it holds your gaze for about 13 seconds: you read it, then
look up as the haze clears off the island. Only then can you take the oars. Rowing there takes a little under
a minute. The boat grounds on the beach and you can step ashore. The chest is half buried in the sand right by
the landing.

Climbing through the shaft takes about 50 seconds. The daylight fades on the way down, and in the dark halfway
the island is swapped for the field and the shaft and the player are turned upside down together, which cannot
be seen. From there the look of the field creeps in: its light, its grain, its dark corners. The player comes
out of a hole in the ground feet first, with the ground overhead and the sky below. Let go, and the world turns
the right way up. The hole stays open: climb down it again and you come out of the chest, by day.

The field is [Escape The Watcher](https://github.com/AleonSC/escape-the-watcher), rebuilt for Unity with the
same rules, map, creatures and sounds. Light all ten lamps and the door opens. The Scours come after the first
lamp: they click to each other and come closer in jumps. Hold the flashlight on one within 9 m to drive it off.
Being caught costs a lamp. The field has no edge: walk 500 m in a straight line and you are back. It takes about
eight minutes, and after the ending you wake up on the crate.

By day everything sounds dull, as if through a wall, and a little wrong: the sea breathes like a sleeper, steps on
wood are answered from underneath, something far away sounds now and then, and somebody mutters in the closed
chest. The tone in the shaft sinks for ever without getting lower.

## Tweak

| What | Where |
|---|---|
| Wave size, sky colours | `Ocean` object |
| How the boat and the cargo ride the waves | `Floater` on `Old Boat`, `Player's Crate` and everything in `Cargo` |
| Speed of the current | `Cargo` on `Cargo` |
| Rowing power, turning | `Boat Motion` on `Old Boat` |
| Where the boat waits | Move `Old Boat` |
| Where the island is | Move `Island` (it is hidden until the map is read) |
| Length of the map scene, zoom, haze | `Treasure Map` on `Old Boat > Hull > Map` |
| Climbing speed, how long the shaft is | `Chute` on `Island > Chute` |
| What is there by day, and what light falls down the hole | `Worlds` object |
| How loud it is by day, how often something far away sounds | `Sound Player` and `Raft Sound` on `Sounds` |
| Field of view in the field, how loud it is | `Watcher World` and `Sound Player` on `Watcher's Field` |
| Rules of the field: battery, Scours, lamps | Top of `Assets/Raft/Scripts/Watcher/WatcherGame.cs` |
| Colours of the field | `Assets/Raft/Materials/Watcher *.mat` |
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
python Blender/build_cargo.py   # the crate you start on and the rest of the cargo
python Blender/build_boat.py    # boat and oars
python Blender/build_island.py  # island, plants
python Blender/build_map.py     # map, drawn from the island's real coastline
python Blender/build_chest.py   # chest and the sand around it
python Blender/build_chute.py   # shaft and ladder
python Blender/build_watcher.py # everything in the Watcher's field, and where it stands
python Blender/unity_meta.py    # after adding a texture or model: import settings for Unity
```

## Sounds

Those of the day are made by script as well (those of the field come from Escape The Watcher). To change one, edit
its function and run the script again; it needs `numpy` and `ffmpeg`.

```
python Blender/make_sounds.py        # all of them
python Blender/make_sounds.py steps  # one group
```
