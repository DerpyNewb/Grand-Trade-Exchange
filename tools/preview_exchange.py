# -*- coding: utf-8 -*-
"""Render the Zharr Exchange panel to PNGs with the game shut.

WHAT IS REAL AND WHAT IS NOT. The positions, the text, the greyed buttons and the tooltips are
the SHIPPED Lua's own: this runs zzz_derpy_chd_exchange.lua under Lua 5.1 against fake UI
components that CreateComponent builds from our .twui.xml files, calls the real
EX.build_panel, EX.layout and EX.refresh_panel, and reads back what they left on screen. The
Log scene's lines are written by the real EX.charge_carry, EX.apply_offer, EX.fire_demand and
EX.bulk_trade, not typed here. The ART is CA's, drawn by TWUI Studio's rasteriser (the same one
preview_guilds_panel.py uses).

Text is drawn and measured in the game's own fonts (tools/read_cuf.py), so a line cut short here is
cut short in game, and a line wider than its box is reported.

What is approximate: a greyed button is drawn from the shader EX.set_off asks for (set_greyscale_t0 and its
two values), which is CA's documented effect and not a capture of the game's own render; the
HUD opener sits where the game would never put it, beside its tooltip. The
world is a demo - supply, prices and holdings are set by the scene, the faction is a stub.

    py tools/preview_exchange.py [scene ...]  # .skilltree_cache/ui_preview/ex_<scene>.png, one per scene
    py tools/preview_exchange.py --edge       # the awkward cases instead: empty pages, switches off, huge numbers
    py tools/preview_exchange.py --large      # MCT's Large size on 1920x1080; --screen 2560x1440 for another screen
    py tools/preview_exchange.py --selftest   # every scene ran clean, fits its boxes and drew what it is for

Any cm: / common. member the Lua reached that the stub does not define is answered with a
no-op and NAMED in the output, so a scene that silently lost a game call says so.
"""
import concurrent.futures
import functools
import io
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import preview_guilds_panel as PG                                    # noqa: E402
import read_cuf                                                      # noqa: E402

LUA = os.path.join(ROOT, "Modding Files", "pack", "script", "campaign", "mod",
                   "zzz_derpy_chd_exchange.lua")
LUA_EXE = r"C:\Program Files (x86)\Lua\5.1\lua.exe"
PREFIX = "derpy_chd_exchange_"
FILES = {"panel": PREFIX + "panel.twui.xml", "row": PREFIX + "row.twui.xml", "card": PREFIX + "card.twui.xml",
         "head": "derpy_chd_ex_head.twui.xml", "button": PREFIX + "button.twui.xml",
         "list": "derpy_chd_ex_list.twui.xml", "sp": "derpy_chd_ex_sp.twui.xml"}
# What a CreateComponent path is, by the part of it that says so.
KINDS = {"exchange_panel": "panel", "exchange_row": "row", "exchange_card": "card", "ex_head": "head",
         "ex_list": "list", "ex_sp": "sp"}
SCREEN = (1600, 900)
SUFFIX = ""          # "_large" under --large


def set_large():
    """--large: MCT's Large panel size on a 1920x1080 screen, drawn from the _large files."""
    global SCREEN, SUFFIX
    import gen_exchange_ui as U
    SUFFIX = U.LARGE_SUFFIX
    for k in ("panel", "row", "card", "head"):
        FILES[k] = FILES[k].replace(".twui.xml", SUFFIX + ".twui.xml")
    SCREEN = (1920, 1080)


FONT = "C:/Windows/Fonts/segoeui.ttf"
FONT_B = "C:/Windows/Fonts/seguisb.ttf"

