# Raft

A wooden raft floating in an endless ocean, in first person. A slow current carries it to a derelict
boat; take the oars you find there and the raft is yours to steer.

![Preview](Docs/preview.jpg)

*Preview drawn by an offline renderer using this project's models, water and sky shaders, not a Unity screenshot.*

## Play

1. Install **Unity 6000.7.1f1** (Unity 6.7 LTS) in Unity Hub.
2. **Add project from disk**, pick this folder and open it.
3. The first open builds the scene by itself (`Assets/Scenes/Raft.unity`). Press **Play**.
   If you built the scene before the boat was added, Unity offers to rebuild it.

| | Keyboard / mouse | Gamepad |
|---|---|---|
| Walk | WASD or arrows | Left stick |
| Look | Mouse | Right stick |
| Jump | Space | A / Cross |
| Take the oars, sit down to row, stand up | E | X / Square |
| While rowing | W/S row, A/D turn | Left stick |
| Free the mouse | Esc (click to grab it again) | |

The boat starts as a speck on the horizon and takes about three and a half minutes to reach.
The current holds the raft beside it until you take the oars. Fall overboard and you are put back on the raft.

## Tweak

| What | Where |
|---|---|
| Wave size, sky colours | `Ocean` object |
| How the raft and boat ride the waves | `Floater` on `Raft` and `Derelict Boat` |
| Drift speed, rowing power, turning | `Raft Motion` on `Raft` |
| Where the boat waits | Move `Derelict Boat` |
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
```
