"""Local evidence for one Git checkout. No network, repository scripts or URL output."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

MANIFESTS = {
    "pom.xml", "settings.gradle", "settings.gradle.kts", "build.gradle",
    "build.gradle.kts", "package.json", "pnpm-workspace.yaml", "go.mod", "go.work",
    "Cargo.toml", "pyproject.toml", "requirements.txt", "Gemfile", "composer.json",
    "Package.swift", "CMakeLists.txt", "pubspec.yaml", "mix.exs", "build.sbt",
    "MODULE.bazel", "WORKSPACE", ".gitmodules",
}


def git(root, *args, optional=False):
    # Avoid inheriting a different checkout or index from a caller such as a hook.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
               GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    proc = subprocess.run(["git", "-C", str(root), "-c", "core.fsmonitor=false", *args],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    if proc.returncode:
        if optional:
            return None
        raise RuntimeError("Git 本地查询失败，请核对工作树和 Git 版本 (" + args[0] + ")")
    return proc.stdout.decode("utf-8", "replace").rstrip("\n")


def inventory(path):
    root = git(path, "rev-parse", "--show-toplevel", optional=True)
    if not root:
        raise RuntimeError("无法识别 Git 工作树。请核对路径、访问权限或按未初始化项目处理。")
    head = git(root, "rev-parse", "--verify", "HEAD", optional=True)
    branch = git(root, "symbolic-ref", "-q", "HEAD", optional=True)
    ref_format = "%(refname)%00%(objectname)%00%(upstream)%00%(symref)"
    branches, defaults = [], {}
    refs = git(root, "for-each-ref", "--format=" + ref_format, "refs/heads", "refs/remotes")
    for line in refs.splitlines():
        ref, oid, upstream, symref = line.split("\0")
        if ref.startswith("refs/heads/"):
            branches.append({"ref": ref, "oid": oid, "upstream": upstream or None})
        elif symref and ref.endswith("/HEAD"):
            defaults[ref] = symref

    worktrees = []
    for record in git(root, "worktree", "list", "--porcelain", "-z").split("\0\0"):
        if not record:
            continue
        fields = dict(item.partition(" ")[::2] for item in record.split("\0") if item)
        worktrees.append({"branch": fields.get("branch"), "oid": fields.get("HEAD"),
                          "flags": [key for key in ("bare", "detached", "locked", "prunable")
                                    if key in fields]})

    files = git(root, "ls-files", "--cached", "-z").split("\0")
    manifests = sorted({f for f in files if f.rsplit("/", 1)[-1] in MANIFESTS
                        or f.endswith((".sln", ".csproj", ".fsproj"))})
    # Conditional config (includeIf.onbranch) can change push resolution per checkout.
    push = git(root, "rev-parse", "--symbolic-full-name", "@{push}", optional=True) if branch and head else None
    return {
        "scope": "local_only",
        "root_name": Path(root).name,
        "current": {"branch": branch, "oid": head, "push_tracking_ref": push or None},
        "remotes": git(root, "remote").splitlines(),
        "cached_remote_heads": defaults,
        "branches": branches,
        "worktrees": worktrees,
        "index_manifests": manifests[:120],
        "omitted_manifests": max(0, len(manifests) - 120),
    }


def check_checkout(args, info):
    if Path(args.path).resolve() != Path(git(args.path, "rev-parse", "--show-toplevel")).resolve():
        raise RuntimeError("请传入主库根目录，避免误选父仓。")
    current = info["current"]
    if not current["oid"] or not current["branch"]:
        raise RuntimeError("当前没有已提交的检出分支。")
    branch = current["branch"][len("refs/heads/"):]
    if branch != args.primary and branch not in args.compatible:
        raise RuntimeError("当前分支不在允许接入的范围内。")
    for path in args.require_file:
        if not path or any(part in ("", ".", "..") for part in path.split("/")):
            raise RuntimeError("标识文件须为仓库相对路径。")
        record = git(args.path, "ls-tree", "-z", current["oid"], "--", ":(literal)" + path)
        meta, _, name = record.partition("\t")
        if name != path + "\0" or not meta.startswith(("100644 blob ", "100755 blob ")):
            raise RuntimeError("当前提交缺少指定的普通文件，需核对主库身份。")
    info["checkout_check"] = {"role": "primary" if branch == args.primary else "compatible",
                              "verified_files": args.require_file}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="只读列出 Git 工作树、分支、上游与索引内构建清单")
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--primary", help="启用本地接入检查，指定默认分支短名")
    parser.add_argument("--compatible", action="append", default=[], help="兼容分支短名，可重复")
    parser.add_argument("--require-file", action="append", default=[], help="当前提交中的主库标识文件，可重复")
    args = parser.parse_args()
    if (args.compatible or args.require_file or args.primary == "") and not args.primary:
        parser.error("接入检查需要 --primary")
    try:
        result = inventory(args.path)
        if args.primary:
            check_checkout(args, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, RuntimeError) as exc:
        sys.exit(str(exc) if isinstance(exc, RuntimeError) else "无法执行 Git，请核对本地环境。")