DRIVER = r"""
local TREES = @@TREES@@
local SAVED, STUBBED = {}, {}
TURN = 10
TREASURY = { player = 60000 }
POOL = {}
local function stub_rest(t, what)
    return setmetatable(t, { __index = function(_, k)
        STUBBED[what .. k] = true
        return function() end
    end })
end
-- DEMO HOUSES for the Houses scene: real faction keys, answered by the same stub.
DEMO_HOUSES = { "wh3_dlc23_chd_legion_of_azgorh", "wh3_dlc23_chd_zhatan", "wh3_dlc23_chd_minor_faction",
                "wh_main_dwf_dwarfs", "wh_main_emp_empire", "wh3_main_ogr_goldtooth" }
HOUSE = {}
-- THEIR SCREEN NAMES, as the loc would give them; anything else still reads as empty.
DEMO_NAMES = { wh3_dlc23_chd_legion_of_azgorh = "Legion of Azgorh", wh3_dlc23_chd_zhatan = "The Black Fortress",
               wh3_dlc23_chd_minor_faction = "Uzkulak", wh_main_dwf_dwarfs = "Karaz-a-Karak",
               wh_main_emp_empire = "Reikland", wh3_main_ogr_goldtooth = "Goldtooth" }
local function faction(k)
    return stub_rest({
        name = function() return k end,
        -- A COVERED RACE, so the Offerings tab and the tithe are live the way a Chaos Dwarf
        -- player sees them. Uncovered, both are locked and the patron is "The altar".
        culture = function() return PREVIEW_CULTURE or "wh3_dlc23_chd_chaos_dwarfs" end,
        is_null_interface = function() return false end,
        is_dead = function() return false end,
        flag_path = function() return "ui\\flags\\" .. (HOUSE[k] and k or "wh3_dlc23_chd_astragoth") end,
        treasury = function() return TREASURY[k] or 0 end,
        at_war_with = function() return false end,
        allied_with = function() return false end,
        military_allies_with = function() return false end,
        is_vassal_of = function() return false end,
        trade_agreement_with = function() return false end,
        non_aggression_pact_with = function() return false end,
        diplomatic_standing_with = function() return 0 end,
        is_human = function() return k == "player" end,
        pooled_resource_manager = function() return { resource = function(_, key)
            return { is_null_interface = function() return false end,
                     value = function() return POOL[key] or 0 end }
        end } end,
    }, "faction:")
end
cm = stub_rest({
    add_first_tick_callback = function() end,
    add_loading_game_callback = function() end,
    add_saving_game_callback = function() end,
    callback = function() end,
    set_saved_value = function(_, k, v) SAVED[k] = v end,
    get_saved_value = function(_, k) return SAVED[k] end,
    get_local_faction_name = function() return "player" end,
    get_faction = function(_, k) if k == "player" or HOUSE[k] then return faction(k) end return false end,
    turn_number = function() return TURN end,
    model = function() return { turn_number = function() return TURN end } end,
    random_number = function() return 1 end,
    treasury_mod = function(_, k, n) TREASURY[k] = (TREASURY[k] or 0) + n end,
    faction_add_pooled_resource = function(_, _f, key, _why, n) POOL[key] = (POOL[key] or 0) + n end,
}, "cm:")
common = stub_rest({ get_localised_string = function(k)
    return DEMO_NAMES[string.gsub(k, "^factions_screen_name_", "")] or "" end }, "common.")
core = { add_listener = function() end, get_ui_root = function() return ROOT end }
function out() end

local ALL, build = {}, nil
local WIDTHS = @@WIDTHS@@
local function text_w(font, s)
    local f, w = WIDTHS[font] or WIDTHS.body_12, 0
    s = string.gsub(s, "%[%[.-%]%]", "")
    for i = 1, #s do
        local a, b = string.byte(s, i), string.byte(s, i + 1) or 32
        w = w + ((f.pair[a] or {})[b] or f.one[a] or f.one[63])
    end
    return w
end
local function comp(name, parent, xid, kind)
    kind = kind or (parent and parent.kind) or "panel"
    local node = kind .. "/" .. (xid or name)
    local c = { name = name, xid = node, kind = kind, x = 0, y = 0, vis = true, kids = {}, order = {},
                parent = parent, states = { standard = "" }, cur = "standard" }
    -- A PARENT CARRIES ITS CHILDREN, as the engine does (measured 2026-10-02); the scroll poll
    -- moves rows_holder alone and every row goes with it.
    c.MoveTo = function(_, x, y)
        local dx, dy = x - c.x, y - c.y
        local function shift(k) k.x, k.y = k.x + dx, k.y + dy for _, g in ipairs(k.order) do shift(g) end end
        shift(c)
    end
    c.SetProperty = function(_, k, v) c.props = c.props or {}; c.props[k] = v end
    c.Layout = function() end
    c.Address = function() return c end
    local function unlink()
        local p = c.parent
        if not p then return end
        p.kids[c.name] = nil
        for i, k in ipairs(p.order) do if k == c then table.remove(p.order, i) break end end
    end
    c.Adopt = function(_, k)
        local p = k.parent
        if p then
            p.kids[k.name] = nil
            for i, o in ipairs(p.order) do if o == k then table.remove(p.order, i) break end end
        end
        k.parent = c
        c.kids[k.name] = k
        c.order[#c.order + 1] = k
    end
    c.Destroy = function() unlink() c.dead = true end
    c.Position = function() return c.x, c.y end
    c.Dimensions = function() return c.w or (TREES.size[node] or {100})[1], c.h or (TREES.size[node] or {0, 30})[2] end
    c.Bounds = c.Dimensions
    c.SetVisible = function(_, v) c.vis = v and true or false end
    c.Visible = function() return c.vis end
    c.SetStateText = function(_, t) c.states[c.cur] = t end
    c.GetStateText = function() return c.states[c.cur] end
    c.SetTooltipText = function(_, t) c.tip = t end
    c.SetInteractive = function(_, v) c.takes_clicks = v and true or false end
    c.SetDisabled = function(_, v) c.disabled = v and true or false end
    c.ShaderTechniqueSet = function(_, sh, all) c.shader, c.shader_all = sh, all end
    c.ShaderVarsSet = function(_, a, b) c.svars = { a or 0, b or 1 } end
    c.SetImagePath = function(_, p) c.img = p end
    c.SetCanResizeWidth = function() end
    c.SetCanResizeHeight = function() end
    c.Resize = function(_, w, h) c.w, c.h = w, h end
    c.SetState = function(_, st) c.cur = st end
    c.CurrentState = function() return c.cur end
    c.Id = function() return c.name end
    c.TextDimensionsForText = function(_, t) return text_w(TREES.font[node], t), 16 end
    c.ChildCount = function() return #c.order end
    c.Find = function(_, j) return c.order[j + 1] end
    c.CreateComponent = function(_, n, file)
        if c.kids[n] then return end
        local which
        for part, k in pairs({ @@KINDS@@ }) do
            if file and string.find(file, part, 1, true) then which = k end
        end
        local k = comp(n, c, which and TREES[which][1] or n, which)
        if which then for _, sub in ipairs(TREES[which][2]) do build(sub, k) end end
    end
    if parent then parent.kids[name] = c; parent.order[#parent.order + 1] = c end
    ALL[#ALL + 1] = c
    return c
end
build = function(node, parent)
    local c = comp(node[1], parent)
    for _, sub in ipairs(node[2]) do build(sub, c) end
end
ROOT = comp("root")
function find_uicomponent(from, name)
    if from == nil then return nil end
    if from.name == name then return from end
    if from.kids and from.kids[name] then return from.kids[name] end
    for _, k in ipairs(from.order or {}) do
        local hit = find_uicomponent(k, name)
        if hit then return hit end
    end
    return nil
end
function is_uicomponent(c) return type(c) == "table" and c.MoveTo ~= nil end
function UIComponent(c) return c end

dofile([[@@LUA@@]])
EX.store = SAVED
EX.screen = function() return @@SW@@, @@SH@@ end
EX.place_button = function() end
-- MCT's panel size: "normal" unless --large.
EX.mct_raw = (function(raw)
    return function(k) if k == "ui_size" then return "@@SIZE@@" end return raw(k) end
end)(EX.mct_raw)
local OPENER = comp(EX.BUTTON, ROOT)
local function give(res, n) POOL[EX.hold_key(res)] = n end
-- 5.1's xpcall takes no arguments for f, hence the closure.
local function ok(tag, f, ...)
    local args = { ... }
    local good, err = xpcall(function() return f(unpack(args)) end, debug.traceback)
    if not good then print("ERR\t" .. tag .. "\t" .. string.gsub(tostring(err), "[\t\n]+", " | ")) end
end

-- NOTHING ON SCREEN THE PAGE DOES NOT NAME. EX.layout hides every part its table leaves out, and any draw that then
-- writes to one shows it again, at whatever place the last page left it.
local function leaks(tag)
    local panel, named = EX.panel(), {}
    for _, e in ipairs(EX.panel_layout()) do named[e[1]] = true end
    for _, k in ipairs(panel and panel.order or {}) do
        if k.vis and not named[k.name] and k.name ~= EX.LIST then
            print("ERR\t" .. tag .. "\t" .. k.name .. " is on screen and " .. EX.view() .. " does not place it")
        end
    end
    local holder = find_uicomponent(ROOT, "rows_holder")
    for i, key in ipairs(EX.mode_instruments()) do
        local row, cells = EX.row(holder, key), {}
        for _, e in ipairs(EX.row_layout(key)) do cells[e[1]] = true end
        -- The stockpile's pieces are two bars laid over `pips`, wherever a page has it.
        if cells.pips then cells.bar_a, cells.bar_g = true, true end
        for _, k in ipairs(row and row.order or {}) do
            if k.vis and not cells[k.name] then
                print("ERR\t" .. tag .. "\t" .. row.name .. "/" .. k.name .. " is on screen and " .. EX.view()
                      .. " does not place it")
            end
        end
    end
end
-- EVERY PAGE FROM EVERY OTHER, twice over, checked after each.
local function tour()
    local pages = {}
    for _, m in ipairs(EX.MODES) do pages[#pages + 1] = { m } end
    pages[#pages + 1] = { EX.MODE_INTRO }
    for i = 2, 3 do pages[#pages + 1] = { EX.MODE_TRADE, "trade_page", i } end
    pages[#pages + 1] = { EX.MODE_HOUSES, "house_page", EX.HOUSE_INDEX_PAGE }
    pages[#pages + 1] = { EX.MODE_HOUSES, "house_page", EX.HOUSE_BONDS_PAGE }
    pages[#pages + 1] = { EX.MODE_DEALS, "deal_page", 2 }
    local function go(p)
        EX.trade_page, EX.house_page, EX.deal_page = 1, 1, 1
        EX.mode = p[1]
        if p[2] then EX[p[2]] = p[3] end
        ok("layout", EX.layout)
        ok("refresh", EX.refresh_panel)
        return p[1] .. (p[2] and " " .. p[3] or "")
    end
    for _, a in ipairs(pages) do
        for _, b in ipairs(pages) do
            local from = go(a)
            local to = go(b)
            leaks(from .. " to " .. to)
        end
    end
    go(pages[1])
end

-- A DEMO WORLD: output per turn, a price on each good, twelve turns of history for the
-- sparklines. Deterministic, so two runs draw the same picture.
for i, res in ipairs(EX.COMMODITIES) do
    EX.supply = EX.supply or {}
    EX.supply[res] = 2 + (i * 7) % 23
    EX.current[res] = EX.neutral_rung() + ((i * 5) % 11) - 5
    local h = {}
    for t = 1, 12 do h[t] = EX.current[res] + math.floor(3 * math.sin(i + t / 2)) end
    EX.history[res] = h
end

@@PRE@@
ok("bind_race", EX.bind_race)
print("build", pcall(EX.build_panel))
@@SCENE@@

leaks("the scene")

local function shown(c)
    while c do if not c.vis then return false end c = c.parent end
    return true
end
local function esc(s) return (string.gsub(tostring(s or ""), "[\t\n]", " ")) end
-- THE HANDLE'S LENGTH IS THE ENGINE'S, not the Lua's: VSliderHandle sizes it to the fraction
-- of the list on screen, never below min_size. Emulated here so the picture shows a real bar.
do
    local list = find_uicomponent(ROOT, EX.LIST)
    local vs = list and find_uicomponent(list, "vslider")
    local hd = vs and find_uicomponent(vs, "handle")
    if hd and vs.h then
        local _, total = EX.slots(EX.mode_instruments())
        hd.w, hd.h = EX.SLIDER_W, math.max(39, math.floor(vs.h * math.min(1, EX.list_room() / math.max(total, 1))))
    end
end
-- list_clip CLIPS ITS CHILDREN: every row is drawn whole under rows_holder, most of them below
-- the window, so each component carries the clip rectangle it must be cut to.
local function emit(c, depth, clip)
    if not shown(c) then return end
    print(table.concat({ "C", depth, c.xid, c.name, c.x, c.y, tostring(c.w), tostring(c.h),
        esc(c.states.standard), esc(c.img), tostring(c.disabled), esc(c.tip),
        c.parent and c.parent.name or "", tostring(c.shader),
        c.svars and (c.svars[1] .. "," .. c.svars[2]) or "", clip or "", tostring(c.takes_clicks),
        esc(c.states.hover) }, "\t"))
    if c.name == "list_clip" then
        local w, h = c:Dimensions()
        clip = table.concat({ c.x, c.y, w, h }, ",")
    end
    for _, k in ipairs(c.order) do emit(k, depth + 1, clip) end
end
for _, k in ipairs(ROOT.order) do if k ~= OPENER then emit(k, 0) end end
print("OPENER\t" .. esc(EX.button_tip()))
local s = {}
for k in pairs(STUBBED) do s[#s + 1] = k end
table.sort(s)
print("STUBBED\t" .. table.concat(s, ","))
"""

# A scene's Lua before this line runs BEFORE EX.build_panel, as game init does (a join of
# Resource Overhaul's goods must precede the rows being made); the rest runs after.
BUILD = "-- build_panel --"

# Each scene: its Lua, then the callouts to draw as (row component or "", cell, side).
HOUSES = r"""
for i, k in ipairs(DEMO_HOUSES) do HOUSE[k] = true end
EX.houses = DEMO_HOUSES
"""
WORLD = r"""
EX.war_index = 0.18
local want = { res_rom_iron = 3, res_rom_timber = 2, res_rom_wine = -3, res_dyes = -2 }
EX.world_appetite = function(r) return want[r] or 0 end
EX.appetite_shift = function(r) return want[r] or 0 end
"""
HOUSE_WORLD = r"""
EX.holds_capital = function() return true end
for i, h in ipairs(DEMO_HOUSES) do
    EX.current[h] = EX.neutral_rung() + ((i * 5) % 11) - 4
    local t = {}
    for n = 1, 12 do t[n] = EX.current[h] + math.floor(3 * math.sin(i * 2 + n / 3) - 3 * math.sin(i * 2 + 4)) end
    EX.history[h] = t
end
EX.shares_held[DEMO_HOUSES[1]], EX.shares_held[DEMO_HOUSES[4]] = 25, 10
"""
# RESOURCE OVERHAUL INSTALLED: its goods join by loc name, so the goods list runs to 54 and scrolls.
RO = r"""
common.get_localised_string = function(k)
    return string.find(k, "resources_onscreen_text_", 1, true) and "x" or "" end
EX.mr_joined = nil
ok("join_ro", EX.join_more_resources)
for i, res in ipairs(EX.COMMODITIES) do
    if not EX.history[res] then
        EX.supply[res] = 1 + (i * 5) % 17
        EX.current[res] = EX.neutral_rung() + ((i * 3) % 9) - 4
        local h = {}
        for t = 1, 12 do h[t] = EX.current[res] + math.floor(2 * math.cos(i + t / 3)) end
        EX.history[res] = h
    end
end
"""
FUNDS = r"""
EX.house_gone = function() return false end
EX.culture_cache = { player = "wh3_dlc23_chd_chaos_dwarfs" }
for i, h in ipairs(DEMO_HOUSES) do EX.culture_cache[h] = i <= 3 and "wh3_dlc23_chd_chaos_dwarfs" or "zz" end
EX.human_list = nil
ok("sync", EX.index_sync, true)
"""
CHART = r"""
EX.selected = "res_rom_iron"
EX.deep = EX.deep or {}
EX.deep["res_rom_iron"] = {}
-- PRICE TIERS, not gold: the chart converts each one through the price ladder.
for t = 1, 40 do EX.deep["res_rom_iron"][t] = EX.neutral_rung() + math.floor(7 * math.sin(t / 5) + t / 8) end
EX.trade_page = 2
"""
HELD = r"""
give("res_rom_iron", 340)                 -- between stockpile levels 2 and 3
give("res_gems", 4)                       -- under one lot: Sell greys
give("res_rom_timber", 25)
give("res_spices", 110)
"""
AT_WAR = r"""
EX.market_closed = function() return DEMO_HOUSES[1] end
"""
EMPTY_SWITCH = r"""
EX.snap = {}
"""
MADE = "\n-- build_panel --\n"


