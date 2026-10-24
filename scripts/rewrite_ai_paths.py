"""Mechanically retarget model/runtime paths in local launchers and configs."""
from pathlib import Path
import json
import os

ROOTS = [
    Path(r'D:\!Projects'), Path(r'D:\AI\projects\GPT-SoVITS-v3lora-20250228'),
    Path(r'D:\AI\projects\CosyVoice'), Path(r'D:\AI\runtimes\ComfyUI_windows_portable\ComfyUI'),
    Path(r'D:\AI\runtimes\VoxCPM2_portable'), Path(r'D:\AI\projects\VibeVoice'),
]
EXTS = {'.ps1', '.py', '.bat', '.cmd', '.json', '.yaml', '.yml', '.toml', '.ini', '.cfg'}
MAP = {
    r'D:\AI\runtimes\saluki\infer': r'D:\AI\runtimes\saluki\ninfer',
    r'D:\AI\projects\GPT-SoVITS-v3lora-20250228\GPT_SoVITS\pretrained_models': r'D:\AI\models\audio\gpt-sovits\pretrained_models',
    r'D:\AI\projects\GPT-SoVITS-v3lora-20250228\SoVITS_weights_v3': r'D:\AI\models\audio\gpt-sovits\finetuned\SoVITS_weights_v3',
    r'D:\AI\projects\GPT-SoVITS-v3lora-20250228\tools\asr\models': r'D:\AI\models\audio\gpt-sovits\asr',
    r'D:\AI\projects\GPT-SoVITS-v3lora-20250228\tools\uvr5\uvr5_weights': r'D:\AI\models\audio\gpt-sovits\uvr5',
    r'D:\AI\projects\CosyVoice\pretrained_models': r'D:\AI\models\audio\cosyvoice\pretrained_models',
    r'D:\AI\runtimes\ComfyUI_windows_portable\ComfyUI\models': r'D:\AI\models\image\comfyui',
    r'D:\AI\runtimes\VoxCPM2_portable\models': r'D:\AI\models\audio\voxcpm2',
    r'D:\AI\projects\VibeASR.cpp\models': r'D:\AI\models\vibeasr',
    r'D:\AI\runtimes\saluki-runtime\models': r'D:\AI\models\saluki',
    r'D:\AI\projects\mirai-s-ada\models': r'D:\AI\models\mirai-s',
    r'D:\AI\projects\Strata-data\models': r'D:\AI\models\strata',
    r'D:\AI\projects\Strata-data\packs': r'D:\AI\models\strata-packs',
    r'D:\AI\projects\Strata-data\mtp': r'D:\AI\models\strata-mtp',
    r'D:\!Projects\Strata-QNS-data': r'D:\AI\models\strata-qns',
    r'D:\!Projects\llama-swap\models': r'D:\AI\models\llama-swap',
    r'D:\!Projects\models': r'D:\AI\models\project-models',
    r'D:\LMStudio\models': r'D:\AI\models\hf',
    r'D:\hf-cache': r'D:\AI\models\hf-cache',
    r'D:\!Projects\llama-swap\runtimes\llama-b11815-cuda12.4': r'D:\AI\runtimes\llama-swap\llama-b11815-cuda12.4',
    r'D:\AI\projects\mirai-s-ada\bin': r'D:\AI\runtimes\mirai-s',
    r'D:\!Projects\benchmark-models\runtime-mainline\build-cu128-dflash2-v2\bin\Release': r'D:\AI\runtimes\benchmark-models\runtime-mainline\build-cu128-dflash2-v2\bin\Release',
    r'D:\!Projects\benchmark-models\runtime-mainline\build-cu128-dflash2\bin\Release': r'D:\AI\runtimes\benchmark-models\runtime-mainline\build-cu128-dflash2\bin\Release',
    r'D:\!Projects\benchmark-models\runtime-mainline\build-cu128-dflash2-v2': r'D:\AI\runtimes\benchmark-models\runtime-mainline\build-cu128-dflash2-v2',
    r'D:\!Projects\benchmark-models\runtime-mainline\build-cu128-dflash2': r'D:\AI\runtimes\benchmark-models\runtime-mainline\build-cu128-dflash2',
    r'D:\!Projects\benchmark-models\runtime-mainline\build-cu12-dflash2\bin\Release': r'D:\AI\runtimes\benchmark-models\runtime-mainline\build-cu12-dflash2\bin\Release',
    r'D:\!Projects\benchmark-models\runtime-mainline\build-cu12': r'D:\AI\runtimes\benchmark-models\runtime-mainline\build-cu12',
    r'D:\!Projects\benchmark-models\runtime-mirai\build-cu12': r'D:\AI\runtimes\benchmark-models\runtime-mirai\build-cu12',
    r'D:\!Projects\benchmark-models\runtime-ik-fresh\build-cu12': r'D:\AI\runtimes\benchmark-models\runtime-ik-fresh\build-cu12',
    r'D:\!Projects\benchmark-models\runtime-ik\build-cu12': r'D:\AI\runtimes\benchmark-models\runtime-ik\build-cu12',
    r'D:\!Projects\benchmark-models\runtime-tq3\build-cu12': r'D:\AI\runtimes\benchmark-models\runtime-tq3\build-cu12',
    r'D:\!Projects\benchmark-models\runtime-tq3\atomic-prebuilt-windows-cuda-hf-402c91005e37': r'D:\AI\runtimes\benchmark-models\runtime-tq3\atomic-prebuilt-windows-cuda-hf-402c91005e37',
    r'D:\!Projects\benchmark-models\runtime-prism-b10709-cuda': r'D:\AI\runtimes\benchmark-models\runtime-prism-b10709-cuda',
    r'D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12': r'D:\AI\runtimes\benchmark-models\src-llama\build-cu12',
    r'D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12-e1': r'D:\AI\runtimes\benchmark-models\src-llama\build-cu12-e1',
    r'D:\!Projects\llama-swap\experiments\bonsai2-20261020\runtime\bin': r'D:\AI\runtimes\llama-swap-experiments\bonsai2-20261020\bin',
    r'D:\!Projects\llama-swap\experiments\bonsai2-dual-20261020\runtime\bin': r'D:\AI\runtimes\llama-swap-experiments\bonsai2-dual-20261020\bin',
    r'D:\AI\projects\Strata-QNS\build-win-pinned': r'D:\AI\runtimes\strata-qns\build-win-pinned',
    r'D:\AI\projects\Strata\build': r'D:\AI\runtimes\strata\build',
    r'D:\AI\runtimes\saluki-runtime\ninfer': r'D:\AI\runtimes\saluki\ninfer',
    r'D:\llama.cpp.new': r'D:\AI\runtimes\legacy-llama-new',
    r'D:\llama.cpp': r'D:\AI\runtimes\legacy-llama',
}
SKIP_DIRS = {'.git', '.svn', '.hg', 'site-packages', '__pycache__', 'node_modules', 'build',
             'build-cu12', 'build-cu12-e1', 'build-cu128-dflash2-v2', '.venv', 'venv', 'models',
             'evidence', 'outputs', 'logs'}


def main():
    replacements = []
    mapping = sorted(MAP.items(), key=lambda x: len(x[0]), reverse=True)
    for root in ROOTS:
        if not root.exists():
            continue
        for directory, child_dirs, filenames in os.walk(root):
            child_dirs[:] = [d for d in child_dirs if d.lower() not in SKIP_DIRS]
            for name in filenames:
                path = Path(directory) / name
                if path == Path(__file__) or path.name in {'stage_ai_storage.ps1', 'refresh_ai_catalog.py'}:
                    continue
                if path.suffix.lower() not in EXTS or path.stat().st_size > 4 * 1024 * 1024:
                    continue
                try:
                    original = path.read_text(encoding='utf-8-sig')
                except (UnicodeError, OSError):
                    continue
                updated = original
                for old, new in mapping:
                    for a, b in ((old, new), (old.replace('\\', '/'), new.replace('\\', '/')),
                                 (old.replace('\\', '\\\\'), new.replace('\\', '\\\\'))):
                        updated = updated.replace(a, b)
                if updated != original:
                    path.write_text(updated, encoding='utf-8')
                    replacements.append(str(path))
    print(json.dumps({'files_changed': len(replacements), 'paths': replacements}, indent=2))


if __name__ == '__main__':
    main()
