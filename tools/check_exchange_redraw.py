# -*- coding: utf-8 -*-
"""Proves that the Zharr Exchange's remembered rows draw exactly what redrawing everything would.

The panel writes a row's cells, tooltips and cut names only when they change (EX.drawn). This runs the
shipped Lua twice through the same random clicks and changes of the market - once as it is, once with that
memory switched off - and compares every visible part of the panel after every step. A planted fault (a
row that keeps its old stripe) has to be seen, or the run fails.

    py tools/check_exchange_redraw.py [walks] [script.lua]      # default 24 walks of 70 steps, about 35 s

Exit 1 on a difference, a Lua error, a page the walks never opened, or a planted fault that went unseen.
"""
import io
import os
import subprocess
import sys
import tempfile
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview_exchange as P  # noqa: E402

STEPS = 70
# Each place the script skips work it has done before, and the same line doing it every time.
ALWAYS = (
    ("    if EX.drawn[key] == text then return end\n    EX.drawn[key] = text\n    set_tip(", "    set_tip("),
    ("        if EX.drawn[id] == v then return end\n", ""),
    ("                if EX.drawn[id] ~= laid then\n", "                if true then\n"),
    ("    if was and was[1] == sig then\n", "    if false then\n"),
)
PLANT = ('tostring(rl) .. "/" .. shade % 2 .. "/" .. EX.BOX', 'tostring(rl) .. "/" .. EX.BOX')
PAGES = {"trade", "orders", "stats", "offer", "houses", "index", "bonds", "deals", "contracts", "log", "help"}
WALK = r"""
EX.feature = function(k) return not OFF_NOW or OFF_NOW ~= k end
EX.mp_send = function() end
local R = @@SEED@@ * 7919 + 13
local function rnd(n) R = (R * 16807) % 2147483647 return R % n + 1 end
local function shown(c) return c.vis end
local function hashed()
    local h, n = 7, 0
    local function go(c)
        if not shown(c) then return end
        n = n + 1
        local s = table.concat({ c.name, tostring(c.x), tostring(c.y), tostring(c.w), tostring(c.h), tostring(c.states.standard), tostring(c.states.hover),
            tostring(c.img), tostring(c.disabled), tostring(c.tip), tostring(c.shader), tostring(c.takes_clicks) }, "|")
        for i = 1, #s do h = (h * 31 + string.byte(s, i)) % 1000003 end
        for _, k in ipairs(c.order) do go(k) end
    end
    for _, k in ipairs(ROOT.order) do go(k) end
    return n .. ":" .. h
end
local WANT = { btn_buy = 1, btn_sell = 1, row_name = 1, btn_amount = 1, btn_amt_up = 1, btn_amt_down = 1, btn_tithe = 1 }
local function live()
    local t, seen = {}, {}
    local function go(c)
        if not shown(c) then return end
        local s = c.name
        if WANT[s] or EX.tab_mode(s) or EX.sub_slot(s) or EX.TICKET_BTNS[s] or EX.sort_fn(s) then
            -- one in four of the rows' own, or the tabs would hardly be pressed
            if not WANT[s] or rnd(4) == 1 then t[#t + 1] = c end
            if not WANT[s] then t[#t + 1] = c t[#t + 1] = c end
        end
        for _, k in ipairs(c.order) do go(k) end
    end
    for _, k in ipairs(ROOT.order) do go(k) end
    return t
end
local CHANGE = {
    function() for _, r in ipairs(EX.COMMODITIES) do EX.current[r] = EX.neutral_rung() + rnd(9) - 5 EX.history[r] = { rnd(20), rnd(20), rnd(20), EX.current[r] } end end,
    function() local r = EX.COMMODITIES[rnd(#EX.COMMODITIES)] give(r, rnd(700) - 1) end,
    function() local r = EX.COMMODITIES[rnd(#EX.COMMODITIES)] give(r, 0) end,
    function() local h = EX.houses[rnd(#EX.houses)] EX.shares_held[h] = (rnd(3) - 1) * 5 end,
    function() if #EX.deals > 0 then table.remove(EX.deals, rnd(#EX.deals)) end end,
    function() EX.deals[#EX.deals + 1] = { fac = EX.houses[rnd(#EX.houses)], res = EX.COMMODITIES[rnd(#EX.COMMODITIES)], side = rnd(2) == 1 and "buy" or "sell", lots = rnd(9), px = rnd(3000), turn = 1 } end,
    function() EX.log_add(EX.display(EX.COMMODITIES[rnd(#EX.COMMODITIES)]), "Line " .. rnd(999), rnd(3) == 1 and "" or EX.COMMODITIES[rnd(#EX.COMMODITIES)]) end,
    function() for i = 1, 20 do EX.log_add("The Righteous Crusaders of the Shattered Moon", "A long line that has to be cut because it goes on and on and on past the end of its box " .. i, "") end end,
    function() local bad = rnd(4) == 1 and EX.houses[1] or nil EX.refused_by = function(r) return r == EX.COMMODITIES[3] and bad or nil end end,
    function() local shut = rnd(4) == 1 and EX.houses[2] or nil EX.market_closed = function() return shut end end,
    function() local g = EX.houses[rnd(#EX.houses)] local gone = rnd(2) == 1 EX.house_gone = function(h) return gone and h == g end end,
    function() OFF_NOW = ({ "orders", "deep_history", "none" })[rnd(3)] end,
    function() if rnd(2) == 1 then EX.demand_res, EX.demand_tier, EX.demand_due = "res_rom_iron", "hunger", 12 else EX.demand_res = nil end end,
    function() local w = ({ 1600, 1920, 2560 })[rnd(3)] EX.screen = function() return w, w * 9 / 16 end end,
    function() EX.show(false) EX.show(true) end,
}
EX.orders = { { res = "res_rom_iron", side = "b", cmp = "le", rung = 12, qty = 1 }, { res = "res_gems", side = "s", cmp = "ge", rung = 30, qty = 5 } }
EX.getp = (function(g) return function(k, f) if k == EX.SAVE_INTRO then return true end return g(k, f) end end)(EX.getp)
ok("open", EX.show, true)
for i = 1, @@STEPS@@ do
    local what
    if rnd(3) == 1 then
        local k = rnd(#CHANGE)
        what = "change " .. k
        ok(what, CHANGE[k])
        if rnd(2) == 1 then ok("layout", EX.layout) end
        ok("refresh", EX.refresh_panel)
    else
        local t = live()
        local c = t[rnd(#t)]
        what = "click " .. c.name .. " in " .. (c.parent and c.parent.name or "")
        ok(what, EX.click_dispatch, { string = c.name, component = c })
    end
    print("H\t" .. i .. "\t" .. what .. "\t" .. EX.view() .. "\t" .. hashed())
end
"""


