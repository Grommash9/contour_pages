# Contour app icon

You can download these files and use them.

| Folder | What is in it |
|---|---|
| `square/` | The icon without rounded corners, 16 to 1024 px. Use 1024 px for the App Store and 512 px for Google Play. iOS and Android cut the corners themselves |
| `rounded/` | The icon with rounded corners on a transparent background, as it looks on a phone |
| `android/` | Layers for the Android adaptive icon. `contour-layer` is the full picture, `contour-one-colour` is the white shape for themed icons |
| `source/` | The Blender scene and the scripts that make the pictures |

## Build it again

You need Blender 5.3 and bash.

```bash
BLENDER=/path/to/blender icon/source/build.sh
```

This writes new pictures over the files in `square`, `rounded` and `android`. For a fast test, copy the folder and set `SIZE=256 SAMPLES=16`.

`scene.py` builds the camera and the old photo and renders them. `outline.py` ages the photo, draws the dashed outline and saves every size. To look at the scene in Blender, open `source/contour_icon.blend`. The outline is not in that file, because `outline.py` draws it later. A new build saves its scene as `contour_icon.blend` in `/tmp/contour-icon`.
