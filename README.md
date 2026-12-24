# Raft

A wooden raft floating in an endless ocean, with a simple first-person controller.

![Preview](Docs/preview.jpg)

*Preview drawn by an offline renderer running this project's water and sky shaders, not a Unity screenshot.*

## Play

1. Install **Unity 6000.7.1f1** (Unity 6.7 LTS) in Unity Hub.
2. **Add project from disk**, pick this folder and open it.
3. The first open builds the scene by itself (`Assets/Scenes/Raft.unity`). Press **Play**.

| | Keyboard / mouse | Gamepad |
|---|---|---|
| Walk | WASD or arrows | Left stick |
| Look | Mouse | Right stick |
| Jump | Space | A / Cross |
| Free the mouse | Esc (click to grab it again) | |

Fall overboard and you are put back on deck.

## Tweak

| What | Where |
|---|---|
| Wave size, sky colours | `Ocean` object |
| How the raft rides the waves | `Raft` object |
| Walk speed, mouse speed, camera rocking | `Player` object |
| Water colour | `Assets/Raft/Materials/Ocean.mat` |

**Raft > Rebuild Scene** in the menu bar recreates the scene from scratch.

## Raft model

Made in Blender by script: `Blender/build_raft.py` models it, bakes the textures and exports the FBX.
`Blender/raft.blend` is the finished model.

```
pip install bpy==5.3.1 numpy pillow
python Blender/build_raft.py
```
