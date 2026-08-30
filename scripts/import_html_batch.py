# -*- coding: utf-8 -*-
"""批量导入 HTML 到资料库指定目录（page 类型）。
用法: python import_html_batch.py <html清单文件> <space_id> <parent_id>
"""
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

IMPORTER = r"C:/Users/Lenovo/.workbuddy/plugins/cache/workbuddy-builtin/skill-library/0.5.9/page/import_html.py"


def main():
    list_file, space_id, parent_id = sys.argv[1], sys.argv[2], sys.argv[3]
    token = os.environ.get("LIB_TOKEN", "")
    if not token:
        print("缺少 LIB_TOKEN")
        return 1
    paths = [p.strip() for p in open(list_file, encoding="utf-8") if p.strip()]
    ok = fail = 0
    for i, path in enumerate(paths, 1):
        if not os.path.exists(path):
            print(f"  [{i}] 跳过: {path}")
            continue
        name = os.path.basename(path)
        r = subprocess.run(
            [sys.executable, IMPORTER, "--token-stdin", path,
             "--space-id", space_id, "--parent-id", parent_id,
             "--file-name", name],
            input=token, capture_output=True, text=True, encoding="utf-8", timeout=900)
        out = (r.stdout or "") + (r.stderr or "")
        if "KS_IMPORT_OK" in out:
            ok += 1
            print(f"  [{i}/{len(paths)}] OK: {name} ({os.path.getsize(path)/1024:.0f}KB)", flush=True)
        else:
            fail += 1
            print(f"  [{i}/{len(paths)}] 失败: {name} -> {out.strip()[:150]}", flush=True)
        time.sleep(0.5)
    print(f"\n完成: 成功 {ok}, 失败 {fail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