def draw(mode):
    return 'EX.mode = EX.MODE_%s\nok("layout", EX.layout)\nok("refresh", EX.refresh_panel)\n' % mode


# Each scene: its Lua, then the callouts to draw as (row component or "", cell, side), then what it shows.
SCENES = {
    "offer": (r"""
give("res_rom_iron", 120)                 -- a tithe of 90 is due and can be paid
give("res_gems", 45)                      -- an offering's favour still running
give("res_rom_timber", 40)                -- enough for an offering
give("res_rom_wine", 12)                  -- not enough
EX.offer_until = { res_gems = 13 }
EX.demand_res, EX.demand_tier, EX.demand_due = "res_rom_iron", "hunger", 12
""" + draw("OFFER"), [], "Offerings, a tithe of Iron due, favour running on Gems, Timber ready"),
    "trade": (RO + MADE + WORLD + HELD + "EX.deals = { {}, {}, {} }\n" + draw("TRADE"), [("rom_iron", "row_hold", "right")],
              "Trade with Resource Overhaul's goods, Held tooltip on Iron, Sell greyed on Gems (4 held, a lot is 10)"),
    "trade_own": (WORLD + HELD + draw("TRADE"), [], "Trade, the Exchange's own nineteen goods"),
    "stats": (WORLD + r"""
for i, k in ipairs(DEMO_HOUSES) do HOUSE[k] = true end
EX.top_holder = function(r)
    for i, c in ipairs(EX.COMMODITIES) do
        if c == r then return DEMO_HOUSES[(i * 5) % 6 + 1], math.max(1, math.floor(EX.supply[r] * (0.22 + ((i * 13) % 50) / 100))) end
    end
end
EX.premium = function(r)
    for i, c in ipairs(EX.COMMODITIES) do if c == r then return ((i * 13) % 50) / 4 end end
end
""" + draw("STATS"), [], "Ownership: who makes each good, and their share"),
    "chart": (HELD + CHART + draw("TRADE"), [], "Trade, Chart page: one good's price over the last forty turns"),
    "orders": (HELD + r"""
EX.orders = { { res = "res_gems", side = "b", cmp = "le", rung = 16 }, { res = "res_gems", side = "b", cmp = "le", rung = 14, qty = 25 },
              { res = "res_dyes", side = "s", cmp = "ge", rung = 30 }, { res = "res_rom_iron", side = "s", cmp = "ge", rung = 27 } }
EX.trade_page = 3
""" + draw("TRADE"), [], "Trade, Orders page: standing orders filled as a turn starts"),
    "intro": (draw("INTRO"), [], "The first-open introduction, Chaos Dwarfs"),
    # THE LONGEST RACE SENTENCE is the Druchii's.
    "intro_def": ('PREVIEW_CULTURE = "wh2_main_def_dark_elves"' + MADE + draw("INTRO"), [], "The first-open introduction, Druchii"),
    "help": (draw("HELP"), [], "The guide"),
    "houses": (HOUSES + MADE + HOUSE_WORLD + draw("HOUSES"), [], "Houses"),
    "funds": (HOUSES + MADE + HOUSE_WORLD + FUNDS + 'ok("units", EX.set_index_units, 20)\nEX.house_page = EX.HOUSE_INDEX_PAGE\n'
              + draw("HOUSES"), [("idx", "row_hold", "right")], "Funds: the house index and the goods funds, and what is in one"),
    "deals": (HOUSES + r"""
EX.deals = { { fac = DEMO_HOUSES[1], res = "res_gems", side = "sell", lots = 2, px = 900, turn = TURN },
             { fac = DEMO_HOUSES[4], res = "res_rom_iron", side = "buy", lots = 3, px = 1150, turn = TURN },
             { fac = DEMO_HOUSES[5], res = "res_spices", side = "sell", lots = 1, px = 760, turn = TURN } }
""" + draw("DEALS"), [], "Deals"),
    "contracts": (HOUSES + MADE + r"""
EX.snap = { ai_deals = true, ai_forwards = true }
give("res_rom_iron", 340)
EX.fwd_offers = { { fac = DEMO_HOUSES[2], res = "res_rom_iron", side = "buy", lots = 2, px = 1160, turn = TURN, due = 7 },
                  { fac = DEMO_HOUSES[5], res = "res_spices", side = "sell", lots = 3, px = 760, turn = TURN, due = 5 } }
EX.forwards = { { fac = DEMO_HOUSES[4], res = "res_rom_iron", side = "buy", lots = 1, px = 1180, at = TURN + 1 },
                { fac = DEMO_HOUSES[1], res = "res_gems", side = "buy", lots = 2, px = 980, at = TURN + 4 } }
EX.deal_page = 2
""" + draw("DEALS"), [], "Contracts: two offers and two open"),
    "bonds": (HOUSES + MADE + r"""
TREASURY.player = 6000
TREASURY[DEMO_HOUSES[4]] = 50000
EX.bond_offers = { { side = "l", fac = DEMO_HOUSES[2], amt = 3000, pay = 120, term = 8, turn = TURN },
                   { side = "b", fac = DEMO_HOUSES[3], amt = 2000, pay = 80, term = 6, turn = TURN } }
EX.bonds = { { side = "l", fac = DEMO_HOUSES[4], p = 4000, c = 160, at = TURN + 6, late = 0 },
             { side = "b", fac = DEMO_HOUSES[5], p = 2000, c = 80, at = TURN + 3, late = 0 } }
EX.house_page = EX.HOUSE_BONDS_PAGE
""" + draw("HOUSES"), [("bd3", "btn_buy", "right")], "Bonds: two offers, a bond you can cash in, and a loan"),
    "log": (HOUSES + r"""
give("res_rom_iron", 30)
give("res_gems", 4)
give("res_rom_timber", 60)
TURN = 8
ok("rent", EX.charge_carry)
TURN = 9
ok("offering", EX.apply_offer, "res_rom_timber")
TURN = 10
give("res_spices", 400)
ok("tithe", EX.fire_demand)
TREASURY.player = 7 * EX.buy_price("res_rom_iron") + 500
ok("bulk_buy", EX.bulk_trade, "res_rom_iron" .. EX.ORD_FS .. "25", true)
ok("bulk_sell", EX.bulk_trade, "res_gems" .. EX.ORD_FS .. "5", false)
EX.log_add("", "Gone. Its bond settled at the wind-up rate: +12500g.", DEMO_HOUSES[2])
EX.deals = { { fac = "a", res = "res_gems", side = "sell", lots = 1, px = 900, turn = 10 },
             { fac = "b", res = "res_rom_wine", side = "buy", lots = 2, px = 700, turn = 10 } }
""" + draw("LOG"), [("", "OPENER", "left")],
            "Log after a turn: rent, an offering, a tithe, a partly filled x25 buy, a refused sell"),

    # THE AWKWARD CASES (--edge).
    "e_tithe_short": ('give("res_rom_iron", 7)\nEX.demand_res, EX.demand_tier, EX.demand_due = "res_rom_iron", "hunger", 11\n'
                      + draw("OFFER"), [], "A tithe you cannot pay, on its last turn"),
    "e_tithe_gone": ('EX.demand_res, EX.demand_tier, EX.demand_due = "res_rom_iron", "hunger", 11\n' + draw("OFFER")
                     + 'EX.demand_res, EX.demand_tier, EX.demand_due = nil, nil, nil\nok("again", EX.refresh_panel)\n', [],
                     "Offerings after its tithe was paid with the page open"),
    "e_offer_none": (draw("OFFER"), [], "Offerings with nothing held and no tithe"),
    "e_uncovered": ('PREVIEW_CULTURE = "wh_dlc08_nor_norsca"' + MADE + WORLD + HELD + draw("TRADE"), [],
                    "A race with no market of its own: Offerings and Houses locked"),
    "e_chart_none": ("EX.trade_page = 2\n" + draw("TRADE"), [], "Chart with no good chosen"),
    "e_chart_new": ('EX.selected = "res_rom_iron"\nEX.trade_page = 2\n' + draw("TRADE"), [], "Chart on the first turn"),
    "e_chart_off": (CHART + 'EX.feature = function(k) return k ~= "deep_history" end\n' + draw("TRADE"), [],
                    "Price chart switched off, orders on"),
    "e_chart_bought": ('''EX.selected = "res_rom_iron"
EX.trade_page = 2
EX.current.res_rom_iron = EX.current.res_rom_iron or EX.neutral_rung()
EX.deep.res_rom_iron = { EX.current.res_rom_iron }
EX.current.res_rom_iron = EX.current.res_rom_iron + 1
''' + draw("TRADE"), [], "Chart after a purchase moved the price, before the turn is recorded"),
    "e_tab_left": (draw("TRADE") + '''
local left, on = find_uicomponent(EX.panel(), EX.tab_name("log")), find_uicomponent(EX.panel(), EX.tab_name("deals"))
left.cur, on.cur = "hover", "hover"
left.IsMouseOverChildren = function() return false end
on.IsMouseOverChildren = function() return true end
EX.refresh_panel()
if left.cur ~= "standard" then error("a tab the mouse has left is still lit") end
if on.cur ~= "hover" then error("the tab under the mouse has gone dark") end
''', [], "Goods after the mouse has left a lit tab"),
    "e_no_chart": ('EX.feature = function(k) return k ~= "orders" and k ~= "deep_history" end\n' + draw("TRADE"), [],
                   "Goods with the price chart and the orders both switched off"),
    "e_log_grow": (HOUSES + r"""
for i = 1, 45 do TURN = i EX.log_add(EX.display("res_rom_iron"), "Bought " .. i .. ".", "res_rom_iron") end
EX.refused_by = function(r) return r == "res_gems" and DEMO_HOUSES[1] or nil end
EX.mode = EX.MODE_LOG
ok("layout", EX.layout)
local built = EX.list_key
ok("refresh", EX.refresh_panel)
if EX.list_key ~= built then ok("grow", function() error("the log's list was built again by the refresh after it") end) end
""", [], "The Log opened with a line of its own to add"),
    "e_ticket_off": (HELD + CHART + 'EX.feature = function(k) return k ~= "orders" end\n' + draw("TRADE"), [],
                     "Orders switched off, price chart on"),
    "e_chart_house": (HOUSES + MADE + HOUSE_WORLD + CHART.replace("res_rom_iron", "wh3_dlc23_chd_minor_faction") + r"""
EX.amount, EX.ord_side, EX.ord_cmp = 25, "s", "ge"
EX.ord_refusal = "The Exchange takes no standing orders on that good."
""" + draw("TRADE"), [], "A house on the chart, a refused order"),
    "e_orders_none": ("EX.trade_page = 3\n" + draw("TRADE"), [], "No standing orders"),
    "e_orders_full": (r"""
for i = 1, EX.ORDER_MAX do EX.orders[i] = { res = EX.COMMODITIES[i % 17 + 1], side = "b", cmp = "le", rung = 20 + i, qty = 25 } end
EX.trade_page = 3
""" + draw("TRADE"), [], "As many standing orders as there can be"),
    "e_deals_none": ('EX.deal_why = "none"\n' + draw("DEALS"), [], "No deals this turn"),
    "e_contracts_none": ('EX.snap = { ai_deals = true, ai_forwards = true }\nEX.deal_page = 2\n' + draw("DEALS"), [], "No contracts"),
    "e_bonds_none": (HOUSES + MADE + 'EX.snap = { ai_bonds = true }\nEX.house_page = EX.HOUSE_BONDS_PAGE\n' + draw("HOUSES"), [],
                     "No bonds"),
    "e_bonds_off": (HOUSES + MADE + r"""
EX.snap = { ai_bonds = false }
EX.bonds = { { side = "l", fac = DEMO_HOUSES[4], p = 40000, c = 1600, at = TURN + 6, late = 0 },
             { side = "b", fac = DEMO_HOUSES[2], p = 30000, c = 2400, at = TURN + 2, late = 0 } }
EX.house_page = EX.HOUSE_BONDS_PAGE
""" + draw("HOUSES"), [], "Bonds switched off with one of each still open"),
    "e_log_none": (draw("LOG"), [], "An empty log"),
    "e_log_full": (HOUSES + r"""
for i = 1, 140 do TURN = math.floor(i / 5) + 1 EX.log_add(EX.display("res_rom_iron"), "Bought " .. i .. " for " .. i * 1234 .. "g.", "res_rom_iron") end
""" + draw("LOG"), [], "The fullest log"),
    "e_shut": (HOUSES + MADE + WORLD + HELD + AT_WAR + draw("TRADE"), [("rom_iron", "btn_buy", "right")], "The Exchange is shut"),
    "e_houses_shut": (HOUSES + MADE + HOUSE_WORLD + AT_WAR + r"""
EX.house_gone = function(h) return h == DEMO_HOUSES[2] end
EX.holds_capital = function(f) if f:name() == DEMO_HOUSES[3] then return false end if f:name() == DEMO_HOUSES[4] then return nil end return true end
""" + draw("HOUSES"), [], "Houses while shut: one gone, one that lost its capital, one horde"),
    "e_funds_none": (HOUSES + MADE + "EX.house_page = EX.HOUSE_INDEX_PAGE\n" + draw("HOUSES"), [], "A fund with too few members"),
    "e_funds_first": (HOUSES + MADE + HOUSE_WORLD + FUNDS + "EX.snap = nil\nEX.house_page = EX.HOUSE_INDEX_PAGE\n"
                      + "for _, F in ipairs(EX.funds_for(EX.index_culture())) do if not F.own then EX.setv(F.key, nil) end end\n"
                      + draw("HOUSES"), [], "Funds before the campaign's first turn start"),
    "e_huge": (HOUSES + MADE + WORLD + HOUSE_WORLD + r"""
TREASURY.player = 123456789
for i, r in ipairs(EX.COMMODITIES) do give(r, 98765 + i) EX.current[r] = EX.RUNGS EX.history[r] = { 1, 42 } end
EX.hostility = function(r) return 0.6 end
EX.supply.res_rom_iron = 12345
EX.amount = 25
""" + draw("TRADE"), [], "Trade with the largest numbers and a hostile guild"),
    "e_huge_houses": (HOUSES + MADE + HOUSE_WORLD + r"""
TREASURY.player = 123456789
for i, r in ipairs(DEMO_HOUSES) do EX.shares_held[r] = 9876 + i EX.current[r] = EX.RUNGS EX.history[r] = { 1, 42 } end
DEMO_NAMES[DEMO_HOUSES[1]] = "Slaves of the Black Dwarf"
EX.amount = 25
""" + draw("HOUSES"), [], "Houses with the largest numbers and the longest name"),
    "e_shaken": (RO + MADE + r"""
EX.war_index = 1.0
local function weight(r) return string.len(EX.display(r)) end
EX.world_appetite = function(r) return weight(r) * (EX.is_layer2(r) and 0 or (weight(r) % 2 == 0 and 1 or -1)) end
EX.appetite_shift = EX.world_appetite
EX.shock_shift = weight
EX.shock, EX.shock_why = {}, {}
for _, r in ipairs(EX.COMMODITIES) do EX.shock[r], EX.shock_why[r] = weight(r), "raided" end
""" + draw("TRADE"), [], "Every good wanted or not, and every good shaken, with Resource Overhaul's long names"),
    "e_shut_long": (HOUSES + MADE + WORLD + HELD + AT_WAR + r"""
DEMO_NAMES[DEMO_HOUSES[1]] = "The Righteous Crusaders of the Shattered Citadel"
""" + draw("TRADE"), [], "The Exchange is shut by a house with a very long name"),
    "e_hostile": (HOUSES + MADE + HOUSE_WORLD + r"""
EX.guild = function() return DEMO_HOUSES end
EX.stance_of = function() return -1 end
DEMO_NAMES[DEMO_HOUSES[1]] = "Slaves of the Black Dwarf"
DEMO_NAMES[DEMO_HOUSES[2]] = "The Righteous Crusaders of the Shattered Citadel"
""" + draw("HOUSES"), [], "Every house hostile, two with long names"),
    # The longest patron, the biggest tithe on the good with the longest name, a race's own odd rent, and the most
    # offerings made.
    "e_offer_worst": (r"""
local long, race = EX.COMMODITIES[1], nil
for _, r in ipairs(EX.COMMODITIES) do if #EX.display(r) > #EX.display(long) then long = r end end
for _, r in pairs(EX.RACES) do if not race or #r.patron > #race.patron then race = r end end
EX.race = race
EX.offerings_made = 999
EX.opt = (function(raw) return function(k) if k == "carry_per_unit" then return 1 / 3 end return raw(k) end end)(EX.opt)
EX.demand_res, EX.demand_tier, EX.demand_due = long, EX.DEMAND_TIERS[#EX.DEMAND_TIERS][1], TURN + EX.DEMAND_GRACE
give(long, 9999)
""" + draw("OFFER"), [], "The longest patron's largest tithe on the good with the longest name"),
    "e_help_worst": (r"""
local race
for _, r in pairs(EX.RACES) do if not race or #r.patron > #race.patron then race = r end end
EX.race, EX.offerings_made = race, 999
local worst = { carry_per_unit = 2.5, div_yield = 0.1234, buyout_premium = 2.125, windup = 0.125, spread = 0.375 }
EX.opt = (function(raw) return function(k) return worst[k] or raw(k) end end)(EX.opt)
""" + draw("HELP"), [], "The guide with every number at its longest"),
    "e_tour": (HOUSES + MADE + WORLD + HOUSE_WORLD + HELD + FUNDS + r"""
EX.selected = "res_rom_iron"
EX.deep = { res_rom_iron = { 20, 21, 25, 22 } }
EX.orders = { { res = "res_gems", side = "b", cmp = "le", rung = 16 } }
EX.deals = { { fac = DEMO_HOUSES[1], res = "res_gems", side = "sell", lots = 2, px = 900, turn = TURN } }
EX.demand_res, EX.demand_tier, EX.demand_due = "res_rom_iron", "hunger", 12
ok("tour", tour)
""" + draw("TRADE"), [], "Trade after every page has been opened from every other"),
    "e_chart_shaken": (HOUSES + MADE + HELD + CHART + r"""
DEMO_NAMES[DEMO_HOUSES[1]] = "The Righteous Crusaders of the Shattered Citadel"
EX.shock = { res_rom_iron = 12.5 }
EX.shock_why = { res_rom_iron = "sacked" }
EX.shock_src = { res_rom_iron = { who = DEMO_HOUSES[1], others = true } }
""" + draw("TRADE"), [], "Chart of a shaken good, the raider's name very long"),
    "e_chart_plain": ('EX.selected = "res_rom_iron"\nEX.trade_page = 2\nEX.feature = function(k) return k ~= "orders" end\n'
                      + draw("TRADE"), [], "Chart on the first turn with orders switched off"),
    "e_deals_huge": (HOUSES + r"""
DEMO_NAMES[DEMO_HOUSES[1]] = "The Righteous Crusaders of the Shattered Citadel"
EX.deals = { { fac = DEMO_HOUSES[1], res = "wh3_dlc23_chd_raw_materials", side = "sell", lots = 25, px = 123456, turn = TURN } }
""" + draw("DEALS"), [], "A deal with a very long name and a very large price"),
}


