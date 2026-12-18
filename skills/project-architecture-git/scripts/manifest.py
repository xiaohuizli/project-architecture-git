"""Check a dedicated publication folder against an explicit file list. Never writes files."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys


def unique_pairs(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("清单含重复路径")
    return dict(pairs)


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            sha.update(block)
    return sha.hexdigest()


def check(args):
    root = args.directory
    names = [args.manifest, *args.files]
    if len(set(names)) != len(names):
        raise ValueError("清单和文档路径必须互不重复")
    for name in names:
        if "\\" in name or any(p in ("", ".", "..", ".git") for p in name.split("/")):
            raise ValueError("请提供项目内的规范相对路径")
    if root.is_symlink() or not root.is_dir():
        raise ValueError("请选择独立的项目发布子目录")
    allowed = set(names)
    folders = {p.as_posix() for name in names for p in Path(name).parents}
    found = set()

    def visit(folder):
        for path in folder.iterdir():
            name = path.relative_to(root).as_posix()
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode) and name in folders:
                visit(path)
            elif stat.S_ISREG(mode) and name in allowed:
                found.add(name)
            else:
                raise ValueError("目录含非授权路径、链接或特殊文件")

    visit(root)
    if args.emit:
        allowed.discard(args.manifest)
    if not allowed <= found:
        raise ValueError("缺少清单或已批准文件")
    hashes = {name: digest(root / name) for name in sorted(args.files)}
    if args.emit:
        print(json.dumps(hashes, indent=2, ensure_ascii=False))
        return
    expected = json.loads((root / args.manifest).read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)
    if expected != hashes:
        raise ValueError("清单路径或 SHA-256 不一致")
    print(f"已通过 SHA-256 校验，共 {len(hashes)} 个文件")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="只读校验独立发布子目录的 SHA-256 清单")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--manifest", required=True, help="JSON 清单相对路径")
    parser.add_argument("--files", nargs="+", required=True, help="经批准的项目相对文件路径")
    parser.add_argument("--emit", action="store_true", help="仅输出候选 JSON，不写入或核验原清单")
    try:
        check(parser.parse_args())
    except (OSError, ValueError) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else "无法读取发布目录或文件")
