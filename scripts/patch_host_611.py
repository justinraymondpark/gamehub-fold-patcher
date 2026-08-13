#!/usr/bin/env python3
"""Patch the exact supported GameHub 6.1.1 decode tree.

Every edit is guarded by an exact-count anchor. This script intentionally
refuses unknown or already-patched inputs instead of guessing across updates.
"""

from __future__ import annotations

import argparse
import struct
from pathlib import Path


CLONE_PACKAGE = "com.xiaoji.egggame.portrait"
COMPACT_WIDTH_DP = 600


def replace_exact(path: Path, old: str, new: str, expected: int = 1) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != expected:
        raise RuntimeError(
            f"{path.name}: expected {expected} anchor(s), found {count}: {old[:100]!r}"
        )
    path.write_text(text.replace(old, new), encoding="utf-8")


def method_slice(text: str, declaration: str) -> tuple[int, int, str]:
    if text.count(declaration) != 1:
        raise RuntimeError(f"expected one method declaration: {declaration}")
    start = text.index(declaration)
    end = text.index("\n.end method", start) + len("\n.end method")
    return start, end, text[start:end]


def patch_method(path: Path, declaration: str, transform) -> None:
    text = path.read_text(encoding="utf-8")
    start, end, body = method_slice(text, declaration)
    changed = transform(body)
    if changed == body:
        raise RuntimeError(f"{path.name}: method transform made no change: {declaration}")
    path.write_text(text[:start] + changed + text[end:], encoding="utf-8")


def patch_manifest(manifest: Path) -> None:
    replacements = (
        ('package="com.xiaoji.egggame"', f'package="{CLONE_PACKAGE}"', 1),
        ("com.xiaoji.egggame.permission.MIPUSH_RECEIVE", f"{CLONE_PACKAGE}.permission.MIPUSH_RECEIVE", 2),
        ("com.xiaoji.egggame.push.permission.MESSAGE", f"{CLONE_PACKAGE}.push.permission.MESSAGE", 2),
        ("com.xiaoji.egggame.permission.C2D_MESSAGE", f"{CLONE_PACKAGE}.permission.C2D_MESSAGE", 2),
        ("com.xiaoji.egggame.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION", f"{CLONE_PACKAGE}.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION", 2),
        ("com.xiaoji.egggame.permission.PROCESS_PUSH_MSG", f"{CLONE_PACKAGE}.permission.PROCESS_PUSH_MSG", 4),
        ("com.xiaoji.egggame.permission.PUSH_PROVIDER", f"{CLONE_PACKAGE}.permission.PUSH_PROVIDER", 3),
        ("com.xiaoji.egggame.permission.PUSH_WRITE_PROVIDER", f"{CLONE_PACKAGE}.permission.PUSH_WRITE_PROVIDER", 2),
        ('android:authorities="com.xiaoji.egggame.filekit.fileprovider"', f'android:authorities="{CLONE_PACKAGE}.filekit.fileprovider"', 1),
        ('android:authorities="com.xiaoji.egggame.pcengine.settings"', f'android:authorities="{CLONE_PACKAGE}.pcengine.settings"', 1),
        ('android:authorities="com.xiaoji.egggame.fileprovider"', f'android:authorities="{CLONE_PACKAGE}.fileprovider"', 2),
        ('android:authorities="com.xiaoji.egggame.resources.AndroidContextProvider"', f'android:authorities="{CLONE_PACKAGE}.resources.AndroidContextProvider"', 1),
        ('android:authorities="com.xiaoji.egggame.FileKitFileProvider"', f'android:authorities="{CLONE_PACKAGE}.FileKitFileProvider"', 1),
        ('android:authorities="com.xiaoji.egggame.androidx-startup"', f'android:authorities="{CLONE_PACKAGE}.androidx-startup"', 1),
        ('android:authorities="com.xiaoji.egggame.wbsdk.fileprovider"', f'android:authorities="{CLONE_PACKAGE}.wbsdk.fileprovider"', 1),
        ('android:authorities="com.xiaoji.egggame.huawei.push.provider"', f'android:authorities="{CLONE_PACKAGE}.huawei.push.provider"', 1),
        ('android:taskAffinity="com.xiaoji.egggame"', f'android:taskAffinity="{CLONE_PACKAGE}"', 3),
        ('<category android:name="com.xiaoji.egggame"/>', f'<category android:name="{CLONE_PACKAGE}"/>', 1),
        (
            'android:name="com.xiaoji.egggame.plugin.pcengine.host.PcEnginePluginHostActivity" android:process=":pcengine" android:screenOrientation="sensorLandscape"',
            'android:name="com.xiaoji.egggame.plugin.pcengine.host.PcEnginePluginHostActivity" android:process=":pcengine" android:screenOrientation="unspecified"',
            1,
        ),
    )
    for old, new, count in replacements:
        replace_exact(manifest, old, new, count)


