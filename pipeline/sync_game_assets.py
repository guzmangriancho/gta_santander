"""Sincroniza de forma reproducible `assets/` (raiz) hacia `game/assets_runtime/`.

No modifica ni duplica como fuente la biblioteca original en `assets/`.
Modos:
  --mode link   (por defecto en desarrollo): crea hardlinks en `game/assets_runtime/`
                (con fallback a copia) y anade `.gdignore` para que el editor Godot
                cargue los GLB/PNG/JSON en caliente sin generar 362 `.import` ni tocar `assets/`.
  --mode export (para exportar PCK/ejecutable o clon limpio): sincroniza sin `.gdignore`
                y genera `sync_manifest.json` con filtros de exportacion `*.glb, *.png, *.json`.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_ASSETS = REPO_ROOT / "assets"
DST_RUNTIME = REPO_ROOT / "game" / "assets_runtime"
SYNC_SUBDIRS = ("biblioteca", "mapa")
EXPORT_EXTS = {".glb", ".png", ".json", ".md"}


def _same_file_stat(src: Path, dst: Path) -> bool:
    if not dst.exists():
        return False
    ss = src.stat()
    ds = dst.stat()
    if ss.st_ino and ds.st_ino and ss.st_dev == ds.st_dev and ss.st_ino == ds.st_ino:
        return True
    return ss.st_size == ds.st_size and int(ss.st_mtime) == int(ds.st_mtime)


def _link_or_copy(src: Path, dst: Path, prefer_link: bool) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if _same_file_stat(src, dst):
        return "unchanged"
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    if prefer_link:
        try:
            os.link(src, dst)
            return "linked"
        except OSError:
            pass
    shutil.copy2(src, dst)
    return "copied"


def sync_assets(mode: str = "link", quiet: bool = False) -> dict[str, int]:
    if not SRC_ASSETS.exists():
        raise FileNotFoundError(f"No existe {SRC_ASSETS}")

    DST_RUNTIME.mkdir(parents=True, exist_ok=True)
    gdignore = DST_RUNTIME / ".gdignore"
    prefer_link = mode == "link"

    if mode == "link":
        gdignore.write_text("", encoding="utf-8")
    elif gdignore.exists():
        gdignore.unlink()

    expected_rel: set[Path] = set()
    counts = {"linked": 0, "copied": 0, "unchanged": 0, "removed": 0, "total_files": 0}

    for sub in SYNC_SUBDIRS:
        src_sub = SRC_ASSETS / sub
        if not src_sub.exists():
            continue
        for src_file in sorted(src_sub.rglob("*")):
            if not src_file.is_file():
                continue
            rel = src_file.relative_to(SRC_ASSETS)
            expected_rel.add(rel)
            dst_file = DST_RUNTIME / rel
            action = _link_or_copy(src_file, dst_file, prefer_link=prefer_link)
            counts[action] += 1
            counts["total_files"] += 1

    # Eliminar archivos obsoletos dentro de biblioteca/ y mapa/ en game/assets_runtime/
    for sub in SYNC_SUBDIRS:
        dst_sub = DST_RUNTIME / sub
        if not dst_sub.exists():
            continue
        for dst_file in list(dst_sub.rglob("*")):
            if dst_file.is_file():
                rel = dst_file.relative_to(DST_RUNTIME)
                if rel not in expected_rel:
                    dst_file.unlink()
                    counts["removed"] += 1
        # Limpiar directorios vacios en orden inverso
        for d in sorted((p for p in dst_sub.rglob("*") if p.is_dir()), reverse=True):
            try:
                d.rmdir()
            except OSError:
                pass

    manifest = {
        "schema_version": 1,
        "mode": mode,
        "source_root": "assets/",
        "runtime_root": "game/assets_runtime/",
        "export_include_filter": "*.glb, *.png, *.json",
        "counts": counts,
    }
    (DST_RUNTIME / "sync_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if not quiet:
        print(
            f"sync_game_assets ({mode}): total={counts['total_files']} "
            f"(linked={counts['linked']}, copied={counts['copied']}, "
            f"unchanged={counts['unchanged']}, removed={counts['removed']})"
        )
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=("link", "export"),
        default="link",
        help="link (desarrollo, con .gdignore) o export (sin .gdignore, listo para PCK)",
    )
    args = parser.parse_args()
    sync_assets(mode=args.mode)


if __name__ == "__main__":
    main()
