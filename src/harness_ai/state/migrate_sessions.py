"""停止旧版服务后运行一次，把分散的会话和追踪合并，保留原文件备份。"""

import json
from datetime import datetime, timezone
from pathlib import Path

from .paths import PROJECT_ROOT, SESSION_ID, SESSIONS_DIR, trace_dir


def migrate(project: Path, *, keep_legacy: bool = False) -> None:
    sessions = project / SESSIONS_DIR
    traces = sessions.parent / "traces"
    files = list(sessions.glob("*.json"))
    groups = list(traces.iterdir()) if traces.exists() else []
    if not files and not groups:
        print("没有需要迁移的旧记录")
        return

    for base in (sessions, traces):
        if base.resolve() != base.absolute() or any(p.is_symlink() or p.is_junction() for p in base.rglob("*")):
            raise ValueError("数据目录含链接，请检查后再迁移")
    copies = {}
    for source in files:
        if not SESSION_ID.fullmatch(source.stem) or json.loads(source.read_bytes()).get("id") != source.stem:
            raise ValueError("旧会话 ID 与文件名不匹配")
        copies[source] = sessions / source.stem / "session.json"
    for group in groups:
        if not group.is_dir():
            raise ValueError("旧追踪目录异常")
        target = project / trace_dir(group.name)
        for source in group.rglob("*"):
            if source.is_file():
                copies[source] = target / source.relative_to(group)

    # 已复制的文件只核对内容，允许中途停止后继续迁移。
    for source, target in copies.items():
        content = source.read_bytes()
        if source.name == "summary.json" and source.is_relative_to(traces):
            data = json.loads(content)
            data["path"] = target.parent.relative_to(project).as_posix()
            content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                output.write(content)
        if target.read_bytes() != content:
            raise FileExistsError("新旧记录冲突，未覆盖，原文件仍在旧位置")

    if keep_legacy:
        print(f"已复制并校验 {len(copies)} 份文件，旧路径暂时保留")
        return
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = sessions.parent / "backups" / stamp
    (backup / "sessions").mkdir(parents=True)
    for source in files:
        source.rename(backup / "sessions" / source.name)
    if traces.exists():
        traces.rename(backup / "traces")
    print(f"已迁移 {len(files)} 个会话、{len(groups)} 组追踪，原件保留在 {backup.relative_to(project)}")


if __name__ == "__main__":
    migrate(PROJECT_ROOT)