def patch_launcher(root: Path, ratio: float) -> None:
    main = root / "smali_classes2/com/xiaoji/egggame/MainActivity.smali"
    layout = root / "smali_classes3/m11.smali"

    fields = (
        ".field public final i:Lkotlin/Lazy;\n\n\n# direct methods"
    )
    replacement_fields = (
        ".field public final i:Lkotlin/Lazy;\n\n"
        ".field private portraitPatchHasOrientationRequest:Z\n\n"
        ".field private portraitPatchRawOrientation:I\n\n\n# direct methods"
    )
    replace_exact(main, fields, replacement_fields)

    replay_anchor = (
        "    invoke-super {p0, p1}, Landroidx/activity/ComponentActivity;"
        "->onConfigurationChanged(Landroid/content/res/Configuration;)V\n\n"
        "    .line 5"
    )
    replay = (
        "    invoke-super {p0, p1}, Landroidx/activity/ComponentActivity;"
        "->onConfigurationChanged(Landroid/content/res/Configuration;)V\n\n"
        "    iget-boolean v0, p0, Lcom/xiaoji/egggame/MainActivity;"
        "->portraitPatchHasOrientationRequest:Z\n\n"
        "    if-eqz v0, :portrait_patch_continue\n\n"
        "    iget v0, p0, Lcom/xiaoji/egggame/MainActivity;"
        "->portraitPatchRawOrientation:I\n\n"
        "    invoke-virtual {p0, v0}, Landroid/app/Activity;"
        "->setRequestedOrientation(I)V\n\n"
        "    :portrait_patch_continue\n"
        "    .line 5"
    )
    replace_exact(main, replay_anchor, replay)

    override = f""".method public setRequestedOrientation(I)V
    .locals 2

    const/4 v0, 0x1
    iput-boolean v0, p0, Lcom/xiaoji/egggame/MainActivity;->portraitPatchHasOrientationRequest:Z
    iput p1, p0, Lcom/xiaoji/egggame/MainActivity;->portraitPatchRawOrientation:I

    const/4 v0, 0x6
    if-eq p1, v0, :portrait_patch_map
    const/4 v0, 0x7
    if-ne p1, v0, :portrait_patch_delegate

    :portrait_patch_map
    invoke-virtual {{p0}}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;
    move-result-object v0
    invoke-virtual {{v0}}, Landroid/content/res/Resources;->getConfiguration()Landroid/content/res/Configuration;
    move-result-object v0
    iget v0, v0, Landroid/content/res/Configuration;->smallestScreenWidthDp:I
    const/16 v1, 0x{COMPACT_WIDTH_DP:x}
    if-lt v0, v1, :portrait_patch_compact
    const/4 p1, 0x6
    goto :portrait_patch_delegate

    :portrait_patch_compact
    const/4 p1, -0x1

    :portrait_patch_delegate
    invoke-super {{p0, p1}}, Lira;->setRequestedOrientation(I)V
    return-void
.end method

"""
    replace_exact(main, ".method public final recreate()V", override + ".method public final recreate()V")

    layout_gate = "    iget-boolean v0, p0, Lm11;->b:Z"
    replacement_gate = (
        "    invoke-static {}, Landroidx/compose/ui/platform/"
        "AndroidCompositionLocals_androidKt;->getLocalConfiguration()"
        "Landroidx/compose/runtime/ProvidableCompositionLocal;\n\n"
        "    move-result-object v0\n\n"
        "    invoke-interface {p1, v0}, Landroidx/compose/runtime/Composer;"
        "->consume(Landroidx/compose/runtime/CompositionLocal;)Ljava/lang/Object;\n\n"
        "    move-result-object v0\n\n"
        "    check-cast v0, Landroid/content/res/Configuration;\n\n"
        "    iget v0, v0, Landroid/content/res/Configuration;->smallestScreenWidthDp:I\n\n"
        f"    const/16 v5, 0x{COMPACT_WIDTH_DP:x}\n\n"
        "    if-ge v0, v5, :cond_1\n\n"
        "    const/4 v0, 0x1"
    )
    replace_exact(layout, layout_gate, replacement_gate)
    bits = struct.unpack(">I", struct.pack(">f", ratio))[0]
    replace_exact(
        layout,
        "    move-result p2\n\n    .line 63\n    goto :goto_1",
        f"    move-result p2\n\n    const p2, 0x{bits:08x}    # {ratio:g}f\n\n"
        "    .line 63\n    goto :goto_1",
    )