def edge(scene):
    return scene.startswith("e_")


def _tree(fname):
    t = io.open(os.path.join(PG.OURS, fname), encoding="utf-8").read()
    h = t[t.index("<hierarchy>"):t.index("</hierarchy>")]
    stack, top = [], None
    for m in re.finditer(r"<(/?)([A-Za-z0-9_]+)[^>]*?(/?)>", h):
        close, tag, selfc = m.groups()
        if tag == "hierarchy":
            continue
        if close:
            stack.pop()
            continue
        node = [tag, []]
        if stack:
            stack[-1][1].append(node)
        else:
            top = node
        if not selfc:
            stack.append(node)
    return top[1][0]


def _lua_tree(n):
    return '{"%s",{%s}}' % (n[0], ",".join(_lua_tree(k) for k in n[1]))


@functools.lru_cache(None)
def _docs():
    """Each XML component by "<file kind>/<id>": its Document, the component and its standard state."""
    model, _r = PG._studio()
    out = {}
    for kind, f in FILES.items():
        d = model.Document(io.open(os.path.join(PG.OURS, f), encoding="utf-8").read())
        for c in d.components:
            out.setdefault("%s/%s" % (kind, c.get("id", c.tag)), (d, c, d.state(c)))
    return out


def _fontcat(st):
    ct = st.child("component_text") if st is not None else None
    return ct.get("fontcat_name") if ct is not None else None


