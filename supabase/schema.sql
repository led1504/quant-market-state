-- A股市场状态分析器 · Supabase 表结构
-- 在 Supabase Dashboard → SQL Editor 里整段执行

create table if not exists public.market_state (
  id          bigint generated always as identity primary key,
  trade_date  date        not null,
  index_code  text        not null,
  index_name  text,
  close       numeric(14, 4),
  drawdown    numeric(8, 4),      -- 百分比，如 -22.95
  vol20       numeric(8, 4),      -- 20日年化波动率，百分比
  regime      text,               -- 如 "C 中回撤(-15~-25%) × 中波"
  payload     jsonb,              -- 完整记录（含 horizons / baseline）
  created_at  timestamptz not null default now(),
  unique (trade_date, index_code)
);

create index if not exists market_state_date_idx
  on public.market_state (trade_date desc);

create index if not exists market_state_code_idx
  on public.market_state (index_code, trade_date desc);

-- ── 权限 ────────────────────────────────────────────────
-- 报告页要能读，所以开 RLS + 允许匿名 select
alter table public.market_state enable row level security;

drop policy if exists "public read" on public.market_state;
create policy "public read"
  on public.market_state
  for select
  using (true);

-- 写入不做 policy：anon key 无法写。
-- GitHub Actions 里配 SUPABASE_KEY 时要用 service_role key（绕过 RLS），
-- 并只放进仓库 Secrets，绝不能提交到代码里。

-- ── 常用查询 ────────────────────────────────────────────
-- 最近一次快照
-- select index_name, close, drawdown, vol20, regime
--   from public.market_state
--  where trade_date = (select max(trade_date) from public.market_state)
--  order by index_code;

-- 某个指数的回撤历史
-- select trade_date, close, drawdown from public.market_state
--  where index_code = 'sh000300' order by trade_date desc limit 120;