def patch_pc_host(root: Path) -> None:
    host = root / (
        "smali/com/xiaoji/egggame/plugin/pcengine/host/"
        "PcEnginePluginHostActivity.smali"
    )
    replace_exact(
        host,
        ".field public i:Lcom/combo/core/runtime/loader/PluginClassLoader;\n\n\n# direct methods",
        ".field public i:Lcom/combo/core/runtime/loader/PluginClassLoader;\n\n"
        ".field private portraitPatchHasOrientationRequest:Z\n\n"
        ".field private portraitPatchRawOrientation:I\n\n\n# direct methods",
    )
    on_config = """.method public onConfigurationChanged(Landroid/content/res/Configuration;)V
    .locals 1

    invoke-super {p0, p1}, Lcom/combo/core/component/activity/BaseHostActivity;->onConfigurationChanged(Landroid/content/res/Configuration;)V
    iget-boolean v0, p0, Lcom/xiaoji/egggame/plugin/pcengine/host/PcEnginePluginHostActivity;->portraitPatchHasOrientationRequest:Z
    if-eqz v0, :portrait_patch_continue
    iget v0, p0, Lcom/xiaoji/egggame/plugin/pcengine/host/PcEnginePluginHostActivity;->portraitPatchRawOrientation:I
    invoke-virtual {p0, v0}, Landroid/app/Activity;->setRequestedOrientation(I)V
    :portrait_patch_continue
    return-void
.end method

"""
    replace_exact(host, ".method public onCreate(Landroid/os/Bundle;)V", on_config + ".method public onCreate(Landroid/os/Bundle;)V")

    override = f""".method public setRequestedOrientation(I)V
    .locals 2

    const/4 v0, 0x1
    iput-boolean v0, p0, Lcom/xiaoji/egggame/plugin/pcengine/host/PcEnginePluginHostActivity;->portraitPatchHasOrientationRequest:Z
    iput p1, p0, Lcom/xiaoji/egggame/plugin/pcengine/host/PcEnginePluginHostActivity;->portraitPatchRawOrientation:I
    const/4 v0, 0x6
    if-ne p1, v0, :portrait_patch_delegate
    invoke-virtual {{p0}}, Ljava/lang/Object;->getClass()Ljava/lang/Class;
    move-result-object v0
    const-class v1, Lcom/xiaoji/egggame/plugin/pcengine/host/PcEnginePluginHostActivity;
    if-ne v0, v1, :portrait_patch_delegate
    invoke-virtual {{p0}}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;
    move-result-object v0
    invoke-virtual {{v0}}, Landroid/content/res/Resources;->getConfiguration()Landroid/content/res/Configuration;
    move-result-object v0
    iget v0, v0, Landroid/content/res/Configuration;->smallestScreenWidthDp:I
    const/16 v1, 0x{COMPACT_WIDTH_DP:x}
    if-ge v0, v1, :portrait_patch_delegate
    const/4 p1, -0x1
    :portrait_patch_delegate
    invoke-super {{p0, p1}}, Lcom/combo/core/component/activity/BaseHostActivity;->setRequestedOrientation(I)V
    return-void
.end method

"""
    replace_exact(
        host,
        ".method public final superDispatchGenericMotionEventFromPlugin(Landroid/view/MotionEvent;)Z",
        override + ".method public final superDispatchGenericMotionEventFromPlugin(Landroid/view/MotionEvent;)Z",
    )