def steps_of(job):
    """The H and ERR lines of one walk of one version of the script."""
    seed, path = job
    P.LUA = path.replace("\\", "/")
    P.DRIVER = P.DRIVER if "c.Parent = " in P.DRIVER else P.DRIVER.replace(
        "c.SetDisabled = function", "c.Parent = function() return c.parent end\n    c.SetDisabled = function", 1)
    base = P.HOUSES + P.MADE + P.WORLD + P.HOUSE_WORLD + P.HELD + P.FUNDS
    P.SCENES["walk"] = (base + WALK.replace("@@SEED@@", str(seed)).replace("@@STEPS@@", str(STEPS)), [], "")
    got, real = [], subprocess.run

    def run(*a, **k):
        got.append(real(*a, **k))
        return got[-1]
    P.subprocess.run = run
    try:
        P.snapshot("walk")
    except SystemExit as e:
        return ["ERR\t" + str(e)]
    finally:
        P.subprocess.run = real
    return [l for l in got[0].stdout.splitlines() if l.startswith(("H\t", "ERR"))]


def main(argv):
    walks = next((int(a) for a in argv if a.isdigit()), 24)
    src = io.open(P.LUA, encoding="utf-8").read()
    tested = io.open(next((a for a in argv if not a.isdigit()), P.LUA), encoding="utf-8").read()
    every = src
    for a, b in ALWAYS:
        assert every.count(a) == 1, "the script no longer has %r" % a
        every = every.replace(a, b)
    assert src.count(PLANT[0]) == 1, "the script no longer has %r" % PLANT[0]
    with tempfile.TemporaryDirectory() as tmp:
        paths = {}
        for name, text in (("tested", tested), ("every", every), ("planted", src.replace(*PLANT))):
            paths[name] = os.path.join(tmp, name + ".lua")
            io.open(paths[name], "w", encoding="utf-8", newline="").write(text)
        jobs = [(s, paths[v]) for s in range(1, walks + 1) for v in ("tested", "every")]
        jobs += [(s, paths["planted"]) for s in (1, 2)]
        with Pool(min(8, os.cpu_count() or 1)) as pool:
            got = pool.map(steps_of, jobs, chunksize=1)
    fails, pages = [], set()
    for s in range(walks):
        a, b = got[2 * s], got[2 * s + 1]
        pages |= {l.split("\t")[3] for l in a if l.startswith("H")}
        fails += ["walk %d: %s" % (s + 1, l[:300]) for l in a if l.startswith("ERR")][:2]
        diff = next((x for x, y in zip(a, b) if x != y), None if len(a) == len(b) else "a different number of steps")
        if diff:
            fails.append("walk %d draws something else than a full redraw after: %s" % (s + 1, diff[:200].replace("\t", " ")))
    if walks >= 24 and PAGES - pages:
        fails.append("the walks never opened " + ", ".join(sorted(PAGES - pages)))
    if any(got[2 * walks + i] == got[2 * i] for i in range(min(2, walks))):
        fails.append("a row that keeps its old stripe was not noticed, so a clean run proves nothing")
    for f in fails:
        print("FAIL", f)
    print("%s: %d walks, %d steps, %d pages" % ("FAILED" if fails else "ok", walks, walks * STEPS, len(pages)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
