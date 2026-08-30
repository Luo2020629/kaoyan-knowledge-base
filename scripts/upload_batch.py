# -*- coding: utf-8 -*-
"""批量上传文件到资料库指定目录。
用法: python upload_batch.py <上传清单文件> <space_id> <parent_id>
token 从环境变量 LIB_TOKEN 读取（不落地）。
"""
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

UPLOADER = r"C:/Users/Lenovo/.workbuddy/plugins/cache/workbuddy-builtin/skill-library/0.5.9/drive/upload_drive_file.py"


def main():
    list_file, space_id, parent_id = sys.argv[1], sys.argv[2], sys.argv[3]
    token = os.environ.get("LIB_TOKEN", "")
    if not token:
        print("缺少 LIB_TOKEN")
        return 1
    paths = [p.strip() for p in open(list_file, encoding="utf-8") if p.strip()]
    ok = fail = skip = 0
    for i, path in enumerate(paths, 1):
        if not os.path.exists(path):
            print(f"  [{i}/{len(paths)}] 跳过（不存在）: {os.path.basename(path)}")
            skip += 1
            continue
        name = os.path.basename(path)
        r = subprocess.run(
            [sys.executable, UPLOADER, "--token-stdin", path,
             "--space-id", space_id, "--parent-id", parent_id,
             "--file-name", name],
            input=token, capture_output=True, text=True, encoding="utf-8", timeout=600)
        out = (r.stdout or "") + (r.stderr or "")
        if "KS_DRIVE_UPLOAD_OK" in out:
            ok += 1
            print(f"  [{i}/{len(paths)}] OK: {name} ({os.path.getsize(path)/1024:.0f}KB)", flush=True)
        elif "duplicated" in out.lower() or "已存在" in out:
            print(f"  [{i}/{len(paths)}] 已存在: {name}", flush=True)
            ok += 1
        else:
            fail += 1
            print(f"  [{i}/{len(paths)}] 失败: {name} -> {out.strip()[:120]}", flush=True)
        time.sleep(0.3)
    print(f"\n完成: 成功 {ok}, 失败 {fail}, 跳过 {skip}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
