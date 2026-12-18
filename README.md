# Project Architecture & Git

Map application dependencies to Git branches, worktrees and release targets. Check which checkout can restore a project and which files belong in its published documentation.

一个只读的中文 Agent Skill，帮助开发者梳理项目架构、Git 分支和交付范围。适用于单仓、多远端、独立交付仓和知识库分开维护的项目。

## 安装

```sh
npx skills add xiaohuizli/project-architecture-git --skill project-architecture-git
```

## 使用示例

- `$project-architecture-git 从一个典型功能出发，画出模块依赖并说明哪些应用需要回归。`
- `$project-architecture-git 只读核对主库、交付仓和只读镜像，列出各分支的上游、配置中的目标引用和风险。`
- `$project-architecture-git 对照知识库恢复说明，检查默认分支和兼容分支能否接入，给出验证步骤。`

## 内容

[技能入口](skills/project-architecture-git/SKILL.md) · [方案模板](skills/project-architecture-git/assets/project-plan.md) · [多模块示例](skills/project-architecture-git/references/example.md) · [知识库接入](skills/project-architecture-git/references/knowledge.md)

两份可选脚本使用 Python 3.8+ 标准库。Git 盘点需要支持 `worktree list --porcelain -z` 的 Git 版本。从本仓库根目录运行以下命令，替换项目路径即可。

```sh
python3 -B skills/project-architecture-git/scripts/inventory.py /path/to/project
python3 -B skills/project-architecture-git/scripts/manifest.py --help
```

脚本只读取本地信息，不会联网、切换分支或写入文件。分支名和模块名由目标项目决定。技能仅在对话中提供分析、方案草稿和验收建议。实际仓库操作不在本技能范围内。