def patch_persistence(root: Path) -> None:
    app = root / "smali_classes2/com/xiaoji/egggame/AndroidApp.smali"
    ready = root / "smali_classes2/kui.smali"
    replace_exact(
        app,
        "    invoke-super {v0}, Landroid/app/Application;->onCreate()V\n\n    .line 4",
        "    invoke-super {v0}, Landroid/app/Application;->onCreate()V\n\n"
        "    invoke-static {v0}, Lcom/xiaoji/egggame/portraitpatch/"
        "PcEngineDpadPatchInstaller;->install(Landroid/content/Context;)V\n\n"
        "    .line 4",
    )

    declaration = (
        ".method public static final f(Lkui;Lrze;"
        "Lkotlin/coroutines/jvm/internal/ContinuationImpl;)Ljava/lang/Object;"
    )

    def add_guard(body: str) -> str:
        if "    .locals 12" not in body or body.count("    .locals 12") != 1:
            raise RuntimeError("unexpected launch-strategy register allocation")
        anchor = (
            "    :goto_2\n"
            "    iput-object p2, v4, Lkotlin/jvm/internal/Ref$ObjectRef;"
            "->element:Ljava/lang/Object;\n\n"
            "    .line 284"
        )
        if body.count(anchor) != 1:
            raise RuntimeError("unexpected Ready-state anchor")
        if body.count("    :goto_d\n    new-instance p0, Lxti;") != 1:
            raise RuntimeError("unexpected Ready-state return target")
        return body.replace(
            anchor,
            "    :goto_2\n"
            "    iput-object p2, v4, Lkotlin/jvm/internal/Ref$ObjectRef;"
            "->element:Ljava/lang/Object;\n\n"
            "    instance-of v11, p2, Lhzi;\n\n"
            "    if-nez v11, :goto_d\n\n"
            "    .line 284",
        )

    patch_method(ready, declaration, add_guard)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("decompiled_directory", type=Path)
    parser.add_argument("--panel-ratio", type=float, default=0.60)
    parser.add_argument("--patch-revision", type=int, default=1)
    parser.add_argument("--with-dpad-fix", action="store_true")
    args = parser.parse_args()
    if not 0.50 <= args.panel_ratio <= 1.00:
        parser.error("--panel-ratio must be between 0.50 and 1.00")
    if not 1 <= args.patch_revision <= 999:
        parser.error("--patch-revision must be between 1 and 999")

    root = args.decompiled_directory.resolve()
    required = (
        root / "AndroidManifest.xml",
        root / "apktool.yml",
        root / "res/values/strings.xml",
    )
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)
    if any(root.rglob("*portraitpatch*")):
        raise RuntimeError("decode tree appears already patched")

    patch_manifest(root / "AndroidManifest.xml")
    patch_launcher(root, args.panel_ratio)
    patch_pc_host(root)
    if args.with_dpad_fix:
        patch_persistence(root)

    replace_exact(
        root / "res/values/strings.xml",
        '<string name="app_name">GameHub</string>',
        '<string name="app_name">GameHub Fold</string>',
    )
    replace_exact(
        root / "apktool.yml",
        "  versionCode: 123",
        f"  versionCode: {123000 + args.patch_revision}",
    )
    replace_exact(
        root / "apktool.yml",
        "  versionName: 6.1.1",
        f"  versionName: 6.1.1-fold-r{args.patch_revision}",
    )
    print(f"Patched host decode tree: {root.name}")


if __name__ == "__main__":
    main()
