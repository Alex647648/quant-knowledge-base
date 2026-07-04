# -*- coding: utf-8 -*-
"""六区制蒙特卡洛实验（对应 05-实践案例/案例-六区制蒙特卡洛实验.md）
用法（在任意位置运行）:
    python3 mc_区制实验脚本.py trend chop chop2 crashV slowbear rw
    可选环境变量: STRATEGY_DIR=策略目录(默认取本脚本相对路径 ../../cn-stock)
                 TRADING_DAYS=年化交易日数(默认244, A股口径; 美股用252, 见[CAGR年化收益率]卡)
"""
import sys, os
from pathlib import Path
import numpy as np, pandas as pd

_default = Path(__file__).resolve().parents[2] / "cn-stock"   # Quant/cn-stock
STRATEGY_DIR = os.environ.get("STRATEGY_DIR", str(_default))
if not Path(STRATEGY_DIR).exists():
    sys.exit(f"策略目录不存在: {STRATEGY_DIR}（用环境变量 STRATEGY_DIR 指定）")
sys.path.insert(0, STRATEGY_DIR)
import strategy, config

TRADING_DAYS = int(os.environ.get("TRADING_DAYS", 244))  # 年化口径, 跨市场复用时务必改
N_DAYS, COST = 2440, 10/1e4  # 10年, 单边10bp
SYMS = list(config.POOL); CASH = config.CASH

def gen(regime, seed):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-01", periods=N_DAYS)
    n = N_DAYS; data = {}
    if regime == "trend":      # 持续趋势市: 慢区制漂移
        for i, s in enumerate(SYMS):
            seg = 100 + 40*(i % 3)
            drift = np.repeat(rng.choice([-1,1], size=n//seg+1), seg)[:n] * 0.0006
            data[s] = np.exp(np.cumsum(drift + rng.normal(0, 0.010, n)))
    elif regime == "chop2":  # 温和震荡: 半衰期60天+2%年漂移
        for i, s in enumerate(SYMS):
            x = np.zeros(n); th = np.log(2)/60
            eps = rng.normal(0, 0.010, n)
            for t in range(1, n): x[t] = x[t-1]*(1-th) + eps[t]
            data[s] = np.exp(x + 0.00008*np.arange(n))
    elif regime == "chop":     # 震荡市: OU均值回复(半衰期~15天)
        for i, s in enumerate(SYMS):
            x = np.zeros(n); th = np.log(2)/15
            eps = rng.normal(0, 0.010, n)
            for t in range(1, n): x[t] = x[t-1]*(1-th) + eps[t]
            data[s] = np.exp(x + 0.00005*np.arange(n))
    elif regime == "crashV":   # 牛市->快崩-35%->V型反转
        common = np.zeros(n)
        c0 = int(n*0.55)
        common[:c0] = 0.0004
        common[c0:c0+40] = np.log(0.65)/40
        common[c0+40:c0+100] = np.log(1/0.65)/60 * 0.9
        common[c0+100:] = 0.0004
        for i, s in enumerate(SYMS):
            beta = 1.0 if i < 5 else -0.2   # 后3资产(债/金类)低/负暴露
            data[s] = np.exp(np.cumsum(beta*common + rng.normal(0.0001, 0.010, n)))
    elif regime == "slowbear": # 慢熊: 300天阴跌-40%后缓慢恢复(2008型)
        common = np.zeros(n); c0 = int(n*0.45)
        common[:c0] = 0.0004
        common[c0:c0+300] = np.log(0.60)/300
        common[c0+300:] = 0.0005
        for i, s in enumerate(SYMS):
            beta = 1.0 if i < 5 else -0.15
            data[s] = np.exp(np.cumsum(beta*common + rng.normal(0.0001, 0.010, n)))
    else:                      # rw: 无漂移随机游走
        for s in SYMS:
            data[s] = np.exp(np.cumsum(rng.normal(0, 0.010, n)))
    data[CASH] = np.exp(np.cumsum(np.full(n, 0.00008)))
    return pd.DataFrame(data, index=idx) * 100

def fast_bt(prices):
    rets = prices.pct_change().fillna(0)
    rdays = strategy.rebalance_dates(prices.index)
    syms = SYMS + [CASH]
    w = pd.Series(0.0, index=syms); w[CASH] = 1.0
    W = pd.DataFrame(0.0, index=prices.index, columns=syms)
    cost_ser = pd.Series(0.0, index=prices.index)
    pos = list(prices.index)
    for d in rdays:
        if d not in prices.index: continue
        i = pos.index(d)
        if i+1 >= len(pos) or i < 130: continue
        tw = strategy.select(prices.iloc[:i+1], asof=d)
        new = pd.Series(0.0, index=syms)
        for k, v in tw.items(): new[k] = v
        cost_ser.iloc[i+1] = (new - w).abs().sum()/2 * 2 * COST
        W.iloc[i+1:] = new.values
        w = new
    port = (W.shift(0) * rets).sum(axis=1) - cost_ser
    bh = rets[SYMS].mean(axis=1)  # 等权买入持有(不含成本,对基准有利)
    return port, bh

def stats(r):
    nav = (1+r).cumprod()
    yrs = len(r)/TRADING_DAYS
    cagr = nav.iloc[-1]**(1/yrs)-1
    dd = (nav/nav.cummax()-1).min()
    return cagr, dd

regimes = sys.argv[1:]
for reg in regimes:
    res = []
    for seed in range(15):
        p = gen(reg, seed)
        port, bh = fast_bt(p)
        c1, d1 = stats(port); c2, d2 = stats(bh)
        res.append((c1, d1, c2, d2))
    a = np.array(res)
    win = (a[:,0] > a[:,2]).mean()
    ddwin = (a[:,1] > a[:,3]).mean()
    print(f"[{reg:6s}] 策略CAGR {a[:,0].mean():+.2%} vs 基准 {a[:,2].mean():+.2%} | "
          f"胜率 {win:.0%} | 策略MaxDD {a[:,1].mean():.2%} vs 基准 {a[:,3].mean():.2%} | 回撤更浅占比 {ddwin:.0%}")
