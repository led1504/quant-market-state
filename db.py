# -*- coding: utf-8 -*-
"""
Supabase 上传（可选）
====================

配置方式（二选一）：
  1. 环境变量  SUPABASE_URL / SUPABASE_KEY
  2. 仓库根目录放 .env（不要提交），格式同上

没配就静默跳过，不影响本地运行。这是故意的——管道首先要能在任何机器上跑通，
上传只是加分项。

表结构见 supabase/schema.sql。
"""
import os

TABLE = "market_state"


def _load_env():
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_KEY", "").strip()
    if url and key:
        return url, key
    # 兜底：读 .env
    here = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(here, ".env")
    if os.path.exists(env_path):
        for line in open(env_path, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "SUPABASE_URL":
                url = v.strip().strip('"').strip("'").rstrip("/")
            elif k.strip() == "SUPABASE_KEY":
                key = v.strip().strip('"').strip("'")
    return (url, key) if url and key else ("", "")


def _row(r):
    return {
        "trade_date": r["last_date"],
        "index_code": r["code"],
        "index_name": r["name"],
        "close": r["close"],
        "drawdown": r["drawdown"],
        "vol20": r["vol20_annual"],
        "regime": r["state"],
        "payload": r,
    }


def upload(indices, verbose=True):
    """把一批指数记录 upsert 进 Supabase。返回写入条数，未配置则返回 0。"""
    url, key = _load_env()
    if not url or not key:
        if verbose:
            print("[db] 未配置 SUPABASE_URL / SUPABASE_KEY，跳过上传（本地 JSON 已写出）")
        return 0

    try:
        import requests
    except ImportError:
        print("[db] 缺少 requests，跳过上传")
        return 0

    rows = [_row(r) for r in indices]
    endpoint = f"{url}/rest/v1/{TABLE}?on_conflict=trade_date,index_code"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        # merge-duplicates = upsert；return=minimal 不回传数据
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }
    try:
        resp = requests.post(endpoint, json=rows, headers=headers, timeout=30)
    except Exception as e:
        print(f"[db] 上传失败（网络）: {type(e).__name__}: {e}")
        return 0

    if resp.status_code in (200, 201, 204):
        if verbose:
            print(f"[db] 已写入 {len(rows)} 行 → {TABLE}")
        return len(rows)

    print(f"[db] 上传失败 HTTP {resp.status_code}: {resp.text[:300]}")
    if resp.status_code == 404:
        print("[db] 提示：表不存在，先在 Supabase SQL Editor 执行 supabase/schema.sql")
    elif resp.status_code in (401, 403):
        print("[db] 提示：key 无写权限，检查 RLS 策略或换 service_role key")
    return 0