@functools.lru_cache(None)
def _widths(names):
    """The fonts' advances as a Lua table: one per letter, and the pairs that differ from it."""
    out = []
    for n in names:
        f = read_cuf.font(n)
        one = {c: f.width(chr(c)) for c in range(32, 127)}
        pair = {a: {b: f._advance(chr(a), chr(b)) for b in one if f._advance(chr(a), chr(b)) != one[a]} for a in one}
        out.append("%s={one={%s},pair={%s}}" % (
            n, ",".join("[%d]=%d" % kv for kv in one.items()),
            ",".join("[%d]={%s}" % (a, ",".join("[%d]=%d" % kv for kv in p.items())) for a, p in pair.items() if p)))
    return "{%s}" % ",".join(out)


def snapshot(scene):
    """Run one scene through the shipped Lua. Returns (components, opener tip, stubbed, errors)."""
    docs = _docs()
    size = ",".join('["%s"]={%s,%s}' % (k, st.get("width"), st.get("height"))
                    for k, (_d, _c, st) in docs.items() if st is not None)
    fonts = {k: _fontcat(st) for k, (_d, _c, st) in docs.items() if _fontcat(st)}
    trees = "{%s,size={%s},font={%s}}" % (
        ",".join("%s=%s" % (k, _lua_tree(_tree(FILES[k]))) for k in FILES if k != "button"), size,
        ",".join('["%s"]="%s"' % kv for kv in fonts.items()))
    src = (DRIVER.replace("@@TREES@@", trees).replace("@@LUA@@", LUA)
           .replace("@@KINDS@@", ", ".join('%s = "%s"' % kv for kv in KINDS.items()))
           .replace("@@WIDTHS@@", _widths(tuple(sorted(set(fonts.values())))))
           .replace("@@SW@@", str(SCREEN[0])).replace("@@SH@@", str(SCREEN[1]))
           .replace("@@SIZE@@", "large" if SUFFIX else "normal")
           .replace("@@PRE@@", SCENES[scene][0].partition(BUILD)[0] if BUILD in SCENES[scene][0] else "")
           .replace("@@SCENE@@", SCENES[scene][0].partition(BUILD)[2] if BUILD in SCENES[scene][0]
                    else SCENES[scene][0]))
    fd, tmp = tempfile.mkstemp(suffix=".lua")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(src)
    try:
        run = subprocess.run([LUA_EXE, tmp], capture_output=True, text=True, encoding="utf-8")
    finally:
        os.remove(tmp)
    if run.returncode:
        raise SystemExit("scene %s: lua failed:\n%s" % (scene, run.stderr))
    comps, tip, stubbed, errs = [], "", [], []
    for line in run.stdout.splitlines():
        f = line.split("\t")
        if f[0] == "C":
            comps.append(dict(depth=int(f[1]), xid=f[2], name=f[3], x=float(f[4]), y=float(f[5]),
                              w=None if f[6] == "nil" else float(f[6]),
                              h=None if f[7] == "nil" else float(f[7]),
                              text=f[8], img=f[9] or None, disabled=f[10] == "true",
                              tip=f[11], parent=f[12],
                              # set_greyscale_t0's two values: greyscale 0-1, alpha 0-1
                              grey=tuple(float(v) for v in f[14].split(","))
                              if f[13] == "set_greyscale_t0" and f[14] else None,
                              clip=tuple(float(v) for v in f[15].split(","))
                              if len(f) > 15 and f[15] else None,
                              clicks=f[16] == "true" if f[16] != "nil" else None, hover=f[17]))
        elif f[0] == "OPENER":
            tip = f[1]
        elif f[0] == "STUBBED":
            stubbed = [s for s in f[1].split(",") if s]
        elif f[0] == "ERR":
            errs.append("%s: %s" % (f[1], f[2]))
        elif f[0] == "build" and f[1:] != ["true", "true"]:
            errs.append("build_panel: " + " ".join(f[1:]))
    return comps, tip, stubbed, errs


# CA's [[col:]] names, from db/ui_colours_tables via preview_guilds_panel.py.
MARKUP = PG.MARKUP
INK = dict(PG.INK, ui_font_faded_grey_beige=(0xA9, 0x9F, 0x89, 255))


def _rgba(hexs, default=(255, 248, 215, 255)):
    if not hexs or not hexs.startswith("#"):
        return default
    h = hexs[1:]
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4, 6)) if len(h) == 8 else default


