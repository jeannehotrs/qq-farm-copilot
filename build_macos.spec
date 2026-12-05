# -*- mode: python ; coding: utf-8 -*-
"""macOS .app 打包配置（PyInstaller）。

构建：pyinstaller --noconfirm --clean build_macos.spec
输出：dist/QQFarmCopilot.app
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH)
rapidocr_datas = collect_data_files('rapidocr')

icns_path = root / 'build' / 'app_icon.icns'
icon_arg = str(icns_path) if icns_path.exists() else None

datas = [
    ('configs', 'configs'),
    ('templates', 'templates'),
    ('gui/icons', 'gui/icons'),
] + rapidocr_datas

hiddenimports = [
    'PyQt6.sip',
    'qfluentwidgets',
    'core.engine.bot',
    'core.update_checker',
    'core.instance.manager',
    'core.platform.macos.action_executor',
    'core.platform.macos.screen_capture',
    'core.platform.macos.window_manager',
    'core.platform.macos.wechat_mouse_guard',
    'core.platform.macos.quartz_bridge',
    'core.platform.window_control',
    'gui.dialog_styles',
    'gui.window_loader',
    'gui.main_window_core',
    'gui.steal_chart_panel',
    'gui.widgets',
    'models.config',
    'utils.app_paths',
    'utils.hotkeys',
    'utils.logger',
    'utils.macos_prefs',
    'utils.notify',
    'utils.open_path',
    'utils.version',
    'utils.win_input',
    'PIL.Image',
    'Quartz',
    'AppKit',
    'gui.widgets.feature_panel',
    'gui.widgets.global_settings_panel',
    'gui.widgets.instance_manage_panel',
    'gui.widgets.instance_sidebar',
    'gui.widgets.land_detail_panel',
    'gui.widgets.log_panel',
    'gui.widgets.settings_panel',
    'gui.widgets.status_panel',
    'gui.widgets.task_panel',
]

a = Analysis(
    ['main.py'],
    pathex=[str(root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['tools/pyi_rth_preload_onnxruntime.py'],
    excludes=['easyocr', 'torch', 'torchvision', 'torchaudio'],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='QQFarmCopilot',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=icon_arg,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='QQFarmCopilot',
)

app = BUNDLE(
    coll,
    name='QQFarmCopilot.app',
    icon=icon_arg,
    bundle_identifier='com.qqfarm.copilot',
    info_plist={
        'CFBundleName': 'QQFarmCopilot',
        'CFBundleDisplayName': 'QQ农场助手',
        'CFBundleShortVersionString': '1.0.0',
        'NSHighResolutionCapable': True,
        'NSRequiresAquaSystemAppearance': False,
        'NSHumanReadableCopyright': 'GPL-3.0',
    },
)
