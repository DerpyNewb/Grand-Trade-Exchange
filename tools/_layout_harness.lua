-- WHERE EVERY ROW ACTUALLY LANDS, run against the shipped EX.layout.
--
-- Reported from a screenshot 2026-09-08: two rows drawn ON TOP of two others in the Houses
-- view, 22 names in 20 slots. Nothing that reads the source can see that - it is a question
-- about the SET of visible components and their y coordinates after a real layout pass, so
-- this stubs a panel and reads the coordinates back.
local SAVED = {}
cm = {
    add_first_tick_callback = function() end,
    add_loading_game_callback = function() end,
    add_saving_game_callback = function() end,
    callback = function() end,
    set_saved_value = function(_, k, v) SAVED[k] = v end,
    get_saved_value = function(_, k) return SAVED[k] end,
    get_local_faction_name = function() return "player" end,
    get_faction = function() return false end,
    turn_number = function() return 10 end,
}
core = { add_listener = function() end, get_ui_root = function() return ROOT end }
function out() end

-- A FAKE COMPONENT. Records what was done to it and nothing else.
local ALL = {}
local function comp(name, parent)
    local c = { name = name, x = 0, y = 0, vis = true, kids = {}, text = "" }
    c.MoveTo = function(_, x, y) c.x, c.y = x, y end
    c.Position = function() return c.x, c.y end
    c.Dimensions = function() return 900, 700 end
    c.Bounds = function() return 900, 700 end
    c.SetVisible = function(_, v) c.vis = v and true or false end
    c.Visible = function() return c.vis end
    -- PER-STATE, not one scalar - c.text ALONE cannot tell "written to every state" from
    -- "written to whichever one happened to be current", and that gap is the whole of the
    -- order ticket's blanking bug: SetStateText writes ONE state on the real engine, and a
    -- blank that skips the dual write set_text() does leaves "hover" holding the last
    -- commodity's numbers. c.text stays a mirror of the "standard" state so every scene
    -- written before the ticket existed keeps reading exactly what it always read.
    c.states = { standard = "" }
    c.cur = "standard"
    c.SetStateText = function(_, t)
        c.states[c.cur] = t
        c.text = c.states.standard or ""
    end
    -- RECORDED, not swallowed: the Offerings scene below asks which tooltip a button was left
    -- wearing, and a button whose tooltip is never written keeps the Trade view's.
    c.tip = nil
    c.SetTooltipText = function(_, t) c.tip = t end
    c.SetInteractive = function() end
    -- RECORDED, not swallowed, and for the fourth time in this file the same lesson: a stub
    -- that swallows the behaviour under test turns a real check green. A greyed button is the
    -- only thing that tells a player the market is shut BEFORE they click, and with this as a
    -- no-op a mutant that never disabled anything survived a full round (2026-09-16).
    c.disabled = false
    c.SetDisabled = function(_, v) c.disabled = v and true or false end
    -- AND THE SHADER, because SetDisabled on its own draws nothing: every "greyed" button in
    -- the mod looked live in game until EX.set_off added the greyscale (2026-09-25). A stub
    -- without these two would pcall-swallow the shader and pass a button that looks alive.
    c.shader = nil
    c.ShaderTechniqueSet = function(_, sh, all) c.shader, c.shader_all = sh, all end
    c.ShaderVarsSet = function(_, a, b) c.svars = { a, b } end
    -- RECORDED, not swallowed. "the icon cell is visible" is not "the icon was
    -- painted": EX.layout SHOWS every cell its table names, so a draw_chart that never
    -- touched the icon still leaves a visible - and blank, or worse, still carrying the
    -- previous commodity's picture - cell behind it. The image path is the only signal
    -- that says which of the two happened.
    c.img = nil
    c.SetImagePath = function(_, path) c.img = path end
    c.SetCanResizeWidth = function() end
    c.SetCanResizeHeight = function() end
    -- RECORDED, not swallowed, for the reason SetImagePath is. place() Resizes a cell
    -- to the width its layout table gives it, and set_text() forces any cell it writes
    -- to SetVisible(true) - so a cell left OUT of a layout table still draws, still
    -- carries text, and is still the width the LAST view gave it. Prose at a price
    -- column's width is 200px of an 850px paragraph and nothing raises.
    c.w, c.h = nil, nil
    -- THE THIRD ARGUMENT TOO: CA's Resize resizes CHILDREN by default ("optional, default
    -- value=true"), so a container resized without an explicit false stretches every cell
    -- placed over it - the ones place() gives no width stay stretched. Recorded, so the
    -- far-end scene can ask which it was (review finding, 2026-09-24).
    c.Resize = function(_, w, h, kids) c.w, c.h, c.kids_too = w, h, kids end
    c.SetState = function(_, st) c.cur = st end
    c.CurrentState = function() return c.cur end
    c.Id = function() return c.name end
    -- CA's own child enumeration, 0-based, which is what EX.layout hides by. The order is
    -- insertion order here; the engine's is its own, and nothing below depends on it.
    c.order = {}
    c.ChildCount = function() return #c.order end
    c.Find = function(_, j) return c.order[j + 1] end
    c.CreateComponent = function(_, n)
        -- CreateComponent with a name that already exists is a NO-OP here, which is the
        -- charitable reading. If the engine instead makes a SECOND sibling, the duplicate is
        -- unreachable by name and never placed or hidden - see the note in the check.
        -- comp() already registers in ALL; appending here too counted every row TWICE and
        -- made the clash report fire on rows against themselves.
        if not c.kids[n] then
            c.kids[n] = comp(n, c)
            c.order[#c.order + 1] = c.kids[n]
        end
    end
    if parent then
        parent.kids[name] = c
        parent.order[#parent.order + 1] = c
    end
    ALL[#ALL + 1] = c
    return c
end

ROOT = comp("root")
local PANEL, HOLDER

function find_uicomponent(from, name)
    if from == nil then return nil end
    if from.name == name then return from end
    for _, k in pairs(from.kids or {}) do
        local hit = find_uicomponent(k, name)
        if hit then return hit end
    end
    return nil
end
function is_uicomponent(c) return type(c) == "table" and c.MoveTo ~= nil end
function UIComponent(c) return c end

dofile([[%s]])
EX.store = SAVED

-- Build the panel by hand, the way EX.build_panel would, then let EX.layout do the work.
PANEL = comp(EX.PANEL, ROOT)
HOLDER = comp("rows_holder", PANEL)
for hid in pairs(EX.TIP_CELL) do comp(hid, PANEL) end
for _, m in ipairs(EX.MODES) do comp(EX.tab_name(m), PANEL) end
-- EVERY REMAINING PANEL CHILD ANY VIEW NAMES. The list above is what build_panel creates
-- by hand; this catches the ones only a layout table knows about - the deep chart, whose
-- components exist in the .twui.xml, are named ONLY by PANEL_LAYOUT_CHART, and were
-- therefore never created here at all. A component this harness does not create cannot
-- be seen to be left on screen, so the fault was invisible to it by construction.
-- Guarded: comp() overwrites parent.kids[name], so a second "rows_holder" would replace
-- HOLDER with an empty one and every row scene would report zero.
--
-- FOUND BY SCANNING EX FOR THE LAYOUT TABLES, NOT BY CALLING EX.panel_cells(). The first
-- version of this asked panel_cells() - the function under test - which made the harness
-- blind by construction: dropping PANEL_LAYOUT_CHART from the union meant the chart cells
-- were never created here either, so nothing was left visible and the mutant survived. A
-- check that reads its expectation from the code it is checking asserts only that the
-- code equals itself.
local MYCELLS, MYTABLES = {}, 0
for k, v in pairs(EX) do
    if type(v) == "table" and string.sub(k, 1, 12) == "PANEL_LAYOUT" then
        MYTABLES = MYTABLES + 1
        for _, e in ipairs(v) do MYCELLS[e[1]] = true end
    end
end
local missing = 0
for id in pairs(MYCELLS) do
    if not PANEL.kids[id] then comp(id, PANEL) end
    if not EX.panel_cells()[id] then missing = missing + 1 end
end
print("union tables=" .. MYTABLES .. " missing=" .. missing)
comp(EX.BUTTON, ROOT)

-- 1600x900, NOT 1920x1080: the panel grows with the screen since 2026-09-24 (EX.fit), and
-- 1600x900 is the small end - today's 920x736 layout to the pixel, 20 rows a page. Every scene
-- below is written against that. The far-end scenes at the bottom of this file change it.
EX.screen = function() return 1600, 900 end
-- THE SCROLLING LIST IS NOT BUILT HERE: these stub components cannot host one.
-- tools/_scroll_harness.lua measures the list; this file measures where EX.layout puts the
-- rows, with EX.list_key set by hand for a built list and nil for none.
EX.ensure_list = function() end
EX.place_button = function() end
local REAL_REFRESH = EX.refresh_panel      -- for the one scene that asks the real one
EX.refresh_panel = function() end
EX.faction_display = function(f) return f end
EX.icon = function() return nil end

local HOUSES = {}
for i = 1, 41 do HOUSES[i] = "skv_clan_" .. (i < 10 and "0" or "") .. i end
EX.houses = HOUSES
EX.LAYER2 = {}

-- The row components, created once and by the shipped EX.build_panel, from the instrument list as it stands now: a pool
-- mirrored here by hand would hide a pool cut short there. A row file's cells are EX.ROW_CELLS.
HOLDER.CreateComponent = function(_, n)
    if HOLDER.kids[n] then return end
    local r = comp(n, HOLDER)
    for _, cell in ipairs(EX.ROW_CELLS) do comp(cell, r) end
end
EX.built = false
EX.build_panel()

local function report(tag, extra)
    -- What SHOULD be on screen right now, straight off the mode - the check compares the
    -- rows actually visible against this, so a row from another view still showing counts.
    local want = {}
    for _, res in ipairs(EX.mode_instruments()) do
        want[EX.ROW .. "_" .. EX.short(res)] = true
    end
    local seen, clash = {}, {}
    local shown, stale = 0, 0
    for _, c in ipairs(ALL) do
        if c.vis and string.sub(c.name, 1, #EX.ROW) == EX.ROW then
            shown = shown + 1
            if not want[c.name] then stale = stale + 1 end
            local key = c.y
            if seen[key] then clash[#clash + 1] = seen[key] .. "+" .. c.name end
            seen[key] = c.name
        end
    end
    -- THE SAME RULE ONE LEVEL UP. A panel-level component this view does not name was
    -- never MoveTo'd, so it is still at the last view's coordinates - or, if no view has
    -- ever placed it, at the dock offset in the .twui.xml, which for the chart cells is
    -- the top-left of the panel, straight over the commodity list. Screenshotted
    -- 2026-09-09; the row count above was 0 and every check was green.
    local pwant = {}
    for _, e in ipairs(EX.panel_layout()) do pwant[e[1]] = true end
    local pstale, pfirst = 0, nil
    for id in pairs(MYCELLS) do
        local c = PANEL.kids[id]
        if c and c.vis and not pwant[id] then
            pstale = pstale + 1
            if not pfirst or id < pfirst then pfirst = id end
        end
    end
    print(tag .. " visible=" .. shown .. " clashes=" .. #clash .. " stale=" .. stale
        .. " pstale=" .. pstale .. (pfirst and (" pfirst=" .. pfirst) or "")
        .. (clash[1] and (" first=" .. clash[1]) or "")
        .. (extra or ""))
end

EX.mode = EX.MODE_HOUSES
EX.house_page = 1
EX.layout()
report("houses_p1")

-- WITH ITS LIST BUILT the house list is drawn WHOLE (2026-10-02) - every house at its own
-- index under the holder, the holder as tall as the list - and scrolled by moving the holder.
EX.list_key = "built"
EX.layout()
report("houses_all")
do
    local listed = EX.listed_houses()
    local at = true
    for i, h in ipairs(listed) do
        local r = HOLDER.kids[EX.ROW .. "_" .. EX.short(h)]
        if not (r and r.vis and r.y == HOLDER.y + (i - 1) * 34) then at = false end
    end
    print("houses_all_rows " .. #listed .. "," .. tostring(at) .. ","
          .. tostring(HOLDER.h == #listed * 34))
end
EX.list_key = nil

-- NOW PRUNE, the way EX.prune_houses does at turn start, and lay out again WITHOUT rebuilding
-- the row components. This is the shape the screenshot showed: rows that are no longer in the
-- instrument list, still visible, still where the last pass put them.
local kept = {}
local DROP = { [7] = true, [14] = true, [21] = true, [28] = true, [35] = true }
for i = 1, #HOUSES do if not DROP[i] then kept[#kept + 1] = HOUSES[i] end end
EX.houses = kept
EX.house_page = 1
EX.layout()
report("after_prune")

-- ...and DISCOVERY, which adds houses the panel has no component for.
local grown = {}
for i = 1, #kept do grown[i] = kept[i] end
for i = 1, 6 do grown[#grown + 1] = "skv_new_" .. i end
EX.houses = grown
EX.layout()
report("after_discover")

-- Back to the trade view: no house row may survive the switch.
EX.mode = EX.MODE_TRADE
EX.trade_page = 1
EX.layout()
report("trade_after")

-- TRADE PAGE 2, THE DEEP CHART. Not a mode change - the same view, one page across - and
-- the two scenes that follow are the ones that matter. On page 2 every commodity row and
-- every column header has to be gone; on the way BACK to page 1 the chart has to be gone.
-- The second of those is what shipped broken: the hide pass walked EX.HEADERS.trade, so
-- the chart's six panel-level components were never named by it and drew over the list.
EX.trade_page = 2
EX.layout()
report("chart_p2")

EX.trade_page = 1
EX.layout()
report("trade_p1_back")

-- TRADE PAGE 3, THE STANDING-ORDER LEDGER. A LADDER - two orders on res_gems at different
-- rungs, plus one on res_dyes - because that IS the feature: the user chose a free list
-- capped at EX.ORDER_MAX with several orders allowed on one instrument, over one slot per
-- instrument, and laddering is the stated reason. Rows keyed by RESOURCE (the old
-- EX.ROW .. "_" .. EX.short(res) naming) would put both gem rungs on the SAME physical
-- component - three orders, two visible rows, and Cancel on either one removing whichever
-- rung the collapsed row happened to be showing. Rows are keyed by ORDER INDEX instead
-- ("ord1".."ordN" - see EX.mode_instruments and EX.order_of_row), so this scene is what
-- proves three orders draw three rows and each Cancel click hits the rung it was clicked on.
EX.orders = {
    { res = "res_gems", side = "b", cmp = "le", rung = 28 },  -- first gem rung
    { res = "res_gems", side = "b", cmp = "le", rung = 20 },  -- second gem rung
    { res = "res_dyes", side = "s", cmp = "ge", rung = 30 },  -- the other commodity
}
EX.trade_page = 3
EX.layout()
-- MISSING, SPECIFIC TO PANEL_LAYOUT_ORDERS - not the same number as the "union missing="
-- line above, though it is built the same way: a cell this table names that
-- EX.panel_cells() does not carry can never be taken off screen by EX.layout, and draws at
-- its last coordinates over whatever the next view puts there.
local missing_ord = 0
for _, e in ipairs(EX.PANEL_LAYOUT_ORDERS) do
    if not EX.panel_cells()[e[1]] then missing_ord = missing_ord + 1 end
end
-- EACH ROW'S OWN ORDER, not just how many rows there are. Rungs stand in for the order
-- sentence EX.order_text would draw (EX.order_text's own wording is pinned separately in
-- _orders_harness.lua) - 28/20/30 are three different numbers, so a row answering the wrong
-- one is caught the same way a wrong sentence would be. "nil" if the row resolves to nothing.
local function row_rung(i)
    local o = EX.order_of_row(EX.ROW .. "_ord" .. i)
    return o and tostring(o.rung) or "nil"
end
report("orders_p3", " rows=" .. #EX.orders .. " missing=" .. missing_ord
    .. " r1=" .. row_rung(1) .. " r2=" .. row_rung(2) .. " r3=" .. row_rung(3))

-- CANCEL THE FIRST GEM RUNG - exactly what clicking Cancel on row 1 sends: the row's OWN
-- resolved order, not its position in the list. EX.cancel_order is the model half of
-- EX.order_cancel_send; the network round trip is covered in _orders_harness.lua.
local o1 = EX.order_of_row(EX.ROW .. "_ord1")
EX.cancel_order(o1.res, o1.side, o1.cmp, o1.rung)
EX.layout()
-- BOTH SURVIVORS CHECKED, NOT JUST THE FIRST. table.remove shifted the second gem rung down
-- to slot 1 and dyes to slot 2 - querying only row 1 here would read right even under the
-- mutation that always answers EX.orders[1], because row 1 legitimately IS EX.orders[1].
-- Row 2 is what tells them apart: correct code says dyes (30), the mutation still says 20.
report("orders_ladder_cancel1", " left=" .. #EX.orders
    .. " r1=" .. row_rung(1) .. " r2=" .. row_rung(2))

-- ...AND THE REMAINING GEM RUNG, LEAVING ONLY THE OTHER COMMODITY'S ORDER STANDING.
local o1b = EX.order_of_row(EX.ROW .. "_ord1")
EX.cancel_order(o1b.res, o1b.side, o1b.cmp, o1b.rung)
EX.layout()
report("orders_ladder_cancel2", " left=" .. #EX.orders .. " r1=" .. row_rung(1))

-- ...AND PAGING BACK LEAVES NOTHING OF THE LEDGER STANDING - the same fault the chart page
-- shipped with: a row or a header this view does not name keeps the coordinates the ledger
-- left it at and draws over the list.
EX.trade_page = 1
EX.layout()
report("trade_p1_orders_back")
EX.orders = {}

-- THE INTRODUCTION, and the way out of it. It is the only view a player does not choose -
-- EX.show puts them in it - so it is also the only one whose exit nothing else exercises.
-- Two things have to hold: its own cells are placed on the way in, and NONE of them is left
-- on screen on the way out. The second is the fault the chart page shipped with, and this
-- view is more exposed to it than the chart was: it has no column headers, so every cell the
-- trade view expects is one this view never places.
EX.mode = EX.MODE_INTRO
EX.layout()
report("intro")

EX.mode = EX.MODE_TRADE
EX.trade_page = 1
EX.layout()
report("after_intro")

-- ONCE, AND ONLY ONCE. Every scene above draws the introduction; none of them can tell a page
-- shown once from a page shown on every opening, which is the failure a player would actually
-- report. Three states, all worth pinning: unseen on a fresh campaign, retired by LEAVING and
-- not by arriving, and still retired afterwards.
--
-- A TAG OF ITS OWN, not "intro" again: report() and this line both feed one dict keyed by tag,
-- so reusing it would silently drop the scene's own counts.
EX.store = {}
local seen_fresh = EX.intro_seen()
EX.mode = EX.MODE_INTRO
local seen_arrived = EX.intro_seen()
EX.set_mode(EX.MODE_TRADE)
local seen_left = EX.intro_seen()
print("intro_once fresh=" .. tostring(seen_fresh)
    .. " arrived=" .. tostring(seen_arrived)
    .. " left=" .. tostring(seen_left))

-- ...AND THE DRAW: what each card was given to say and show. That it fits its box is preview_exchange.py's to find.
EX.mode = EX.MODE_INTRO
EX.layout()
EX.draw_intro(PANEL)
do
    local want, heads, texts, pics, rows = #EX.intro_lines(), 0, 0, 0, 0
    for i = 1, want do
        local id = "intro_" .. i
        local function up(n) local c = PANEL.kids[id .. n] return c and c.vis and c or nil end
        if up("_head") and up("_head").text ~= "" then heads = heads + 1 end
        if up("_l1") and up("_l1").text ~= "" then texts = texts + 1 end
        if up("_icon") and up("_icon").img then pics = pics + 1 end
    end
    for _, r in pairs(HOLDER.kids) do if r.vis then rows = rows + 1 end end
    print("intro_draw want=" .. want .. " heads=" .. heads .. " texts=" .. texts .. " pics=" .. pics
        .. " rows=" .. rows)
end

-- ---------------------------------------------------------------- THE CHART'S OWN LABELS
-- Laying the chart out proves its cells are placed and hidden. It says nothing about what
-- they SAY, and a label is a panel-level component: it keeps its last text forever unless
-- something writes over it. So chart furs, click away, and the furs price scale is still
-- standing beside "No commodity chosen" - the same class of fault as the log rows keeping
-- another commodity's icon, and equally invisible to a layout pass.
local CHART_CELLS = { "chart_y_hi", "chart_y_mid", "chart_y_lo",
                      "chart_x_left", "chart_x_mid", "chart_x_right" }

local function report_chart(tag)
    local filled = 0
    for _, n in ipairs(CHART_CELLS) do
        local c = PANEL.kids[n]
        if c and c.vis and c.text ~= "" then filled = filled + 1 end
    end
    local ic = PANEL.kids["chart_icon"]
    print(tag .. " filled=" .. filled
        .. " icon=" .. ((ic and ic.vis and ic.img) and 1 or 0))
end

EX.mode = EX.MODE_TRADE
EX.trade_page = 2
EX.layout()

local CRES = EX.instruments()[1]
EX.selected = CRES
-- EX.icon was stubbed to nil at the top of this file for the row scenes. The chart's icon
-- cell is exactly the thing under test here, so give it a path back - what is being checked
-- is that draw_chart SHOWS the cell for a chosen commodity and HIDES it for none, which is
-- the branch a stale picture would come from. paint_icon short-circuits before calling this
-- when nothing is chosen, so the nil case is still reached honestly.
EX.icon = function(r) return r and "ui/chart_test.png" or nil end
EX.shock, EX.shock_why = EX.shock or {}, EX.shock_why or {}

-- A FULL BUFFER: every tick has a bar under it, so all six labels carry text.
local full = {}
-- %% IS DOUBLED: this whole file is a Python format string (the dofile path is its one
-- substitution), so a lone %% here is a format directive and the harness never runs.
for i = 1, EX.DEEP_BARS do full[i] = 10 + (i %% 7) end
EX.deep = { [CRES] = full }
EX.draw_chart()
report_chart("chart_full")

-- FOUR TURNS IN: the bars are packed at the right, so the first and middle ticks have no bar
-- over them and must be blank rather than naming a turn from before the campaign began.
EX.deep = { [CRES] = { 12, 9, 14, 11 } }
EX.draw_chart()
report_chart("chart_short")

-- NOTHING CHOSEN. Every label blank, the icon down. This is the state the stale text shows up
-- in, and it is reached by a click, not by a page change - EX.layout never runs.
EX.selected = nil
EX.draw_chart()
report_chart("chart_none")

-- ---------------------------------------------------------------------- THE ORDER TICKET
-- Same page, same draw_chart(), and the same stale-text fault class as the axis labels just above.
-- What makes this different is that ten of these are BUTTONS with a hover state, and a blank that only reaches "standard" - skipping the
-- dual write EX.TWO_STATE_CELLS and set_text exist for - leaves "hover" still showing the
-- last commodity's numbers. c.text alone (a single scalar) cannot see that, which is why
-- comp() above now tracks c.states per state name.
local function ticket_all_texted(name)
    local c = PANEL.kids[name]
    if not c then return false end
    if EX.TWO_STATE_CELLS[name] then
        return (c.states.standard or "") ~= "" and (c.states.hover or "") ~= ""
    end
    return (c.text or "") ~= ""
end
local function ticket_any_texted(name)
    local c = PANEL.kids[name]
    if not c then return false end
    if EX.TWO_STATE_CELLS[name] then
        return (c.states.standard or "") ~= "" or (c.states.hover or "") ~= ""
    end
    return (c.text or "") ~= ""
end

-- CHOSEN: every part must carry text in EVERY state a two-state cell has, not just the one
-- SetStateText happened to leave current - AND be VISIBLE. report()'s own
-- pstale cannot stand in for that second half: these are named by
-- EX.PANEL_LAYOUT_CHART whether or not anything is selected, so pstale (visible AND NOT
-- WANTED by this page) reads 0 whichever way clear_ticket()'s SetVisible(false) call goes -
-- it has nothing to say about a component this page legitimately owns.
EX.selected = CRES
EX.draw_chart()
local ticket_full, ticket_shown = 0, 0
for _, n in ipairs(EX.TICKET_CELLS) do
    if ticket_all_texted(n) then ticket_full = ticket_full + 1 end
    local c = PANEL.kids[n]
    if c and c.vis then ticket_shown = ticket_shown + 1 end
end

-- NOTHING CHOSEN: ANY state still carrying text counts against the blank pass - a cell
-- cleared in "standard" alone but still hover-lit from the last commodity is still telling
-- the player something - and now NONE may still be visible either. A component blanked but
-- left showing is ten empty buttons sitting under "No commodity chosen" inviting a click
-- that silently does nothing (the ticket_click guard eats it, but nothing on screen says so).
EX.selected = nil
EX.draw_chart()
local ticket_blank, ticket_shown_none = 0, 0
for _, n in ipairs(EX.TICKET_CELLS) do
    if ticket_any_texted(n) then ticket_blank = ticket_blank + 1 end
    local c = PANEL.kids[n]
    if c and c.vis then ticket_shown_none = ticket_shown_none + 1 end
end

-- report(), not report_chart(): the ticket scene is folded into check_layout's own `scenes`
-- tuple (it needs the clashes/stale/pstale triple every other page-2 scene gets), where
-- report_chart's shape has none of those fields.
report("ticket_p2", " text=" .. ticket_full .. " blank=" .. ticket_blank
    .. " shown=" .. ticket_shown .. " shown_none=" .. ticket_shown_none)

EX.selected = CRES
-- AND WITH THE SWITCH OFF IT IS NOT ON SCREEN AT ALL. The chart page answers to deep_history,
-- not to the orders switch, so with orders off the ticket used to sit there fully drawn and
-- fully live while the ledger page holding the only Cancel button no longer existed. The
-- model refuses the placement (EX.place_order_check), but a Place button that looks live and
-- silently refuses forever is the complaint, not the fix.
local real_feature = EX.feature
EX.feature = function(k) if k == "orders" then return false end return real_feature(k) end
EX.draw_ticket(PANEL, CRES)
local t_off_shown, t_off_text = 0, 0
for _, n in ipairs(EX.TICKET_CELLS) do
    if ticket_any_texted(n) then t_off_text = t_off_text + 1 end
    local c = PANEL.kids[n]
    if c and c.vis then t_off_shown = t_off_shown + 1 end
end
print("ticket_off shown=" .. t_off_shown .. " text=" .. t_off_text)
EX.feature = real_feature
EX.trade_page = 1

-- EX.IN_LAYOUT HAS TO BE ABLE TO SAY NO ------------------------------------------------------
-- It is the guard that stops EX.refresh_panel writing - and therefore SHOWING, because
-- set_text calls SetVisible(true) - a cell the current view does not own. A guard that always
-- answers true is the same bug with a check in front of it, and the static check that reads
-- the guard out of the source text cannot tell the two apart. Reported live 2026-09-11: the
-- amount button drawn across the Ownership view's Cartel premium header.
EX.mode = EX.MODE_TRADE
EX.trade_page = 1
local il_trade = tostring(EX.in_layout("btn_amount"))
EX.mode = EX.MODE_STATS
local il_stats = tostring(EX.in_layout("btn_amount"))
EX.mode = EX.MODE_TRADE
local il_never = tostring(EX.in_layout("btn_nonesuch"))
print("inlayout trade=" .. il_trade .. " stats=" .. il_stats .. " never=" .. il_never)

-- ONE ROW OF THE DEALS PAGE, DRAWN FOR REAL --------------------------------------------------
-- EX.deal_cells decides every string on this row and is asserted commodity by commodity in the
-- books harness. What NOTHING could see until this section existed is whether the draw writes
-- what it decided: two mutants - SetDisabled(false), and a button label hardcoded over the one
-- EX.deal_cells returned - survived a full round on 2026-09-16 with these lines inside
-- EX.refresh_panel, which no harness can run. EX.draw_deal_row is now a top-level function for
-- the same reason EX.draw_chart and EX.draw_intro are, and this drives it.
EX.mode = EX.MODE_DEALS
EX.snap = { ai_deals = true }
EX.current["res_rom_iron"] = EX.neutral_rung()
EX.deals = {
    -- The counterparty SELLS, so the player BUYS - the one side a refusal may reach.
    { fac = "house_a", res = "res_rom_iron", side = "sell", lots = 3, px = 940,  turn = 10 },
    -- The counterparty BUYS, so the player SELLS. Selling stays open with the market shut.
    { fac = "house_b", res = "res_rom_iron", side = "buy",  lots = 1, px = 1060, turn = 10 },
}
local DR1 = comp("deal_row_1", HOLDER)
local DR2 = comp("deal_row_2", HOLDER)
local DR3 = comp("deal_row_3", HOLDER)
for _, r in ipairs({ DR1, DR2, DR3 }) do
    for _, cell in ipairs({ "icon", "row_name", "row_trend", "row_price", "row_sell",
                            "row_hold", "btn_buy" }) do
        comp(cell, r)
    end
end
-- STALE TEXT IN EVERY CELL FIRST. A row the draw never touches is not blank - it is a fixed
-- pool row still carrying the last page, which is the fault the SetVisible(false) below is for.
for _, r in ipairs({ DR1, DR2, DR3 }) do
    for _, cell in ipairs({ "row_name", "row_trend", "btn_buy" }) do
        find_uicomponent(r, cell):SetStateText("STALE")
    end
end

local real_refusal = EX.buy_refusal
EX.buy_refusal = function() return "the market is shut", "Closed" end
EX.draw_deal_row(DR1, 1)
EX.draw_deal_row(DR2, 2)
EX.buy_refusal = real_refusal
EX.draw_deal_row(DR3, 3)

local function cell(r, n) return find_uicomponent(r, n).text end
local function btn(r) return find_uicomponent(r, "btn_buy") end
print("deal_draw name=" .. cell(DR1, "row_name")
    .. " buyside=" .. cell(DR1, "btn_buy") .. "/" .. tostring(btn(DR1).disabled)
    .. " sellside=" .. cell(DR2, "btn_buy") .. "/" .. tostring(btn(DR2).disabled)
    -- BOTH STATES. btn_buy is in EX.TWO_STATE_CELLS, so a label written to "standard" alone
    -- leaves hover holding the previous view's word - shown to the one player already pointing
    -- at it. This is the order ticket's blanking bug, on a button that spends gold.
    .. " hover=" .. tostring(btn(DR1).states.hover)
    .. " icon=" .. tostring(find_uicomponent(DR1, "icon").img ~= nil)
    -- PAST THE END: hidden, and its stale text is irrelevant because nothing draws it.
    .. " pastend=" .. tostring(DR3.vis) .. "/" .. cell(DR3, "row_name"))
EX.mode = EX.MODE_TRADE

-- THE CONTRACTS PAGE, page 2 of the Deals tab (2026-09-29) ---------------------------------
-- Two offers and three open contracts, one per status the button can show: Ready (the player
-- holds the goods), Short (the treasury read fails here, so the gold cannot be shown) and At
-- war. Turn 10: the first contract is due on 11, "next turn".
-- A card's own line, without the quiet colour the draw gives every one (tools/preview_exchange.py checks the colour).
local function line_of(row)
    return (string.gsub(string.gsub(cell(row, "row_trend"), "%%[%%[col:ui_font_faded_grey_beige%%]%%]", ""), "%%[%%[/col%%]%%]$", ""))
end
local function us(s) return (string.gsub(tostring(s), " ", "_")) end
EX.mode = EX.MODE_DEALS
EX.snap = { ai_deals = true, ai_forwards = true }
EX.deals = { { fac = "house_a", res = "res_rom_iron", side = "sell", lots = 1, px = 940, turn = 10 } }
EX.fwd_offers = {
    { fac = "house_c", res = "res_rom_iron", side = "buy",  lots = 1, px = 1060, turn = 10, due = 7 },
    { fac = "house_d", res = "res_rom_iron", side = "sell", lots = 2, px = 940,  turn = 10, due = 5 },
}
EX.forwards = {
    { fac = "house_e", res = "res_rom_iron", side = "buy",  lots = 1, px = 1100, at = 11 },
    { fac = "house_f", res = "res_rom_iron", side = "sell", lots = 1, px = 900,  at = 14 },
    { fac = "house_g", res = "res_rom_iron", side = "buy",  lots = 1, px = 1100, at = 12 },
}
-- THE PAGE LIST: on with the switch; off with nothing open; still there with a contract open.
local pg_on = #EX.deals_pages()
local keep_fw = EX.forwards
EX.snap = { ai_deals = true, ai_forwards = false }
EX.forwards = {}
local pg_off = #EX.deals_pages()
EX.forwards = keep_fw
local pg_open = #EX.deals_pages()
EX.snap = { ai_deals = true, ai_forwards = true }
-- BY THE SUB-TAB, the way a player gets there (2026-09-30; it was page 2 of the arrows).
EX.deal_page = 1
local v1 = EX.view()
local foot1a, foot1b = EX.deals_footer()
EX.sub_click(2)
print("fwd_nav pages=" .. pg_on .. "/" .. pg_off .. "/" .. pg_open .. " view1=" .. v1
    .. " view2=" .. EX.view()
    .. " foot=" .. us(foot1a) .. "/" .. tostring(foot1b))
report("contracts_p2")
-- WHAT THE SLOTS DRAW: label and greyed-or-live per slot, or hidden. Deals has two sections,
-- so the third slot - placed, because the bonds page shares this layout - must be hidden.
local function subs()
    local t = {}
    for i = 1, EX.SUB_SLOTS do
        local c = PANEL.kids[EX.sub_name(i)]
        t[#t + 1] = c.vis and (us(c.text) .. ":" .. (c.disabled and "off" or "on")) or "hidden"
    end
    local on = PANEL.kids["sub_on"]
    return table.concat(t, ",") .. "/" .. (on.vis and us(on.text) or "hidden")
end
EX.draw_sections(PANEL)
print("sub_draw contracts=" .. subs())
local real_held, real_tier = EX.held, EX.treaty_tier
EX.held = function() return 100 end
EX.treaty_tier = function(f) return (f == "house_g") and "war" or "free" end
local FW = {}
for k = 1, 6 do
    FW[k] = HOLDER.kids[EX.ROW .. "_fw" .. k]
    find_uicomponent(FW[k], "row_name"):SetStateText("STALE")
    EX.draw_fwd_row(FW[k], k)
end
local function fw(k)
    local b = find_uicomponent(FW[k], "btn_buy")
    return us(line_of(FW[k])) .. "/" .. us(cell(FW[k], "row_hold")) .. "/"
        .. us(b.text) .. "/" .. us(b.states.hover) .. "/" .. tostring(b.disabled)
end
print("fwd_draw o1=" .. fw(1) .. " o2=" .. fw(2) .. " c1=" .. fw(3) .. " c2=" .. fw(4)
    .. " c3=" .. fw(5) .. " name=" .. cell(FW[1], "row_name")
    .. " pastend=" .. tostring(FW[6].vis))
local foot2a, foot2b = EX.deals_footer()
print("fwd_foot l1=" .. us(foot2a) .. " l2=" .. us(foot2b))
-- AT SIX OPEN, an offer's button reads Full and is greyed; the contracts are unchanged.
EX.forwards = {}
for i = 1, EX.FWD_OPEN_MAX do
    EX.forwards[i] = { fac = "house_e", res = "res_rom_iron", side = "buy", lots = 1, px = 1, at = 20 }
end
EX.draw_fwd_row(FW[1], 1)
print("fwd_full o1=" .. fw(1))
EX.forwards = keep_fw
EX.held, EX.treaty_tier = real_held, real_tier
-- THE CLICK: an offer's Take sends fwd/<index>; a contract row's button sends nothing.
local SENT = {}
local real_send = EX.mp_send
EX.mp_send = function(op, arg) SENT[#SENT + 1] = op .. "/" .. tostring(arg) end
EX.row_click("btn_buy", EX.ROW .. "_fw2")
EX.row_click("btn_buy", EX.ROW .. "_fw3")
EX.row_click("row_name", EX.ROW .. "_fw1")
EX.mp_send = real_send
print("fwd_click sent=" .. table.concat(SENT, ","))
-- THE OPENER: one contract delivers next turn (at = 11 on turn 10).
EX.deals = {}
EX.refresh_button_tip()
print("fwd_news due=" .. tostring(string.find(ROOT.kids[EX.BUTTON].tip or "",
    "1 contract delivers at the start of next turn.", 1, true) ~= nil))
EX.fwd_offers, EX.forwards, EX.deals = {}, {}, {}
EX.refresh_button_tip()
print("fwd_news quiet=" .. tostring(string.find(ROOT.kids[EX.BUTTON].tip or "",
    "contract", 1, true) == nil))
EX.deal_page = 1
EX.snap = nil
EX.mode = EX.MODE_TRADE

-- THE INDEX PAGE, the last page of the Houses tab (2026-09-29) --------------------------------
-- 21 of the 41 clans are the player's culture, so the index has 21 members against 19 member
-- rows: two are cut, and the footer must say so. Prices 1010..1210 put the level at 1110.
EX.mode = EX.MODE_HOUSES
EX.houses = HOUSES
EX.house_set = nil
local real_gone_i, real_price_i, real_cult_i = EX.house_gone, EX.price, EX.culture_cache
local real_closed_i = EX.market_closed
EX.house_gone = function() return false end
EX.market_closed = function() return nil end
EX.culture_cache = { player = "cc" }
local PXI = {}
for i = 1, #HOUSES do
    EX.culture_cache[HOUSES[i]] = (i <= 21) and "cc" or "zz"
    if i <= 21 then PXI[HOUSES[i]] = 1000 + i * 10 end
end
EX.price = function(r) return PXI[r] or real_price_i(r) end
EX.store[EX.SAVE_INDEX .. "cc"] = nil
EX.human_list = nil
EX.index_sync(true)
EX.set_index_units(10)
-- BY THE SUB-TAB, from page 1 of the list.
EX.house_page = 1
EX.sub_click(2)
local irows = EX.mode_instruments()
print("idx_nav view=" .. EX.view() .. " rows=" .. #irows
    .. " first=" .. irows[1] .. " second=" .. tostring(irows[2]))
report("index_p")
local IR = HOLDER.kids[EX.ROW .. "_idx"]
for _, n in ipairs({ "row_name", "btn_buy", "btn_sell" }) do
    find_uicomponent(IR, n):SetStateText("STALE")
end
EX.draw_index_row(IR)
local function ib(r, n)
    local c = find_uicomponent(r, n)
    return us(c.text) .. "/" .. us(c.states.hover) .. "/" .. tostring(c.disabled)
end
print("idx_row name=" .. us(cell(IR, "row_name")) .. " price=" .. cell(IR, "row_price")
    .. " div=" .. cell(IR, "row_sell") .. " divmodel=+" .. EX.index_dividend_lot("cc")
    .. " line=" .. us(line_of(IR)) .. " held=" .. us(cell(IR, "row_hold"))
    .. " buy=" .. ib(IR, "btn_buy") .. " sell=" .. ib(IR, "btn_sell")
    .. " spark=" .. tostring(find_uicomponent(IR, "spark").vis)
    .. " icon=" .. tostring(find_uicomponent(IR, "icon").img))
-- EVERY MEMBER ROW: the house's numbers, and no button left on screen.
local shown_btn = 0
for i = 2, #irows do
    local r = EX.row(HOLDER, irows[i])
    EX.draw_index_member(r, irows[i])
    for _, n in ipairs({ "btn_buy", "btn_sell" }) do
        if find_uicomponent(r, n).vis then shown_btn = shown_btn + 1 end
    end
end
local M1 = EX.row(HOLDER, irows[2])
print("idx_member name=" .. cell(M1, "row_name") .. " price=" .. cell(M1, "row_price")
    .. " share=" .. cell(M1, "row_supply") .. " buttons=" .. shown_btn)
print("idx_foot l1=" .. us(EX.index_footer()))
-- UNDER THE WAR LOCK Buy greys and says Closed; with less than a lot held, Sell greys.
EX.market_closed = function() return HOUSES[1] end
EX.set_index_units(0)
EX.draw_index_row(IR)
print("idx_shut buy=" .. ib(IR, "btn_buy") .. " sell=" .. ib(IR, "btn_sell"))
EX.market_closed = function() return nil end
-- SHORT OF ONE LOT (2026-09-30): greyed "No gold" with the two numbers, not a live button whose
-- click is refused in the Log. Seen in play: four refused index buys, nothing on screen. Exactly
-- one lot's gold is enough.
local real_gf_i, real_tier_poor = cm.get_faction, EX.treaty_tier
EX.treaty_tier = function() return "free" end
cm.get_faction = function() return { treasury = function() return 1109 end } end
EX.draw_index_row(IR)
print("idx_poor buy=" .. ib(IR, "btn_buy") .. " tip=" .. us(find_uicomponent(IR, "btn_buy").tip))
-- AND THE MARKET'S OWN REFUSAL STILL NAMES ITSELF when both apply.
EX.market_closed = function() return HOUSES[1] end
EX.draw_index_row(IR)
print("idx_poor shut=" .. ib(IR, "btn_buy"))
EX.market_closed = function() return nil end
cm.get_faction = function() return { treasury = function() return 1110 end } end
EX.draw_index_row(IR)
print("idx_poor exact=" .. ib(IR, "btn_buy"))
cm.get_faction, EX.treaty_tier = real_gf_i, real_tier_poor
EX.draw_index_row(IR)
-- THE CLICK: the index row's two buttons send idx; a member row's buttons and a name send
-- nothing, and a name click does not pick a commodity for the Trade page.
local ISENT = {}
local real_send_i = EX.mp_send
EX.mp_send = function(op, arg) ISENT[#ISENT + 1] = op .. "/" .. tostring(arg) end
EX.amount = 5
EX.selected = nil
EX.row_click("btn_buy", EX.ROW .. "_idx")
EX.row_click("btn_sell", EX.ROW .. "_idx")
EX.row_click("btn_buy", EX.ROW .. "_" .. EX.short(irows[2]))
EX.row_click("row_name", EX.ROW .. "_" .. EX.short(irows[2]))
EX.mp_send = real_send_i
EX.amount = 1
print("idx_click sent=" .. table.concat(ISENT, ",") .. " selected=" .. tostring(EX.selected))
-- ONE HOUSE OF YOUR CULTURE: the page is still there and says why there is no index.
EX.store[EX.SAVE_INDEX .. "cc"] = nil
EX.culture_cache = { player = "cc", [HOUSES[1]] = "cc" }
EX.index_sync(true)
EX.draw_index_row(IR)
print("idx_none buy=" .. ib(IR, "btn_buy") .. " rows=" .. #EX.mode_instruments()
    .. " line=" .. us(line_of(IR)))
EX.store[EX.SAVE_INDEX .. "cc"] = nil
EX.set_index_units(0)
EX.house_gone, EX.price, EX.culture_cache = real_gone_i, real_price_i, real_cult_i
EX.market_closed = real_closed_i
EX.house_page = 1
EX.mode = EX.MODE_TRADE

-- THEMED FUNDS ON THE FUNDS TAB (2026-09-30) -------------------------------------------------
-- The index scene's world plus two funds injected for "cc": three real commodities, and a house
-- fund over the 20 "zz" clans - three more than fit under three fund rows, so the cut shows.
EX.mode = EX.MODE_HOUSES
EX.houses = HOUSES
EX.house_set = nil
local real_gone_f, real_price_f, real_cult_f = EX.house_gone, EX.price, EX.culture_cache
local real_closed_f, real_unav_f = EX.market_closed, EX.unavailable
EX.house_gone = function() return false end
EX.market_closed = function() return nil end
EX.unavailable = function() return false end
EX.culture_cache = { player = "cc" }
local PXF = {}
for i = 1, #HOUSES do
    EX.culture_cache[HOUSES[i]] = (i <= 21) and "cc" or "zz"
    PXF[HOUSES[i]] = 1000 + i * 10
end
-- TIMBER ABOVE IRON, so the share order (Timber, Iron, Salt) is not the catalogue order.
PXF.res_rom_iron, PXF.res_rom_timber, PXF.res_rom_lead = 1200, 1300, 600
EX.price = function(r) return PXF[r] or real_price_f(r) end
EX.FUNDS.cc = {
    { id = "t_goods", name = "Tg", goods = { "res_rom_iron", "res_rom_timber", "res_rom_lead" } },
    { id = "t_house", name = "Th", peoples = "the Zz", cultures = { "zz" } },
}
EX.snap = { funds = true }
for _, k in ipairs({ EX.SAVE_INDEX .. "cc", EX.SAVE_FUND .. "t_goods", EX.SAVE_FUND .. "t_house" }) do
    EX.store[k] = nil
end
EX.human_list = nil
EX.index_sync(true)
EX.house_page = 1
EX.fund_sel = 3
EX.sub_click(2)
local frows = EX.mode_instruments()
print("fund_rows n=" .. #frows .. " max=" .. EX.MAX_ROWS .. " a=" .. frows[1] .. " b=" .. frows[2]
    .. " c=" .. frows[3] .. " d=" .. tostring(frows[4]) .. " sel=" .. EX.fund_sel)
local IRF = HOLDER.kids[EX.ROW .. "_idx"]
local FD2 = HOLDER.kids[EX.ROW .. "_fd2"]
local FD3 = HOLDER.kids[EX.ROW .. "_fd3"]
EX.draw_funds(HOLDER)
print("fund_row idx=" .. us(cell(IRF, "row_name")) .. " name=" .. us(cell(FD2, "row_name"))
    .. " iline=" .. us(line_of(IRF)) .. " line=" .. us(line_of(FD2))
    .. " div=" .. cell(FD2, "row_sell") .. " buy=" .. ib(FD2, "btn_buy")
    .. " tip=" .. us(find_uicomponent(FD2, "row_name").tip)
    .. " house=" .. us(cell(FD3, "row_name")))
-- A NAME CLICK SELECTS THE FUND and lists its members, heaviest first, buttons hidden.
EX.row_click("row_name", EX.ROW .. "_fd2")
local g = EX.mode_instruments()
local gm = {}
for i = 4, #g do gm[#gm + 1] = g[i] end
print("fund_goods n=" .. #g .. " sel=" .. EX.fund_sel .. " members=" .. table.concat(gm, ","))
local gl1 = EX.draw_funds(HOLDER)
local GM = EX.row(HOLDER, "res_rom_lead")
print("fund_gm name=" .. us(cell(GM, "row_name")) .. " price=" .. cell(GM, "row_price")
    .. " div=" .. cell(GM, "row_sell") .. " share=" .. cell(GM, "row_supply")
    .. " buttons=" .. tostring(find_uicomponent(GM, "btn_buy").vis)
    .. " sel=" .. us(cell(FD2, "row_name")))
print("fund_gfoot l1=" .. us(gl1))
EX.row_click("row_name", EX.ROW .. "_fd3")
local hh = EX.mode_instruments()
EX.draw_funds(HOLDER)
print("fund_hfund n=" .. #hh .. " sel=" .. EX.fund_sel)
-- THE CLICK: a fund's Buy sends its id; the index's does not; a member's sends nothing.
local FSENT = {}
local real_send_f = EX.mp_send
EX.mp_send = function(op, arg) FSENT[#FSENT + 1] = op .. "/" .. tostring(arg) end
EX.amount = 5
EX.row_click("btn_buy", EX.ROW .. "_fd2")
EX.row_click("btn_sell", EX.ROW .. "_idx")
EX.row_click("btn_buy", EX.ROW .. "_" .. EX.short(hh[4]))
EX.mp_send = real_send_f
EX.amount = 1
print("fund_click sent=" .. table.concat(FSENT, ","))
-- LEAVING AND COMING BACK starts on the index again.
EX.sub_click(1)
EX.sub_click(2)
print("fund_reset sel=" .. EX.fund_sel)
-- NO HOUSES OF THEIRS LISTED: the house fund's Buy says so.
EX.store[EX.SAVE_FUND .. "t_house"] = nil
EX.draw_funds(HOLDER)
print("fund_nofund buy=" .. ib(FD3, "btn_buy"))
-- AND OFF THIS PAGE THE FUND ROWS ARE HIDDEN.
EX.mode = EX.MODE_TRADE
EX.layout()
print("fund_hidden fd2=" .. tostring(FD2.vis))
for _, k in ipairs({ EX.SAVE_INDEX .. "cc", EX.SAVE_FUND .. "t_goods", EX.SAVE_FUND .. "t_house" }) do
    EX.store[k] = nil
end
EX.FUNDS.cc = nil
EX.snap = nil
EX.fund_sel = 1
EX.house_gone, EX.price, EX.culture_cache = real_gone_f, real_price_f, real_cult_f
EX.market_closed, EX.unavailable = real_closed_f, real_unav_f
EX.house_page = 1

-- THE BONDS PAGE, after the index on the Houses tab (2026-09-29) ------------------------------
-- Turn 10. Three offers - two bond issues, one loan - and three positions, one per status: a
-- loan paying and due next turn, a bond at war with you, a matured bond still behind. The
-- player holds 4000g, so the 3000g issue can be lent and the 5000g one cannot.
EX.mode = EX.MODE_HOUSES
EX.houses = HOUSES
EX.bond_offers = {
    { side = "l", fac = "house_c", amt = 3000, pay = 60,  term = 8, turn = 10 },
    { side = "l", fac = "house_d", amt = 5000, pay = 150, term = 6, turn = 10 },
    { side = "b", fac = "house_e", amt = 2000, pay = 40,  term = 5, turn = 10 },
}
EX.bonds = {
    { side = "b", fac = "house_f", p = 2000, c = 40, at = 11, late = 0 },
    { side = "l", fac = "house_g", p = 3000, c = 60, at = 14, late = 0 },
    { side = "l", fac = "house_h", p = 0,    c = 60, at = 9,  late = 500 },
}
-- THE PAGE LIST: on with the switch; off with nothing open; still there with a position open.
EX.snap = { ai_bonds = true }
local bpg_on = #EX.house_extra_pages()
local keep_bd = EX.bonds
EX.snap = { ai_bonds = false }
EX.bonds = {}
local bpg_off = #EX.house_extra_pages()
EX.bonds = keep_bd
local bpg_open = #EX.house_extra_pages()
EX.house_page = EX.HOUSE_BONDS_PAGE
local bgone = EX.view()
EX.bonds = {}
local bgone2 = EX.view() .. "/" .. tostring(EX.on_bonds())
-- THE LOCKED SLOT: greyed, and its tooltip is the reason rather than an invitation.
EX.draw_sections(PANEL)
local lock_tip = PANEL.kids[EX.sub_name(3)].tip
print("sub_draw locked=" .. subs() .. " tip=" .. us(lock_tip))
EX.bonds = keep_bd
EX.snap = { ai_bonds = true }
-- BY THE SUB-TAB, the way a player gets there.
EX.house_page = 1
EX.sub_click(3)
EX.draw_sections(PANEL)
print("sub_draw bonds=" .. subs() .. " tip3=" .. us(PANEL.kids[EX.sub_name(3)].tip)
    .. " tip2=" .. us(PANEL.kids[EX.sub_name(2)].tip))
EX.mode = EX.MODE_TRADE
EX.draw_sections(PANEL)
print("sub_draw trade=" .. subs())
-- A VIEW WITH NO SECTIONS hides all three slots (Trade has its own since 2026-10-01).
EX.mode = EX.MODE_STATS
EX.layout()
EX.draw_sections(PANEL)
print("sub_draw stats=" .. subs())
EX.mode = EX.MODE_HOUSES
EX.layout()
print("bd_nav pages=" .. bpg_on .. "/" .. bpg_off .. "/" .. bpg_open .. " view=" .. EX.view()
    .. " gone=" .. bgone .. "/" .. bgone2
    .. " rows=" .. #EX.mode_instruments()
    .. " lay=" .. tostring(EX.row_layout() == EX.ROW_LAYOUT_DEALS))
report("bonds_p")
local real_tier_b, real_gf_b = EX.treaty_tier, cm.get_faction
EX.treaty_tier = function(f) return (f == "house_g") and "war" or "free" end
cm.get_faction = function()
    return { treasury = function() return 4000 end, is_null_interface = function() return false end,
             is_dead = function() return false end }
end
local BD = {}
for k = 1, 7 do
    BD[k] = HOLDER.kids[EX.ROW .. "_bd" .. k]
    for _, n in ipairs({ "row_name", "row_trend", "btn_buy" }) do
        find_uicomponent(BD[k], n):SetStateText("STALE")
    end
    EX.draw_bond_row(BD[k], k)
end
local function bd(k)
    local b = find_uicomponent(BD[k], "btn_buy")
    return us(line_of(BD[k])) .. "/" .. cell(BD[k], "row_price") .. "/"
        .. cell(BD[k], "row_sell") .. "/" .. us(cell(BD[k], "row_hold")) .. "/"
        .. us(b.text) .. "/" .. us(b.states.hover) .. "/" .. tostring(b.disabled)
end
print("bd_draw o1=" .. bd(1) .. " o2=" .. bd(2) .. " o3=" .. bd(3))
print("bd_draw_pos p1=" .. bd(4) .. " p2=" .. bd(5) .. " p3=" .. bd(6)
    .. " name=" .. us(cell(BD[1], "row_name")) .. " pastend=" .. tostring(BD[7].vis))
local bf1, bf2 = EX.bonds_footer()
print("bd_foot l1=" .. us(bf1) .. " l2=" .. us(bf2))
-- AT SIX BONDS OPEN, an issue reads Full and greys; a loan offer does not - the limit is a side's.
EX.bonds = {}
for i = 1, EX.BOND_OPEN_MAX do
    EX.bonds[i] = { side = "l", fac = "house_c", p = 1000, c = 20, at = 20, late = 0 }
end
EX.draw_bond_row(BD[1], 1)
EX.draw_bond_row(BD[3], 3)
print("bd_full o1=" .. bd(1) .. " o3=" .. bd(3))
EX.bonds = keep_bd
EX.treaty_tier, cm.get_faction = real_tier_b, real_gf_b
-- THE SWITCH OFF: the footer says so, and the positions still draw.
EX.snap = { ai_bonds = false }
local of1 = EX.bonds_footer()
print("bd_off l1=" .. us(of1) .. " view=" .. EX.view())
EX.snap = { ai_bonds = true }
-- THE CLICK: an offer's button sends bond/<index>; a position's button and a name send nothing.
local BSENT = {}
local real_send_b = EX.mp_send
EX.mp_send = function(op, arg) BSENT[#BSENT + 1] = op .. "/" .. tostring(arg) end
EX.row_click("btn_buy", EX.ROW .. "_bd1")
EX.row_click("btn_buy", EX.ROW .. "_bd3")
EX.row_click("btn_buy", EX.ROW .. "_bd4")
EX.row_click("row_name", EX.ROW .. "_bd2")
EX.mp_send = real_send_b
print("bd_click sent=" .. table.concat(BSENT, ","))
-- CASH IN: row 4 is the first bond, which is EX.bonds[2] behind a loan; the click must send that
-- index. A house short of the gold greys the button and says so, and the click sends nothing.
do
    local tier, gf, keep = EX.treaty_tier, cm.get_faction, EX.bonds
    local gold = 4000
    EX.treaty_tier = function() return "free" end
    cm.get_faction = function()
        return { treasury = function() return gold end,
                 is_null_interface = function() return false end,
                 is_dead = function() return false end }
    end
    EX.bonds = {
        { side = "b", fac = "house_f", p = 2000, c = 40, at = 11, late = 0 },
        { side = "l", fac = "house_g", p = 3000, c = 60, at = 14, late = 0 },
    }
    local sent = {}
    EX.mp_send = function(op, arg) sent[#sent + 1] = op .. "/" .. tostring(arg) end
    EX.draw_bond_row(BD[4], 4)
    local live, ltip = bd(4), find_uicomponent(BD[4], "btn_buy").tip
    EX.row_click("btn_buy", EX.ROW .. "_bd4")
    gold = 100
    EX.draw_bond_row(BD[4], 4)
    local poor, ptip = bd(4), find_uicomponent(BD[4], "btn_buy").tip
    EX.row_click("btn_buy", EX.ROW .. "_bd4")
    EX.mp_send = real_send_b
    print("bd_cash live=" .. live .. " tip=" .. us(ltip) .. " poor=" .. poor .. " ptip=" .. us(ptip)
        .. " sent=" .. table.concat(sent, ","))
    EX.treaty_tier, cm.get_faction, EX.bonds = tier, gf, keep
end
-- THE OPENER: the 2000g loan falls due next turn (at = 11 on turn 10); nothing when none does.
-- A BOND due next turn and a LOAN at war with you due next turn are both left out: the bond is
-- money coming in, and the loan waits for peace.
EX.deals, EX.forwards = {}, {}
EX.bonds[#EX.bonds + 1] = { side = "l", fac = "house_c", p = 1000, c = 20, at = 11, late = 0 }
EX.bonds[#EX.bonds + 1] = { side = "b", fac = "house_g", p = 700, c = 14, at = 11, late = 0 }
EX.treaty_tier = function(f) return (f == "house_g") and "war" or "free" end
EX.refresh_button_tip()
print("bd_news due=" .. tostring(string.find(ROOT.kids[EX.BUTTON].tip or "",
    "2,000 gold of loans falls due at the start of next turn.", 1, true) ~= nil))
EX.treaty_tier = real_tier_b
for _, x in ipairs(EX.bonds) do x.at = 12 end
EX.refresh_button_tip()
print("bd_news quiet=" .. tostring(string.find(ROOT.kids[EX.BUTTON].tip or "",
    "loans", 1, true) == nil))
-- THE MOST ROWS THE PAGE CAN ASK FOR: bond_max offers a side and EX.BOND_OPEN_MAX open a side.
-- Compared with the pool the shipped EX.build_panel made.
EX.bond_offers, EX.bonds = {}, {}
for _, side in ipairs({ "l", "b" }) do
    for i = 1, EX.opt("bond_max") do
        EX.bond_offers[#EX.bond_offers + 1] = { side = side, fac = "house_c", amt = 1000, pay = 20,
                                                term = 5, turn = 10 }
    end
    for i = 1, EX.BOND_OPEN_MAX do
        EX.bonds[#EX.bonds + 1] = { side = side, fac = "house_c", p = 1000, c = 20, at = 20, late = 0 }
    end
end
EX.list_key = "built"
local bd_made = 0
for n in pairs(HOLDER.kids) do
    if string.sub(n, 1, #EX.ROW + 3) == EX.ROW .. "_bd" then bd_made = bd_made + 1 end
end
print("bd_pool rows=" .. #EX.mode_instruments() .. " pool=" .. bd_made)
EX.list_key = nil
EX.bond_offers, EX.bonds = {}, {}
EX.snap = nil
EX.house_page = 1
EX.mode = EX.MODE_TRADE

-- ONE ROW OF THE OFFERINGS VIEW, DRAWN FOR REAL --------------------------------------------
-- Two faults, both on the row the Trade view shares. The Sacrifice button's disabled flag and
-- tooltip were never written on this view, so it wore whatever the Trade view left - a war
-- lock greys every Buy, and with it every Sacrifice. And a pending tithe drew as the ordinary
-- offering: "Ready" at 30 held, against a tithe of 90 the click would then try to take.
-- Every row STARTS greyed and carrying the Trade view's tooltip, which is the state a war lock
-- leaves behind; spaces become _ so the values survive the harness's key=value parse.
EX.mode = EX.MODE_OFFER
local HOLD = { res_rom_iron = 50, res_gems = 200, res_spices = 5 }
local real_held = EX.held
EX.held = function(r) return HOLD[r] or 0 end
EX.offer_until, EX.offerings_made = {}, 0
EX.demand_res, EX.demand_tier, EX.demand_due = "res_rom_iron", "hunger", 12
local function offer_row(tag, res)
    local r = comp(tag, HOLDER)
    for _, cn in ipairs({ "row_supply", "row_name", "row_price", "row_trend", "row_hold",
                          "btn_buy" }) do
        comp(cn, r)
    end
    local b = find_uicomponent(r, "btn_buy")
    b:SetDisabled(true)
    b:SetTooltipText("The Exchange is shut.")
    EX.draw_offer_row(r, res)
    local function u(s) return (string.gsub(tostring(s), " ", "_")) end
    print(tag .. " cost=" .. u(cell(r, "row_price")) .. " status=" .. u(cell(r, "row_hold"))
        .. " btn=" .. u(b.states.standard) .. "/" .. u(b.states.hover)
        .. " off=" .. tostring(b.disabled) .. " tip=" .. u(string.sub(b.tip or "", 1, 14))
        .. " shown=" .. tostring(b.vis))
end
offer_row("offer_tithe_short", "res_rom_iron")     -- tithe of 90, 50 held
HOLD.res_rom_iron = 120
offer_row("offer_tithe_pay", "res_rom_iron")       -- tithe of 90, 120 held, turn 10 of 12
offer_row("offer_ready", "res_gems")               -- no tithe on gems: the ordinary offering
offer_row("offer_short", "res_spices")
EX.offer_until = { res_gems = 13 }
offer_row("offer_active", "res_gems")
-- A TITHE STANDS ON ITS OWN CARD above the list, and the rail says so.
local TB = PANEL.kids["btn_tithe"]
local function tithe_card(tag)
    EX.layout()
    EX.draw_tithe(PANEL)
    EX.draw_rail(PANEL)
    local function t(n) local c = PANEL.kids[n] return c.vis and us(c.text) or "hidden" end
    print(tag .. " head=" .. t("tithe_head") .. " line=" .. t("tithe_line") .. " btn=" .. t("btn_tithe") .. "/"
        .. us(TB.states.hover) .. "/" .. tostring(TB.disabled) .. " badge=" .. t("badge_offer"))
end
EX.offer_until = {}
local real_locked = EX.tab_locked
EX.tab_locked = function() return nil end      -- no race is bound here, and an uncovered one has no altar
tithe_card("tithe_pay")
HOLD.res_rom_iron = 50
tithe_card("tithe_short")
EX.demand_res, EX.demand_tier, EX.demand_due = nil, nil, 0
tithe_card("tithe_none")
EX.tab_locked = real_locked
EX.held, EX.offer_until = real_held, {}
EX.mode = EX.MODE_TRADE

-- THE SELL BUTTON: greyed below one lot, and for nothing else. The war lock is ON for this
-- scene - it refuses buys, and a Sell that listened to it would trap the player's goods.
local real_refusal_s = EX.buy_refusal
EX.buy_refusal = function() return "the market is shut", "Closed" end
local SROW = comp("sell_row", HOLDER)
local SBTN = comp("btn_sell", SROW)
SBTN:SetDisabled(true)
EX.held = function() return 20 end
EX.draw_sell(SROW, SBTN, "res_rom_iron")
local sell_open = tostring(SBTN.disabled) .. "/" .. tostring(SBTN.tip == EX.TIP_SELL)
    .. "/" .. tostring(SBTN.shader)
EX.held = function() return 4 end
EX.draw_sell(SROW, SBTN, "res_rom_iron")
local sell_short = tostring(SBTN.disabled) .. "/" .. tostring(SBTN.tip == EX.TIP_SELL_NONE)
    .. "/" .. tostring(SBTN.shader)
EX.held, EX.buy_refusal = real_held, real_refusal_s
print("sell_draw open=" .. sell_open .. " short=" .. sell_short)

-- THE GUIDE'S LIVE LINES. At the defaults every rebuilt line must equal its literal word for
-- word - the literal is what check_help_lines measures and what bind_race rewrites, so a
-- builder that drifts from it is a second wording nobody reads. Then one setting moved and one
-- offering made, and those two lines must follow; a builder that ignores its setting passes
-- the first half.
EX.help_page = 1
local real_patron = EX.patron
EX.patron = function() return "Hashut" end
EX.offerings_made = 0
local live, lit, same, n_live = EX.help_lines(), EX.HELP_PAGES[1], 0, 0
for i, l in ipairs(lit) do
    if EX.HELP_LIVE[l[1]] then
        n_live = n_live + 1
        if live[i][2] == l[2] then same = same + 1 end
    end
end
local real_opt = EX.opt
EX.opt = function(k) if k == "carry_per_unit" then return 1.5 end return real_opt(k) end
EX.offerings_made = 3
local moved = EX.help_lines()
local rent_moved, offer_moved = "?", "?"
for i, l in ipairs(lit) do
    if l[1] == "Rent" then rent_moved = string.sub(moved[i][2], 1, 4) end
    if l[1] == "Offerings" then offer_moved = string.sub(moved[i][2], 1, 8) end
end
EX.opt, EX.patron, EX.offerings_made = real_opt, real_patron, 0
print("help_live n=" .. n_live .. " same=" .. same .. " rent=" .. us(rent_moved)
    .. " offer=" .. string.gsub(offer_moved, " ", "_"))

-- THE HELD CELL'S TOOLTIP: below the first level, part way up, and at the top - and the rent
-- clause gone with warehouse rent switched off, since EX.charge_carry charges nothing then.
local HELD_N = 40
EX.held = function() return HELD_N end
local function hold_body() return (string.gsub(EX.hold_tip("res_rom_iron"), "^.-||", "")) end
local h_low = hold_body()
HELD_N = 340
local h_mid = hold_body()
HELD_N = 600
local h_top = hold_body()
local real_setting = EX.setting
EX.setting = function(k) if k == "warehouse_rent" then return false end return real_setting(k) end
HELD_N = 40
local h_norent = hold_body()
EX.setting, EX.held = real_setting, real_held
local function has(s, p) return tostring(string.find(s, p, 1) ~= nil) end
print("hold_tip low=" .. has(h_low, "^No stockpile bonus yet: 60 more for level 1 of 3%%.")
    .. " mid=" .. has(h_mid, "level 2 of 3%%. 260 more for level 3%%.")
    .. " top=" .. has(h_top, "level 3 of 3: the most there is%%.")
    .. " boon=" .. has(h_low, "Level 2 grants %%+4 armour")
    .. " rent=" .. has(h_low, "Rent 20 gold a turn%%.$")
    .. " norent=" .. has(h_norent, "Rent"))

-- THE OPENER'S NEWS. Two deals and a tithe on the board, then neither: the tooltip must name
-- both while they wait, and fall back to exactly its plain text when nothing does.
local OPENER = ROOT.kids[EX.BUTTON]
EX.deals = { { fac = "a", res = "res_gems", side = "sell", lots = 1, px = 900, turn = 10 },
             { fac = "b", res = "res_gems", side = "buy", lots = 1, px = 900, turn = 10 } }
EX.demand_res, EX.demand_tier, EX.demand_due = "res_rom_iron", "hunger", 12
EX.refresh_button_tip()
local busy = OPENER.tip or ""
EX.deals = {}
EX.demand_res, EX.demand_tier, EX.demand_due = nil, nil, 0
EX.refresh_button_tip()
local quiet = OPENER.tip or ""
print("button_news deals=" .. has(busy, "2 deals are waiting on the Deals tab")
    .. " tithe=" .. has(busy, "demands 90 .- within 2 turns%%.$")
    .. " quiet=" .. tostring(quiet == EX.the_name() .. "||" .. EX.TIP_OPEN_BODY))

-- THE PANEL GROWS WITH THE SCREEN (spec docs/superpowers/specs/2026-09-24-exchange-ui-scale-design.md). Everything
-- above runs at 1600x900, the small end. These scenes run the SAME EX.layout at the far end and back; where every part
-- lands, at four sizes, is preview_exchange.py's audit. Built with .. rather
-- than string.format because this file is a Python format string - see the chart scene.
local SCREENS = { { 1280, 720 }, { 1600, 900 }, { 1920, 1080 }, { 1920, 1200 },
                  { 2560, 1440 }, { 3840, 2160 }, { 5120, 1440 }, { 2560, 1080 } }
for _, s in ipairs(SCREENS) do
    local box, pw, ph = EX.fit(s[1], s[2])
    print("fit_" .. s[1] .. "x" .. s[2] .. " box=" .. box .. " pw=" .. pw .. " ph=" .. ph)
end

EX.screen = function() return 3840, 2160 end
EX.houses = HOUSES
EX.mode = EX.MODE_HOUSES
EX.house_page = 1
EX.layout()
report("far_p1")
do
    local row = HOLDER.kids[EX.ROW .. "_" .. EX.short(HOUSES[1])]
    print("far_geo pw=" .. tostring(PANEL.w) .. " ph=" .. tostring(PANEL.h) .. " px=" .. PANEL.x
        .. " py=" .. PANEL.y .. " row_w=" .. tostring(row.w) .. " rows=" .. EX.MAX_ROWS
        .. " kids=" .. tostring(PANEL.kids_too) .. "/" .. tostring(HOLDER.kids_too) .. "/"
        .. tostring(row.kids_too))
end

-- AND BACK: a player who drops UI Scale with the panel open gets the small panel on the next
-- tab click, not one wider than the screen.
EX.screen = function() return 1600, 900 end
EX.house_page = 1
EX.layout()
report("near_again", " pw=" .. tostring(PANEL.w) .. " ph=" .. tostring(PANEL.h))

-- THE LARGE SIZE: MCT's "ui_size". The layout is worked out for the screen at 3/4 and multiplied back up by 4/3, so on
-- 1920x1080 it is the 1600x900 layout, zoomed.
EX.set_size("large")
EX.screen = function() return 1920, 1080 end
EX.house_page = 1
EX.layout()
report("large_p1")
do
    local r1 = HOLDER.kids[EX.ROW .. "_" .. EX.short(HOUSES[1])]
    local r2 = HOLDER.kids[EX.ROW .. "_" .. EX.short(HOUSES[2])]
    local r14 = HOLDER.kids[EX.ROW .. "_" .. EX.short(HOUSES[14])]
    print("large_geo pw=" .. tostring(PANEL.w) .. " ph=" .. tostring(PANEL.h) .. " px=" .. PANEL.x
        .. " py=" .. PANEL.y .. " pitch=" .. (r2.y - r1.y) .. " span=" .. (r14.y - r1.y)
        .. " row_w=" .. tostring(r1.w))
end

-- AND ONLY WHERE IT FITS: Large on the 1600x900 floor would be 1227x981, so it stays Normal.
do
    local keep_raw, want = EX.mct_raw, nil
    EX.mct_raw = function(k) if k == "ui_size" then return want end return keep_raw(k) end
    want = "large"
    local fits = EX.want_size()
    EX.screen = function() return 1600, 900 end
    local small = EX.want_size()
    want = "huge"
    local junk = EX.want_size()
    want = nil
    local unset = EX.want_size()
    EX.mct_raw = keep_raw
    print("large_want fits=" .. fits .. " small=" .. small .. " junk=" .. junk
        .. " unset=" .. unset)
end
EX.set_size("normal")
EX.screen = function() return 1600, 900 end
EX.layout()
EX.mode = EX.MODE_TRADE

-- ANOTHER PLAYER'S CLICK DRAWS NOTHING ON THIS MACHINE (2026-09-30). The deal, fwd, idx and
-- bond ops, and a tithe demand, redraw the panel while the ACTING player is bound - through
-- EX.with_player, exactly as EX.mp_apply runs them - so every machine with the panel open drew
-- the sender's deals, bonds and holdings. Bound to somebody else, layout and refresh must leave
-- the panel alone; bound to the local player they must still draw.
do
    -- LAYOUT: the panel's position is the sentinel, since every layout pass MoveTo's it.
    PANEL.x, PANEL.y = -999, -999
    EX.with_player("rival", EX.layout)
    local kept = (PANEL.x == -999)
    EX.layout()
    local drew = (PANEL.x ~= -999)
    -- REFRESH: stubbed for every scene above, so the real one is asked here - and the first
    -- thing it asks past the guard is EX.panel(), which is all this counts. Its body needs a
    -- world no harness builds; the question is only whether it gets that far.
    local keep_panel, asks = EX.panel, 0
    EX.panel = function() asks = asks + 1 return nil end
    EX.with_player("rival", REAL_REFRESH)
    local rival_asks = asks
    REAL_REFRESH()
    EX.panel = keep_panel
    print("rival_draw kept=" .. tostring(kept) .. " local=" .. tostring(drew)
        .. " refresh_rival=" .. rival_asks .. " refresh_local=" .. (asks - rival_asks))
end

-- GREYED MEANS DRAWN GREY, over every component any scene above touched. A component the
-- script disabled must wear the greyscale and one it enabled must not; a scene that only
-- preset a flag by hand and never redrew it has no shader at all and is not counted.
local greyed, live, mismatch = 0, 0, 0
for _, c in ipairs(ALL) do
    if c.shader ~= nil then
        local grey = (c.shader == "set_greyscale_t0")
        -- ALL STATES, or hovering the button brings the colour back; and a greyscale amount,
        -- or the technique is set and draws at its default.
        local whole = (not grey) or (c.shader_all == true and c.svars and (c.svars[1] or 0) > 0)
        if c.disabled ~= grey or not whole then mismatch = mismatch + 1
        elseif grey then greyed = greyed + 1 else live = live + 1 end
    end
end
print("shade_audit greyed=" .. greyed .. " live=" .. live .. " mismatch=" .. mismatch)
