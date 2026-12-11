bl_info = {
    "name": "Context Frame",
    "author": "",
    "version": (0, 2, 0),
    "blender": (3, 0, 0),
    "location": "3D Viewport > D",
    "description": "Press D to frame selected objects and cycle through each object",
    "category": "3D View",
}

import bpy
from bpy.app.handlers import persistent

addon_keymaps = []

# サイクル状態の保持
_cycle_state = {
    "selection_key": None,
    "index": 0,  # 0 = 全体, 1..N = 各オブジェクト
}

_is_internal_framing = False


def _reset_cycle():
    _cycle_state["selection_key"] = None
    _cycle_state["index"] = 0


def _get_selection_key(context):
    """現在の選択オブジェクト（名前順）とアクティブオブジェクトから一意なキーを作る"""
    selected = list(context.selected_objects)
    ordered = sorted(selected, key=lambda obj: obj.name)
    active = context.view_layer.objects.active
    active_name = active.name if active is not None else None
    return (tuple(obj.name for obj in ordered), active_name), ordered


@persistent
def _on_depsgraph_update(scene, depsgraph=None):
    """選択解除・別選択・アクティブ変更・モード変更を検知してサイクルをリセット"""
    if _is_internal_framing or _cycle_state["index"] == 0:
        return

    context = bpy.context
    if context is None or getattr(context, "view_layer", None) is None:
        return

    if context.mode != 'OBJECT':
        _reset_cycle()
        return

    current_key, _ = _get_selection_key(context)
    if current_key != _cycle_state["selection_key"]:
        _reset_cycle()


def _frame_single_object(context, target, original_selected, original_active):
    """選択状態とアクティブオブジェクトを維持したまま単一オブジェクトに寄る"""
    global _is_internal_framing
    view_layer = context.view_layer
    _is_internal_framing = True
    try:
        for obj in original_selected:
            obj.select_set(obj == target)
        view_layer.objects.active = target
        bpy.ops.view3d.view_selected(use_all_regions=False)
    finally:
        for obj in original_selected:
            obj.select_set(True)
        view_layer.objects.active = original_active
        _is_internal_framing = False


class VIEW3D_OT_context_frame(bpy.types.Operator):
    """選択オブジェクトにフォーカス（複数選択時は全体→各オブジェクトをループ）"""
    bl_idname = "view3d.context_frame"
    bl_label = "Context Frame"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D'

    def execute(self, context):
        # オブジェクトモード以外（編集モードなど）は標準のフレームインを実行
        if context.mode != 'OBJECT':
            _reset_cycle()
            bpy.ops.view3d.view_selected(use_all_regions=False)
            return {'FINISHED'}

        selected = list(context.selected_objects)
        if len(selected) <= 1:
            _reset_cycle()
            bpy.ops.view3d.view_selected(use_all_regions=False)
            return {'FINISHED'}

        selection_key, ordered = _get_selection_key(context)

        # 選択対象やアクティブが変わっていれば「全体表示」からリセット
        if _cycle_state["selection_key"] != selection_key:
            _cycle_state["selection_key"] = selection_key
            _cycle_state["index"] = 0

        idx = _cycle_state["index"]
        total = len(ordered)

        if idx == 0:
            bpy.ops.view3d.view_selected(use_all_regions=False)
            self.report({'INFO'}, f"Context Frame: All ({total} objects)")
        else:
            target = ordered[idx - 1]
            _frame_single_object(
                context,
                target,
                selected,
                context.view_layer.objects.active,
            )
            self.report({'INFO'}, f"Context Frame: [{idx}/{total}] {target.name}")

        # 次のステップへ進める（0 -> 1 -> ... -> N -> 0）
        _cycle_state["index"] = (idx + 1) % (total + 1)
        return {'FINISHED'}


classes = (
    VIEW3D_OT_context_frame,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    if _on_depsgraph_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph_update)

    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon
    if kc is not None:
        km = kc.keymaps.new(name='3D View', space_type='VIEW_3D')
        kmi = km.keymap_items.new(
            VIEW3D_OT_context_frame.bl_idname,
            type='D',
            value='PRESS',
        )
        addon_keymaps.append((km, kmi))


def unregister():
    _reset_cycle()
    if _on_depsgraph_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph_update)

    for km, kmi in addon_keymaps:
        km.keymap_items.remove(kmi)
    addon_keymaps.clear()

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