def render(scene, path=None):
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps
    from pathlib import Path
    model, rendering = PG._studio()
    docs = _docs()
    comps, opener_tip, stubbed, errs = snapshot(scene)
    extra = sorted({c["img"] for c in comps if c["img"]})
    _n, missing = PG.extract_art(PREFIX, extra)

    canvas = Image.new("RGBA", SCREEN, (14, 12, 10, 255))
    draw = ImageDraw.Draw(canvas)
    T = {"img": canvas, "draw": draw}     # where the next component draws
    font = functools.lru_cache(None)(lambda size, bold=False: ImageFont.truetype(FONT_B if bold else FONT, size))

    def art(p):
        return Path(os.path.join(PG.UI, os.path.relpath(p, "ui").replace("/", os.sep)))

    def paste_images(c, x, y, w, h):
        d, comp, st = docs.get(c["xid"], (None, None, None))
        if st is None:
            return
        images = {}
        box = comp.child("componentimages")
        if box is not None:
            for n in box.children:
                images[n.get("this")] = n.get("imagepath")
        metrics = st.child("imagemetrics")
        if metrics is None:
            return
        layer = Image.new("RGBA", SCREEN, (0, 0, 0, 0))
        xw, xh = float(st.get("width") or w), float(st.get("height") or h)
        for i, n in enumerate(metrics.children):
            p = images.get(n.get("componentimage"))
            if not p:
                continue
            if i == 0 and c["img"]:
                p = c["img"]          # SetImagePath(path, 0) repaints image 0
            a = art(p)
            if not a.is_file():
                continue
            # AN IMAGE FOLLOWS ITS COMPONENT: size and offset scale with a resize.
            kx, ky = w / xw if xw else 1, h / xh if xh else 1
            iw, ih = float(n.get("width") or xw), float(n.get("height") or xh)
            if n.get("dockpoint") == "Center" or n.get("dockpoint") is None and n.get("offset") is None:
                ox, oy = (xw - iw) / 2, (xh - ih) / 2
            else:
                ox, oy = model.pair(n.get("offset"), (0, 0))
            iw, ih, ox, oy = iw * kx, ih * ky, ox * kx, oy * ky
            img = rendering.raster(a, max(1, int(iw)), max(1, int(ih)), n)
            # The Next arrow is the Previous glyph with x_flipped - CA's own idiom.
            if n.get("x_flipped") == "true":
                img = ImageOps.mirror(img)
            if n.get("y_flipped") == "true":
                img = ImageOps.flip(img)
            layer.alpha_composite(img, (int(x + ox), int(y + oy)))
        if c.get("grey"):
            amount, alpha = c["grey"]
            layer = ImageEnhance.Color(layer).enhance(1 - amount)
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
        T["img"].alpha_composite(layer)

    def text_of(c, x, y, w, h):
        if not c["text"]:
            return
        d, comp, st = docs.get(c["xid"], (None, None, None))
        ct = st.child("component_text") if st is not None else None
        if ct is None:
            return
        base = _rgba(ct.get("font_m_colour"))
        f = read_cuf.font(ct.get("fontcat_name"))
        ox = model.pair(ct.get("textxoffset"), (0, 0))[0]
        tw = f.width(MARKUP.sub("", c["text"]))
        align = (ct.get("texthalign") or "Left").lower()
        x = x + ox if align == "left" else x + w - tw - ox if align == "right" else x + (w - tw) / 2
        y += (h - f.line) / 2
        colour = base
        for m in re.finditer(r"\[\[(/?)col(?::([^\]]+))?\]\]|((?:(?!\[\[/?col).)+)", c["text"]):
            if m.group(3) is None:
                colour = base if m.group(1) else INK.get(m.group(2), base)
                continue
            ink = colour
            if c.get("grey"):
                lum = int(0.3 * ink[0] + 0.59 * ink[1] + 0.11 * ink[2])
                ink = (lum, lum, lum, int(255 * c["grey"][1]))
            f.draw(T["img"], (x, y), m.group(3), ink)
            x += f.width(m.group(3))

    boxes = {}
    # THE ROWS ARE CUT TO list_clip: a clipped run draws on its own layer, pasted back cropped.
    clip_now = None

    def flush():
        if clip_now is None:
            return
        cx, cy, cw, ch = (int(v) for v in clip_now)
        canvas.alpha_composite(T["img"].crop((cx, cy, cx + cw, cy + ch)), (cx, cy))
        T["img"], T["draw"] = canvas, draw

    for c in comps:
        if c.get("clip") != clip_now:
            flush()
            clip_now = c.get("clip")
            if clip_now is not None:
                T["img"] = Image.new("RGBA", SCREEN, (0, 0, 0, 0))
                T["draw"] = ImageDraw.Draw(T["img"])
        d, comp, st = docs.get(c["xid"], (None, None, None))
        w = c["w"] if c["w"] is not None else float(st.get("width") or 0) if st is not None else 0
        h = c["h"] if c["h"] is not None else float(st.get("height") or 0) if st is not None else 0
        # A cell place() widened keeps its XML HEIGHT: the stub answers Dimensions() with it.
        paste_images(c, c["x"], c["y"], w, h)
        text_of(c, c["x"], c["y"], w, h)
        boxes[(c["parent"], c["name"])] = (c["x"], c["y"], w, h, c["tip"])
    flush()

    GOLDEN = (200, 160, 90, 255)
    BW = max(180, min(316, (SCREEN[0] - int(boxes[("root", PREFIX + "panel")][2])) // 2 - 20))      # a margin's width

    def badge(x, y, n):
        draw.ellipse([x - 10, y - 10, x + 10, y + 10], fill=GOLDEN)
        draw.text((x, y), str(n), fill=(20, 16, 12, 255), font=font(13, True), anchor="mm")

    def tooltip(n, tip, anchor, side, floor):
        """CA's tooltip shape - title, then the body wrapped - set in a margin, numbered to
        match a badge on the cell it belongs to, so it covers none of the panel."""
        title, _s, body = tip.partition("||")
        if not _s:
            title, body = "", tip
        tf, bf = font(14, True), font(13)

        def wrap(text, f):
            lines, cur = [], ""
            for word in text.split():
                t = (cur + " " + word).strip()
                if draw.textlength(t, font=f) > BW - 44 and cur:
                    lines.append(cur)
                    cur = word
                else:
                    cur = t
            return lines + [cur] * bool(cur)
        heads, lines = wrap(title, tf), wrap(body, bf)
        bh = 16 + 20 * len(heads) + 4 * bool(heads) + 18 * len(lines)
        ax, ay, aw, ah = anchor
        bx = SCREEN[0] - BW - 12 if side == "right" else 12
        by = max(floor, min(SCREEN[1] - bh - 40, ay + ah / 2 - bh / 2))
        draw.rectangle([ax - 2, ay - 2, ax + aw + 2, ay + ah + 2], outline=GOLDEN, width=2)
        badge(ax + aw + 2, ay - 2, n)
        draw.rectangle([bx, by, bx + BW, by + bh], fill=(24, 20, 16, 245),
                       outline=(150, 120, 70, 255), width=2)
        badge(bx + 16, by + 16, n)
        y = by + 8
        for ln in heads:
            draw.text((bx + 32, y), ln, fill=(255, 211, 122, 255), font=tf)
            y += 20
        y += 4 * bool(heads)
        for ln in lines:
            draw.text((bx + 32, y), ln, fill=(235, 225, 200, 255), font=bf)
            y += 18
        return by + bh + 12

    shown_tips = []
    floors = {"left": 12, "right": 12}
    for n, (row, cell, side) in enumerate(SCENES[scene][1], 1):
        if cell == "OPENER":
            # The opener lives on the HUD. It is drawn in the margin above its own tooltip,
            # not where EX.place_button puts it.
            bx = 12 + BW // 2 - 24 if side == "left" else SCREEN[0] - 12 - BW // 2 - 24
            fake = dict(xid="button/" + PREFIX + "button", img=None, disabled=False, grey=None)
            paste_images(fake, bx, 60, 48, 48)
            draw.text((bx - 10, 84), "HUD button", fill=(150, 140, 120, 255), font=font(12),
                      anchor="rm")
            floors[side] = tooltip(n, opener_tip, (bx, 60, 48, 48), side, 60 + 48 + 20)
            shown_tips.append(opener_tip)
            continue
        hit = boxes.get((PREFIX + "row_" + row, cell))
        if hit and hit[4]:
            floors[side] = tooltip(n, hit[4], hit[:4], side, floors[side])
            shown_tips.append(hit[4])

    draw.text((16, SCREEN[1] - 28), SCENES[scene][2] + ".   Drawn offline by tools/preview_exchange.py "
              "from the shipped Lua.", fill=(150, 140, 120, 255), font=font(13))
    out = path or os.path.join(PG.CACHE, "ex_%s%s.png" % (scene, SUFFIX))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    canvas.convert("RGB").save(out)
    return out, comps, shown_tips, stubbed, errs, missing


def too_wide(comps):
    """Every line drawn wider than its box: [(component, text, needs, has)]. The engine clips those in silence."""
    out = []
    for c in comps:
        _d, _comp, st = _docs().get(c["xid"], (None, None, None))
        cat = _fontcat(st)
        if not cat or not c["text"]:
            continue
        has = c["w"] if c["w"] is not None else float(st.get("width"))
        pad = float((st.child("component_text").get("textxoffset") or "0").split(",")[0])
        need = read_cuf.font(cat).width(MARKUP.sub("", c["text"])) + pad
        if need > has:
            out.append((c["parent"] + "/" + c["name"], c["text"], int(need), int(has)))
    return out


def _boxes(comps):
    """What is on screen: every component's box, cut to the list it scrolls in, and where its text really lies."""
    out = []
    for c in comps:
        _d, comp, st = _docs().get(c["xid"], (None, None, None))
        if st is None:
            continue
        w = c["w"] if c["w"] is not None else float(st.get("width") or 0)
        h = c["h"] if c["h"] is not None else float(st.get("height") or 0)
        x0, y0, x1, y1 = seen = c["x"], c["y"], c["x"] + w, c["y"] + h
        if c["clip"]:
            cx, cy, cw, ch = c["clip"]
            if y1 <= cy or y0 >= cy + ch:
                continue
            seen = (x0, max(y0, cy), x1, min(y1, cy + ch))
        ink = None
        if c["text"] and _fontcat(st):
            ct, f = st.child("component_text"), read_cuf.font(_fontcat(st))
            tw = f.width(MARKUP.sub("", c["text"]))
            pad = float((ct.get("textxoffset") or "0").split(",")[0])
            align = ct.get("texthalign") or "Left"
            tx = x0 + pad if align == "Left" else x1 - tw - pad if align == "Right" else (x0 + x1 - tw) / 2
            top, foot = (y0 + y1 - f.line) / 2, (y0 + y1 + f.line) / 2
            if c["clip"]:
                top, foot = max(top, c["clip"][1]), min(foot, c["clip"][1] + c["clip"][3])
            ink = (tx, top, tx + tw, foot, align) if foot > top else None
        out.append(dict(c, box=(x0, y0, x1, y1), seen=seen, ink=ink, button=st.get("interactive") == "true"))
    return out


def _meet(a, b, gap=0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] and b[1] < a[3]


# A plate that covers a control on purpose: the open section's, and the chosen half of each choice.
COVERS = ("sub_on", "ord_side_on", "ord_cmp_on", "tab_lit")
HEADER_CELL = {"hdr_name": "row_name", "hdr_supply": "row_supply", "hdr_trend": "row_trend", "hdr_spark": "spark",
               "hdr_price": "row_price", "hdr_sell": "row_sell", "hdr_hold": "row_hold", "hdr_rent": "row_rent"}


QUIET = r"(sub_title|empty_text|chart_note|chart_[xy]_\w+|chip_\d_head|ord_sub|ord_lab_\w+|ord_standing2?|footer_text2|hdr_\w+|hd_c\d|lab_\w+)$"
QUIET_CARD = ("card/row_trend",)


def audit(comps):
    """What is wrong with one drawn page, measured in the game's fonts: a line over its box, two lines running into each
    other, a line or a control over another control, anything off the panel, a header off its column, a row taller than
    its place in the list."""
    out = ["%s needs %d in a box of %d: %r" % (n, need, has, text) for n, text, need, has in too_wide(comps)]
    for c in comps:
        # A row's name may be cut: its tooltip carries the whole of it. The page's own lines have nowhere else to go.
        if (c["xid"].startswith("panel/") or c["xid"] == "card/row_trend") and MARKUP.sub("", c["text"]).endswith("..."):
            out.append("%s was cut short: %r" % (c["name"], c["text"]))
        _d, _comp, st = _docs().get(c["xid"], (None, None, None))
        if _fontcat(st) and st.get("interactive") == "true" and (not c["text"] or c["hover"] != c["text"]):
            out.append("%s/%s reads %r and %r under the mouse" % (c["parent"], c["name"], c["text"], c["hover"]))
    everything = _boxes(comps)
    # A LIT PLATE SITS ON THE CONTROL IT LIGHTS and says what that control says.
    for plate in (c for c in everything if c["name"] in COVERS):
        under = [c for c in everything if c["button"] and c["name"] not in COVERS and c["box"][:2] == plate["box"][:2]]
        if len(under) != 1 or (plate["text"] and under[0]["text"] != plate["text"]):
            out.append("%s %r lights %s" % (plate["name"], plate["text"], [(c["name"], c["text"]) for c in under]))
        elif plate["name"] == "tab_lit" and MARKUP.search(under[0]["text"]):
            out.append("tab_lit lights %s, whose name is dimmed" % under[0]["name"])
    # THE QUIET WORDS ARE COLOURED BY THE SCRIPT: the game draws every runtime line in one cream whatever its file says.
    for c in everything:
        if c["ink"] and (c["xid"] in QUIET_CARD or re.match(QUIET, c["name"])) and "[[col:" not in c["text"]:
            out.append("%s/%s %r is as loud as the figures" % (c["parent"], c["name"], c["text"]))
    names = {c["name"] for c in everything if c["ink"]}
    for c in everything:
        if re.match(r"chip_\d$", c["name"]) and c["name"] + "_val" not in names:
            out.append("%s is an empty tile" % c["name"])
    boxes = [c for c in everything if c["name"] not in COVERS]
    who = lambda c: c["parent"] + "/" + c["name"]
    panel = [c for c in boxes if c["name"] == PREFIX + "panel"][0]["box"]
    texts = sorted((c for c in boxes if c["ink"]), key=lambda c: c["ink"][1])
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            if b["ink"][1] >= a["ink"][3] - 4:
                break
            # Two column headings need more air than two figures, or they read as one phrase.
            if _meet(a["ink"], b["ink"], 6 if a["name"] in HEADER_CELL and b["name"] in HEADER_CELL else 3):
                out.append("%s %r runs into %s %r" % (who(a), a["text"], who(b), b["text"]))
    # The scrolling list lies under its rows and takes the wheel; it is not a control the rows cover.
    buttons = [c for c in boxes if c["button"] and not c["xid"].startswith("list/")]
    for i, a in enumerate(buttons):
        for b in buttons[i + 1:]:
            if _meet(a["seen"], b["seen"]):
                out.append("%s and %s are both controls and overlap" % (who(a), who(b)))
        for t in texts:
            if t is not a and not (t["name"], t["parent"]) == (a["name"], a["parent"]) and _meet(t["ink"], a["seen"]):
                if t["name"].startswith("badge_") and a["name"].startswith("derpy_chd_ex_tab_"):
                    continue
                out.append("%s %r is drawn over the control %s" % (who(t), t["text"], who(a)))
    for c in boxes:
        x0, y0, x1, y1 = c["box"]
        if (c["ink"] or c["img"] or c["button"]) and not c["clip"]:
            if x0 < panel[0] or y0 < panel[1] or x1 > panel[2] or y1 > panel[3]:
                out.append("%s lies outside the panel" % who(c))
    rows = {}
    for c in boxes:
        if c["xid"].split("/")[0] in ("row", "card", "head") and c["parent"] == "rows_holder":
            rows[c["name"]] = c["box"]
    tops = sorted(set(r[1] for r in rows.values()))
    for c in boxes:
        r = rows.get(c["parent"])
        if r and (c["ink"] or c["img"] or c["button"]):
            nxt = [t for t in tops if t > r[1]]
            if nxt and c["box"][3] > nxt[0] + 1:
                out.append("%s reaches %d, into the row below at %d" % (who(c), c["box"][3], nxt[0]))
            if c["box"][2] > r[2] or c["box"][0] < r[0]:
                out.append("%s lies outside its row" % who(c))
    first = min(rows, key=lambda k: rows[k][1]) if rows else None
    plain = [c for c in boxes if c["xid"].startswith("row/") and c["parent"] == first]
    for h in boxes:
        cell = HEADER_CELL.get(h["name"])
        under = [c for c in plain if cell and c["name"] == cell]
        if not (h["ink"] and under):
            continue
        align, u = h["ink"][4], under[0]
        side = 2 if align == "Right" else 0
        if u["ink"] and u["ink"][4] != align:
            out.append("%s is %s over cells that are %s" % (h["name"], align, u["ink"][4]))
        if abs(h["box"][side] - u["box"][side]) > 1:
            out.append("%s starts or ends at %d and its column at %d" % (h["name"], h["box"][side], u["box"][side]))
    return out


# EVERY RACE'S OWN WORDS on the pages that carry them: the market's name, the patron, the houses, the welcome.
RACE_VIEWS = {
    "trade": WORLD + HELD + draw("TRADE"),
    "offer": 'EX.demand_res, EX.demand_tier, EX.demand_due = "res_rom_iron", "hunger", 12\ngive("res_rom_iron", 120)\n'
             + draw("OFFER"),
    "houses": HOUSE_WORLD + draw("HOUSES"),
    "help": draw("HELP"),
    "intro": draw("INTRO"),
    "funds": HOUSE_WORLD + FUNDS + "EX.house_page = EX.HOUSE_INDEX_PAGE\n" + draw("HOUSES"),
}


def race_scenes():
    import gen_zharr_exchange as Z
    out = {}
    for culture in sorted(Z.race_table()) + ["wh_nobody"]:
        for view, lua in RACE_VIEWS.items():
            lua = lua.replace('player = "wh3_dlc23_chd_chaos_dwarfs"', 'player = "%s"' % culture)
            out["r_%s_%s" % (culture, view)] = (
                'PREVIEW_CULTURE = "%s"\n' % culture + HOUSES + MADE + lua, [], "%s, %s" % (culture, view))
    return out


PLANTED = [
    ("a line three times too long", "row_name", dict(text="Exotic Animals Exotic Animals Exotic Animals"), "in a box of"),
    ("a heading off its column", "hdr_price", dict(dx=9), "its column at"),
    ("Sell over Buy", "btn_sell", dict(dx=-60), "are both controls"),
    ("the close button off the panel", "close_button", dict(dx=60), "outside the panel"),
    ("a label written to one state", "btn_amount", dict(hover=""), "under the mouse"),
    ("a foot cut short", "footer_text", dict(text="Wanted: Iron, ..."), "was cut short"),
    ("the line under the title over a section", "sub_title", dict(dx=400, dy=-22), "drawn over the control"),
    ("the holding over the price", "row_hold", dict(dx=-40), "runs into"),
    ("a cell in the row below", "row_supply", dict(dy=18), "into the row below"),
    ("a lit plate on the wrong section", "sub_on", dict(dx=104), "sub_on"),
    ("a lit strip on the wrong tab", "tab_lit", dict(dy=62), "tab_lit"),
    ("a tile with no figure", "chip_2_val", dict(text=""), "is an empty tile"),
]


def planted(comps):
    """The audit has to see each of these, or a clean page proves nothing."""
    out = []
    wide = [c for c in comps if c["name"] == PREFIX + "panel"][0]["w"] / 1148.0
    for what, name, change, want in PLANTED:
        bad = [dict(c) for c in comps]
        c = max((c for c in bad if c["name"] == name), key=lambda c: len(MARKUP.sub("", c["text"])))
        c["x"] += change.get("dx", 0) * wide
        c["y"] += change.get("dy", 0) * wide
        c.update((k, v) for k, v in change.items() if k in ("text", "hover"))
        if not any(want in line for line in audit(bad)):
            out.append("planted: %s went unseen" % what)
    return out


def selftest():
    """Every scene ran without a Lua error, kept its text inside its boxes and drew the thing it exists to show."""
    _docs()
    # A WIDER SCREEN ONLY WIDENS THE BOXES, so the races' words are measured where the panel is at its narrowest.
    near = SCREEN[0] <= 1920
    if near:
        SCENES.update(race_scenes())
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        got = dict(zip(SCENES, pool.map(snapshot, SCENES)))
    fails = ["%s: %s" % (s, e) for s, g in got.items() for e in list(g[3]) + audit(g[0])]
    clean = audit(got["trade_own"][0])
    fails += planted(got["trade_own"][0]) if near and not clean else []

    def cell(scene, row, name):
        want = PREFIX + "row_" + row if row else PREFIX + "panel"
        for c in got[scene][0]:
            if c["parent"] == want and c["name"] == name:
                return c
        return None

    b = cell("offer", "", "btn_tithe")
    if not (b and b["text"] == "Pay the tithe" and not b["disabled"]):
        fails.append("offer: the tithe's button is %r" % ((b and (b["text"], b["disabled"])),))
    if cell("offer", "rom_iron", "btn_buy"):
        fails.append("offer: the tithe's own row still has a button")
    b = cell("e_tithe_short", "", "btn_tithe")
    if not (b and b["disabled"] and b["grey"]):
        fails.append("e_tithe_short: a tithe that cannot be paid has a live button")
    s = cell("trade", "gems", "btn_sell")
    if not (s and s["disabled"] and s["grey"]):
        fails.append("trade: Sell on 4 Gems is not greyed (disabled and wearing the greyscale)")
    if cell("trade", "rom_wine", "btn_sell"):
        fails.append("trade: a good nobody holds has a Sell button")
    # WHAT IS WAITING, counted on its tab: deals and contracts together, and nothing at all for none.
    for scene, name, want in (("deals", "badge_deals", "3"), ("contracts", "badge_deals", "2"), ("e_deals_none", "badge_deals", None),
                              ("offer", "badge_offer", "Due"), ("e_offer_none", "badge_offer", None)):
        c = cell(scene, "", name)
        if (c and c["text"]) != want:
            fails.append("%s: %s reads %r, not %r" % (scene, name, c and c["text"], want))
    # THE STOCKPILE BONUS: 340 Iron is level 2 of 3 with 40 of the next 300, 4 Gems the first pieces of level 1, and
    # Wine, which nobody holds, has no bar.
    pips, g, a = (cell("trade_own", "rom_iron", n) for n in ("pips", "bar_g", "bar_a"))
    if not (pips and g and a and abs(g["w"] / pips["w"] - 37 / 56.0) < 0.03 and a["w"] < pips["w"] * 0.1):
        fails.append("trade_own: 340 Iron draws the bonus %s" % [c and c["w"] for c in (pips, g, a)])
    if cell("trade_own", "gems", "bar_g") or cell("trade_own", "rom_wine", "pips"):
        fails.append("trade_own: a good below the first bonus is drawn with one")
    # A SHARE OUT OF A HUNDRED, red from half.
    shares = [c for c in got["stats"][0] if c["name"] == "row_price" and c["text"].endswith("%")]
    for c in shares:
        row, pct = c["parent"][len(PREFIX + "row_"):], int(c["text"][:-1])
        lit, other = (cell("stats", row, n) for n in (("bar_r", "bar_a") if pct >= 50 else ("bar_a", "bar_r")))
        bg = cell("stats", row, "bar_bg")
        if not (bg and lit) or other or abs(lit["w"] - bg["w"] * pct / 100.0) > 1.5:
            fails.append("stats: %s holds %d%% and its bar does not say so" % (row, pct))
    if not {int(c["text"][:-1]) >= 50 for c in shares} == {True, False}:
        fails.append("stats: the board has no share on each side of a half")
    # THE HALF OF THE TICKET THAT IS LIT is the order's: this board sells at or above.
    for name, want in (("ord_side_on", "Sell"), ("ord_cmp_on", "At or above")):
        c = cell("e_chart_house", "", name)
        if not c or c["text"] != want:
            fails.append("e_chart_house: %s reads %r, not %r" % (name, c and c["text"], want))
    # A TITHE PAID WITH THE PAGE OPEN takes its card with it, and the list closes up.
    tops = {s: min(c["y"] for c in got[s][0] if c["parent"] == "rows_holder") for s in ("e_tithe_gone", "e_offer_none")}
    if cell("e_tithe_gone", "", "btn_tithe") or len(set(tops.values())) != 1:
        fails.append("e_tithe_gone: the paid tithe's card is still there, or its rows have not moved up: %s" % tops)
    # A HOUSE THAT IS GONE keeps its row and says so on a dead button; one that lost its capital, one that never had
    # one and one that holds it read three ways.
    gone, lost, horde, held = ("wh3_dlc23_chd_zhatan", "wh3_dlc23_chd_minor_faction", "wh_main_dwf_dwarfs",
                               "wh3_dlc23_chd_legion_of_azgorh")
    b = cell("e_houses_shut", gone, "btn_buy")
    if not (b and b["text"] == "Delisted" and b["disabled"] and b["grey"] and b["tip"]):
        fails.append("e_houses_shut: a house that is gone has the button %r" % (b and (b["text"], b["disabled"], b["tip"]),))
    if cell("e_houses_shut", gone, "btn_sell"):
        fails.append("e_houses_shut: a house that is gone still has a Sell button")
    for house, want in ((gone, "Gone"), (lost, "Lost"), (horde, "Horde"), (held, "Held")):
        c = cell("e_houses_shut", house, "row_supply")
        if not c or MARKUP.sub("", c["text"]) != want:
            fails.append("e_houses_shut: the capital of %s reads %r, not %r" % (house, c and c["text"], want))
    # THE WHOLE CLICK, not one lot of it: five shares a lot and ten goods, at x25.
    for scene, row, want in (("e_huge_houses", held, "125"), ("e_huge", "rom_iron", "250")):
        for name, verb in (("btn_buy", "Buy "), ("btn_sell", "Sell ")):
            c = cell(scene, row, name)
            if not c or c["text"] != verb + want:
                fails.append("%s: %s reads %r, and the click moves %s" % (scene, name, c and c["text"], want))
    b = cell("e_shut", "rom_iron", "btn_buy")
    if not (b and b["text"] == "Closed" and b["disabled"] and b["grey"] and "war" in b["tip"].lower()):
        fails.append("e_shut: Buy on a shut Exchange is %r" % ((b and (b["text"], b["disabled"], b["tip"])),))
    # A CLICK THAT DOES NOTHING IS NOT PROMISED: a fund's member, and a good while no page can chart it.
    tips = [c["tip"] for c in got["funds"][0] if c["xid"] == "row/row_name"]
    if not tips or any("Click" in t for t in tips):
        fails.append("funds: a member's name says %r" % (tips[:1],))
    words = [c["text"] + c["tip"] for c in got["e_no_chart"][0] if c["name"] in ("row_name", "footer_text", "footer_text2")]
    if len(words) < 20 or any("chart" in w for w in words):
        fails.append("e_no_chart: %r" % [w for w in words if "chart" in w][:2])
    if not any("Click to chart" in c["tip"] for c in got["trade"][0] if c["name"] == "row_name"):
        fails.append("trade: a good's name no longer says it opens the chart")
    text = {c["name"]: c["text"] for c in got["e_chart_bought"][0]}
    if text["chip_1_val"] != text["chip_2_val"] or text["chip_2_val"] == text["chip_3_val"] or "not moved" in (text.get("chart_note") or ""):
        fails.append("e_chart_bought: now %r, highest %r, lowest %r, note %r" % tuple(
            text.get(n) for n in ("chip_1_val", "chip_2_val", "chip_3_val", "chart_note")))
    if sum("refuses to sell" in c["text"] for c in got["e_log_grow"][0]) != 1:
        fails.append("e_log_grow: the refusal is not on the page once")
    b = cell("e_funds_first", "fd2", "btn_buy")
    if not (b and b["text"] == "Not open" and b["disabled"] and b["grey"] and "next turn" in b["tip"]):
        fails.append("e_funds_first: Buy on a fund that opens next turn is %r" % ((b and (b["text"], b["disabled"], b["tip"])),))
    # EVERY RACE'S OWN NAMES, and no article twice.
    import gen_zharr_exchange as Z
    for culture, r in sorted(Z.race_table().items()) if near else []:
        words = {v: " ".join(c["text"] for c in got["r_%s_%s" % (culture, v)][0] if c["text"]) for v in RACE_VIEWS}
        for view, want in (("trade", None), ("offer", r["offer_title"]), ("offer", r["patron"] + " grants"),
                           ("help", r["patron"] + "'s favour"), ("intro", r["patron"] + " takes goods")):
            if want and want not in words[view]:
                fails.append("%s, %s: nothing drawn containing %r" % (culture, view, want))
        rail = [c["text"] for c in got["r_%s_trade" % culture][0] if c["name"] in ("rail_name1", "rail_name2")]
        if " ".join(rail) != r["name"]:
            fails.append("%s: the rail reads %r, not %r" % (culture, rail, r["name"]))
        if "the the " in words["intro"].lower():
            fails.append("%s: the welcome says an article twice" % culture)
    names = " ".join(c["text"] for c in got["log"][0] if c["name"] == "row_trend")
    for want in ("Warehouse rent", "Offered", "demands", "of 25 lots", "Sell refused", "12,500 gold"):
        if want not in names:
            fails.append("log: no line containing %r" % want)
    for scene in ("intro", "intro_def"):
        text = " ".join(c["text"] for c in got[scene][0] if c.get("text"))
        for want in ("You are the", "Houses", "Pick a tab on the left"):
            if want not in text:
                fails.append("%s: nothing drawn containing %r" % (scene, want))
    for scene, want in (("e_orders_none", "No standing orders"), ("e_deals_none", "No faction"), ("e_contracts_none", "No contracts"),
                        ("e_bonds_none", "No house"), ("e_log_none", "Nothing yet"), ("e_shut", "EXCHANGE CLOSED"),
                        ("e_chart_none", "Nothing to show"), ("e_chart_off", "switched off"),
                        ("e_bonds_off", "The ones you hold still pay."), ("e_funds_first", "Opens at the start of next turn.")):
        if not any(want in c["text"] for c in got[scene][0]):
            fails.append("%s: nothing drawn containing %r" % (scene, want))
    if "deals are waiting" not in got["log"][1]:
        fails.append("log: the opener's tooltip does not name the deals: %r" % got["log"][1])
    for f in fails:
        print("FAIL", f)
    print("selftest %s: %d scenes" % ("ok" if not fails else "FAILED", len(SCENES)))
    return not fails


def main(argv):
    global SCREEN
    SCENES.update(race_scenes() if any(a.startswith("r_") for a in argv) else {})
    if "--large" in argv:
        set_large()
    if "--screen" in argv:
        SCREEN = tuple(int(v) for v in argv[argv.index("--screen") + 1].split("x"))
    if "--selftest" in argv:
        return 0 if selftest() else 1
    named = [a for a in argv if a in SCENES]
    for scene in named or [s for s in SCENES if edge(s) == ("--edge" in argv)]:
        out, comps, tips, stubbed, errs, missing = render(scene)
        print("%s  (%d components, %d tooltips)" % (out, len(comps), len(tips)))
        for e in errs:
            print("  LUA ERROR", e)
        for line in audit(comps):
            print("  WRONG", line)
        if stubbed:
            print("  no-op stubs reached:", ", ".join(stubbed))
        if missing:
            print("  art not found:", ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
