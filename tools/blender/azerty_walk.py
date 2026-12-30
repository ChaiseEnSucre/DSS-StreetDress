# Blender: walk navigation with Z Q S D (AZERTY), A = down, E = up. Saved in the user preferences.
import bpy
SWAP = {'W': 'Z', 'A': 'Q', 'Q': 'A'}
def apply():
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.user
    if kc is None or "View3D Walk Modal" not in kc.keymaps:
        return 0.5
    km = kc.keymaps["View3D Walk Modal"]
    done = 0
    for kmi in km.keymap_items:
        if kmi.type in SWAP:
            kmi.type = SWAP[kmi.type]; done += 1
    km = kc.keymaps.get("View3D Fly Modal")
    if km:
        for kmi in km.keymap_items:
            if kmi.type in SWAP: kmi.type = SWAP[kmi.type]
    bpy.context.preferences.use_preferences_save = True
    bpy.ops.wm.save_userpref()
    print("AZERTY walk keys:", done)
    return None
bpy.app.timers.register(apply, first_interval=1.0)
