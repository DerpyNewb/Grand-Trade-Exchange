# Building a custom UI panel (WH3)

Traced end to end while building the Zharr Exchange panel, 2026-09-04/05. Every rule below was
**measured in game**, most of them after shipping the wrong thing first; the screenshot that
caught each one is named. It covers shipping **your own** panel, as opposed to re-laying
out one of CA's.

The build is `tools/gen_exchange_ui.py` (seven `.twui.xml` files) plus
`Modding Files/pack/script/campaign/mod/zzz_derpy_chd_exchange.lua` (creation, layout, text,
clicks). Read those two together with this.

## Design direction: brief it specifically, name what to avoid

Unlike the rest of this file, this section was **not measured in game**. It is a design
approach, adapted from aidesigner.ai's "How to Design Beautiful UIs With Claude Code" (2026),
a guide written for web apps, and rewritten for `.twui.xml`. The guide's main point carries
over: left alone, a model produces the most likely layout, and the most likely layout is
generic. Vague words ("clean", "modern", "polished") do not change that. Specific constraints
do, and so does a list of the defaults to avoid.

**Brief a panel the way a reference shot would describe it**: "CA's two-layer parchment
panel, a gold `brand_header` title on a dark plate, a ledger of 12pt rows with right-aligned
figures", not "a nice trade panel". Name a CA panel to match before any XML is written.

**Things to avoid**. These are the likely defaults, and each looks like a web page dropped
into a Warhammer game:

- flat `1x1_blank_white.png` boxes tinted to make "cards", in an even three-column grid
- every label the same size and weight, so nothing reads as a heading
- colours that come from no CA table: link-blue buttons, purple-to-blue gradients, pure `#FFFFFF` text
- text laid straight onto bright art without a plate or scrim
- everything centred, and dead space left where a column ended early
- emoji or symbol glyphs (CA's fonts do not have them) and web-app wording such as "Get started" in loc
- buttons or frames you drew yourself when CA ships one. Copy CA's whole component block instead

**Typography.** The fonts are CA's own. Do not import one. Our panels use `brand_header`
for titles, `la_gioconda_uppercase` for section labels, `georgia_italic` for flavour text,
`Calligraph421` sparingly, and the default body font at 12 for everything else. Size steps should
be obvious: body text is 12, headers 18-24. A header at 13 beside 12-point body text is not a heading.

**Colour.** Use one main colour (the house or race colour) and one accent. Take every other
colour from somewhere CA defines it: body text is `#FFF8D7`, and red is `FF2D2D`, from
`db/ui_colours_tables`. Contrast is measured, not judged by eye: every text cell should be
4.5:1 or better against what is actually drawn behind it.

**Depth.** CA builds depth from layers, never a flat colour: the two-layer panel background
(margins 5 and 30), a painted ground dimmed until text reads on it, and opaque plates behind
anything that must stay readable.

**Motion.** Use CA's own button states and sounds. Do not animate from script. The only 16ms
poll in our panels moves the scroll holder.

**Tokens.** Lock every colour and size into module-level constants in the generator
(`BAR_COLOUR`, `GRID_COLOUR`, `DIVIDER_COLOUR` in `gen_exchange_ui.py`), and assert there that
the Lua agrees with them. A colour typed straight into a cell will drift from the rest.

**Compare and refine.** (1) Pick a CA reference screenshot. (2) Render ours
(`tools/preview_exchange.py`, `tools/preview_guilds_panel.py`), or take an in-game screenshot.
(3) List the differences under typography, colour, spacing and layout. (4) Fix them, then
render again. The first pass is never done.

## The shape: your own files, created at runtime

Never override a CA `.twui.xml`. It collides with every other mod touching that file and goes
stale on each patch. Ship your own layout files under `ui/campaign ui/` and create them into
the live UI from Lua:

```lua
core:get_ui_root():CreateComponent("derpy_chd_exchange_panel",
                                   "ui/campaign ui/derpy_chd_exchange_panel")
local panel = find_uicomponent(core:get_ui_root(), "derpy_chd_exchange_panel")
```

The path passed to `CreateComponent` has **no `.twui.xml` suffix**. The component id it creates
is the first argument, not anything inside the file.

The Exchange's first three files show the pattern. It ships seven now: these three, the
scrolling list and its empty row ("Scrolling lists" below), and Large copies of the panel and
the row.

| File | Created into | Why separate |
|---|---|---|
| `..._panel.twui.xml` | the UI root | one instance |
| `..._row.twui.xml` | the panel's `rows_holder` | **one instance per data item**, created in a loop |
| `..._button.twui.xml` | `button_rituals`'s parent | the HUD opener, lives in CA's button row |

A repeating row is its own file created N times. There is no data binding and no template
instancing available to a runtime component. You create the file once per row and set every
string yourself.

`[[wh3-twui-runtime-createcomponent-not-override]]`

## GUIDs: get them wrong and nothing draws, silently

Every component needs `this` / `uniqueguid`, and every state needs its own pair. A GUID that
collides with another file's, or one that appears in `<components>` with no matching node in
`<hierarchy>`, is a **silent non-draw**: no error, no log line, the widget is simply absent.

The Exchange's sparkline alone is 12 bar components per row. Hand-writing that is how you get a
collision, so `gen_exchange_ui.py` assigns them from a counter and its `selftest()` asserts
every GUID is unique across the files it emits itself (six of the seven; the list comes from the
Guilds' emitter) and appears at least twice in the emitted XML
(once in each section). Reserve a prefix per file so nothing you ship can collide:

```
DE14xxxx  derpy_chd_rite_costs / _totals / _fire
DE15xxxx  RETIRED (was derpy_chd_ex_delta) - do not reuse
DE16xxxx  derpy_chd_exchange_panel
DE17xxxx  derpy_chd_exchange_row
DE18xxxx  derpy_chd_exchange_button
DE1Axxxx  derpy_chd_ex_list               } the Exchange's scrolling list and its empty row
DE1Bxxxx  derpy_chd_ex_sp                 }
DE1Cxxxx  derpy_chd_exchange_panel_large  } the panel and row at MCT's Large size
DE1Dxxxx  derpy_chd_exchange_row_large    }
GG21xxxx  every Great Guilds file at Medium: derpy_gg_panel / _card / _row / _frow / _list /
          _opener and the per-race copies   (The Great Guilds, claimed 2026-09-10)
GG22xxxx  the Great Guilds files at Small (*_sm)   (claimed 2026-10-08)
GG23xxxx  the Great Guilds files at Large (*_lg)   (claimed 2026-10-08)
DH01xxxx  derpy_hub_ic   } the Derpy HUD hub, one copy per mod (claimed 2026-10-01)
DH02xxxx  derpy_hub_gg   }
DH03xxxx  derpy_hub_ex   }
DH04xxxx  derpy_hub_plate_ic  } the hub's plate behind its column, one per mod (2026-10-01)
DH05xxxx  derpy_hub_plate_gg  }
DH06xxxx  derpy_hub_plate_ex  }
DH07xxxx  derpy_hub_mr        } the hub copy and plate for Resource Overhaul (2026-10-02)
DH08xxxx  derpy_hub_plate_mr  }
DH09xxxx  derpy_hub_lb        } the left bar submod's hub copy and plate (2026-10-11)
DH10xxxx  derpy_hub_plate_lb  }
DH11xxxx  derpy_hub_dr        } the Director's hub copy and plate (2026-11-15)
DH12xxxx  derpy_hub_plate_dr  }
DR01xxxx  derpy_director_panel    } the Director's World Chronicle (claimed 2026-11-15)
DR02xxxx  derpy_director_list     }
DR03xxxx  derpy_director_line     }
DR04xxxx  derpy_director_button   }
DR05xxxx  derpy_director_rule     }  the line between two turns (2026-11-15)
MR01xxxx  derpy_mr_stores_panel   } Resource Overhaul's Stores panel (claimed 2026-10-02)
MR02xxxx  derpy_mr_stores_row     }
MR03xxxx  derpy_mr_stores_button  }
MR04xxxx  derpy_mr_stores_list    }
MR05xxxx  derpy_mr_stores_sp      }
MR06xxxx  derpy_mr_stores_bar     } the Stores panel's history-chart bar (claimed 2026-10-02)
MR07xxxx  derpy_mr_stores_mapdot   } the Stores panel's Map tab: a settlement,
MR08xxxx  derpy_mr_stores_mapcart  } a convoy,
MR10xxxx  derpy_mr_stores_maplabel } a province capital's name
MR11xxxx  derpy_mr_stores_mapart   } and CA's minimap under it
MR90xxxx-MR9Fxxxx  derpy_mr_stores_mappath_0 to _15, one per trade-road colour
MR12xxxx  derpy_mr_stores_card     the Spending tab's escort card
MSnnxxxx / MLnnxxxx  every MRnn file at Small / Large (gen_mr_ui._emit swaps R for S or L)
IC30xxxx-IC61xxxx  the Iron Court, one prefix per file: GUID_PREFIXES in tools/gen_ic_ui.py.
          IC45 and IC46 are RETIRED (the old party map's) - do not reuse
D7A0xxxx  derpy_tp hud.twui.xml          } Third-Person Battles (tools/gen_third_person_hud.py):
D7B1xxxx-D7B9xxxx  derpy_tp bar_1 to _9  } the HUD, the unit bars (one per lift height)
D7C0xxxx  derpy_tp man_bar.twui.xml      } and the bar over one man
```

## The file skeleton

```xml
<?xml version="1.0"?>
<layout version="142" comment="..." precache_condition="">
  <hierarchy>
    <root this="GUID">
      <derpy_chd_exchange_row this="GUID">
        <row_name this="GUID"/>
      </derpy_chd_exchange_row>
    </root>
  </hierarchy>
  <components>
    <row_name this="GUID" id="row_name" tooltipslocalised="true"
              uniqueguid="GUID" currentstate="SGUID" defaultstate="SGUID">
      <componentimages>
        <component_image this="IGUID" uniqueguid="IGUID" imagepath="ui/skins/default/..."/>
      </componentimages>
      <states>
        <standard this="SGUID" name="standard" width="170" height="20" uniqueguid="SGUID">
          <imagemetrics>
            <image this="MGUID" uniqueguid="MGUID" componentimage="IGUID"
                   offset="0.00,0.00" width="170" height="20" margin="0.00,0.00,0.00,0.00"/>
          </imagemetrics>
          <component_text texthalign="Left" textvalign="Center" .../>
        </standard>
      </states>
    </row_name>
  </components>
</layout>
```

Four things that are easy to get wrong here:

- **The hierarchy must open with `<root>`.** The engine drops it and builds root's one child as the component `CreateComponent` makes, under the name you pass. A file without `<root>` makes `CreateComponent` answer `nil` and draw nothing, with no line in the script log. Measured 2026-10-14: the third-person HUD shipped without it and never appeared. `gen_third_person_hud.py --check` now refuses one.
- The tag name **is** the component name in both sections. `id=` repeats it.
- Width and height live on the **state**, not the component.
- An image is declared twice: once in `<componentimages>` (the texture) and once in
  `<imagemetrics>` (where and how big it draws in this state), linked by `componentimage`.

## Layout: `dockpoint` does not work, `MoveTo` does

**Measured 2026-09-04: the engine ignores `dockpoint` and `dock_offset` in the XML, and
`SetDockOffset` at runtime, for components you created yourself.** Every child rendered at its
parent's origin, stacked, so only the last-drawn one was visible and the footer painted over
the title.

`uicomponent:MoveTo(x, y)` with **absolute screen coordinates** is the only thing that
positions them. So the layout lives in the Lua as a table, not in the XML:

```lua
EX.PANEL_LAYOUT = { { "title_text", 20, 14 }, { "hdr_name", 54, 50 }, ... }

local px, py = panel:Position()
for _, e in ipairs(EX.PANEL_LAYOUT) do
    local c = find_uicomponent(panel, e[1])
    if is_uicomponent(c) then c:MoveTo(px + e[2], py + e[3]); c:SetVisible(true) end
end
```

Centre the panel from the root's own bounds, never from a constant:

```lua
local sw, sh = core:get_ui_root():Bounds()
local pw, ph = panel:Bounds()
panel:MoveTo(math.floor((sw - pw) / 2), math.floor((sh - ph) / 2))
```

Two consequences worth writing down:

- **The XML widths and the Lua offsets are two halves of one layout and nothing notices when
  one is edited alone.** `gen_exchange_ui.py` parses `EX.PANEL_LAYOUT` and `EX.ROW_LAYOUT` out
  of the Lua and asserts each header's x equals its row column's x plus the holder inset, that
  no column's width reaches the next column's x, and that the last column does not leave dead
  space inside the row.
- `MoveTo` still loses to a CA **layout group**. Inside `button_group_management` the docker
  re-places children every frame. Outside CA's docking groups it sticks.

`[[wh3-layout-group-overrides-moveto]]`

### Place what this view names, and HIDE EVERYTHING IT DOES NOT

An unplaced component keeps its last coordinates (or, if it has never been placed, the
`dock_offset` from the XML, which is the one moment that attribute means anything) and draws
over whatever the new view put there. So a layout pass has two halves, and the second is the one
that gets forgotten.

Measured 2026-09-09: a panel had run for months with its hide pass walking the column headers
**and nothing else**, and nothing was wrong, because every panel-level component that existed
was either a header or named by every layout table. The first table to name a cell no other
table named, a chart page, broke it on arrival. Its cells were never placed on page 1, never
hidden, and drew at their XML dock offsets straight across the list: a full-height bar over the
rows, four labels through the middle of them, and the pager still reading 1/2.

The fix is to hide against the **union of every layout table**, not against any one of them.
Build that union lazily and memoise it if the tables are declared below the function that reads
it: a file-scope union that reads a nil takes the whole file down at load, and the tell for
that is a `Loading mod file` line with no `loaded successfully`, the quietest failure there is.

The same rule holds one level down for a row's cells, and one level up for the rows themselves.
Three levels, one rule, and each was found the hard way.

## Scrolling lists: five reserved names, four reserved callbacks

**Confirmed working in game 2026-09-13**, after shipping inert once.

There is no scroll widget in this engine and no attribute that turns scrolling on. A list that
scrolls is a fixed arrangement the engine recognises **by component name**, with the behaviour
attached **by `callback_id`**. Get a name or a callback wrong and there is no error, no log
line, and usually something that looks right on screen:

```
listview          callback_id="Listview"        <- binds the other three together
  list_clip       clipchildren="true"           isrelativeresize="true"
    list_box      callback_id="List"            LayoutEngine type="List"
                                                sizetocontent="true"
  vslider         callback_id="VSlider"         a track image
    handle        callback_id="VSliderHandle"   moveable="Movable XP", a handle image
```

Five names, four callbacks. `list_box` and `vslider` are **siblings** under the container;
`list_box` lives inside `list_clip` and `handle` inside `vslider`.

### The container callback is the one that gets forgotten

**This shipped.** The Great Guilds' faction list had `list_clip`, `list_box`, `vslider` and
`handle` all correct, and a container named `derpy_gg_list` carrying no callback at all. The
result is the quietest failure of the four: every other part works, so the list drew its rows,
stacked them in order, clipped the seventh cleanly at the window edge, and would not scroll a
line. Nothing joined the slider to the box.

**Do not use `ui/common ui/tab_completer.twui.xml` as the donor.** It is the smallest CA panel
in the game with exactly one scrolling list, which is what makes it look ideal, and its
container carries a bespoke `TabCompleteSuggestionList` callback instead of `Listview`, so
copying its four inner parts copies everything except the binding. That is exactly how the
inert build happened.

Copy **`ui/templates/listview.twui.xml`** instead. That is the subtree CA's own panels pull in
with `template_id="Listview"`, and its root carries `callback_id="Listview"`.

Measured across all 824 panels in `ui3.pack`:

| | |
|---|---|
| components that parent a `list_clip` | 317 |
| of those, named `listview` outright | 144 |
| panels referencing `template_id="Listview"` | 145 |
| panels referencing `template_id="listview"` by path | 1 |

Re-counted 2026-11-23 on patch 9.0.5's `ui3.pack` (907 panels): 372 components parent a
`list_clip`, 164 of them named `listview`. No panel references `template_id="Listview"` any
more, and 2 reference `template_id="listview"`. 166 panels carry `callback_id="Listview"`
themselves. `ui/templates/listview.twui.xml` is still there and still carries the callback.

Name the container `listview` as well as giving it the callback. The engine binds the four
inner parts by name, and there is no reason to find out the hard way whether it binds this one
by name too. It sits inside your own panel, so it collides with nothing. CA's own scripts
reach their lists through a parent chain.

### CA's template is reusable, but only at its own size

`CreateComponent` accepts a CA template path directly, extension and all:

```lua
UIComponent(parent:CreateComponent("my_list", "ui/templates/listview.twui.xml"))
```

That brings the whole subtree, its art and its callbacks for free, and it is **300x500 with
`<column width="264"/>` baked into its `list_box` layout engine**, which no runtime call
changes. For any other width, emit your own subtree with these names and callbacks rather than
fighting a column you cannot reach. `ui/skins/default/slider_vertical_mid.png`,
`slider_vertical_handle.png` and `slider_vertical_handle_underlay.png` are the textures CA's
own listview draws through `parchment_slider_vertical`.

### Filling it from Lua

**No CA script ever populates a `list_box`**: the engine fills them from CCO contexts, and
CA's scripts only ever read them. A grep of all 5,778 shipped Lua files finds nothing to copy.
The idiom comes from mods (`!better_recruitment_ui` among them):

```lua
local box = find_uicomponent(list, "list_clip", "list_box")
box:DestroyChildren()
for i = 1, #rows do
    box:CreateComponent("row_" .. i, "ui/campaign ui/my_row")
    -- ... write the row's text
end
box:Layout()          -- without this the rows sit stacked at the box's origin
```

`sizetocontent="true"` on the `list_box` is what lets it grow taller than the clip window. A
box pinned to the window's height has nothing below the fold, so there is nothing to scroll to
and the slider is correct to refuse to move.

### Which way to fill it

| Your rows are | Build | Status |
|---|---|---|
| one line of text each | text rows straight into `list_box` ("Filling it from Lua" above); a row is ONE component, icons go in its text as `[[img:<path>]][[/img]]` | confirmed, Great Guilds faction list |
| cards or columns - cells, icons, buttons, a sparkline | **drawn whole**, below: empty rows in `list_box`, the real rows under a holder in `list_clip`, the holder moved after `list_box` | **confirmed in game 2026-10-02**, Zharr Exchange |
| (do not build) a pool of cards refilled per scroll position | the windowed version of the above | works, and lags; see the end of this section |

Why a card cannot simply go into `list_box`: the engine scrolls a list by moving its rows
itself and raises no event, and nobody has yet measured whether a scrolled row carries its
`MoveTo`'d cells along. A plain parent `MoveTo` DOES carry them - measured 2026-10-02, three
vanilla HUD components moved 7px over the bridge and every child moved 7px with them
(`[[wh3-moveto-carries-children]]`) - but the list engine may re-place its rows by another
route. Until a card is tried inside `list_box` in game, keep cards out of it.
`[[wh3-twui-img-markup-from-lua]]`, `[[wh3-layout-group-overrides-moveto]]`

### Drawn whole: how to build a scrolling list of cards

**Confirmed in game 2026-10-02** on the Zharr Exchange's five lists (56 goods, every house, a
120-entry log): the rows follow the bar smoothly, and a click on a row's cell inside the list
reaches it (the script log shows the click's path through
`derpy_chd_ex_list > list_clip > rows_holder > row`). The mouse wheel reaching the list
through the holder is not yet separately confirmed.

The idea: the engine scrolls `list_box`; `list_box` holds one invisible row per item, so it
has the list's length; your real rows are drawn ONCE, all of them, under one holder at the
same pitch; and every frame the holder is put exactly where `list_box` is. One `MoveTo` carries
every row. Nothing is redrawn to scroll.

```
listview                 (Listview)              your container, MoveTo'd
  list_clip              clipchildren="true"     MoveTo'd and sized to the window
    list_box             (List, sizetocontent)   NEVER MoveTo'd - the engine scrolls it
      spacer_1..spacer_n                         empty rows, width x pitch
    rows_holder                                  Adopted in, then MoveTo'd to list_box's y
      row_a, row_b, ...                          every row, at holder y + (i-1) * pitch
  vslider                (VSlider)               MoveTo'd and sized beside the window
    handle               (VSliderHandle)         NEVER MoveTo'd
```

1. **Emit the listview at your width** with the five names and four callbacks above. CA's
   template is 300 wide with a baked column; the Exchange's `gen_exchange_ui.build_list` and
   the Guilds' `gen_guilds_ui` emit their own.
2. **A spacer row file**: one component, no image, no text, no children, not interactive. Make
   one per item into `list_box`, size each `width x pitch`, then `box:Layout()` - without it they
   stack at the box's origin.
3. **Size the window and the slider.** `list_clip` and the container to `width x rows * pitch`;
   `vslider` to `16 x rows * pitch` at the window's right edge. The slider's travel is a
   NUMBER, not a size - `slider:SetProperty("maxValue", h - handle_h)` and
   `handle:SetProperty("max_height", h - handle_h)`; `Resize` never reaches it. Hide the slider
   when `n <= rows`. Keep every row cell out of the slider's last 16px.
4. **Put the holder in the clip.** `clip:Adopt(holder:Address())`, then `holder:MoveTo(x, y)` -
   whether `Adopt` keeps the screen position or the old parent-relative offset is undocumented,
   so pin it. If `Adopt` errors, destroy the empty list (it would sit over the rows and take
   their clicks) and draw the top `rows` items unscrolled from then on.
5. **Draw every item once**, row i at `holder y + (i-1) * pitch`, and size the holder to
   `max(rows, n) * pitch`. Every row the view does not list is hidden, as for any view.
6. **Follow, every frame.** One `cm:repeat_real_callback` at 16ms, registered once and never
   removed (`remove_real_callback` leaks a record per call):

   ```lua
   function follow(panel)
       local clip = find_uicomponent(find_uicomponent(panel, "listview") or panel, "list_clip")
       if not is_uicomponent(clip) then return end
       local box, holder = find_uicomponent(clip, "list_box"), find_uicomponent(clip, "rows_holder")
       if not (is_uicomponent(box) and is_uicomponent(holder)) then return end
       local hx, hy = holder:Position()
       local _, by = box:Position()
       if hy ~= by then holder:MoveTo(hx, by) end     -- no move on a still frame
   end
   ```

   The poll returns at once when no list is built or the panel is hidden - clear the built
   flag on close, since this runs for the whole campaign. It reads stored state only: never
   recount or re-sort the list inside it.
7. **Rebuild, never rewind.** Nothing documented scrolls a list from script, so keep a key of
   whatever changes the list's contents or order (view, item count, sort column, direction) and
   destroy and rebuild on any change - it opens at the top. On an UNCHANGED key, any layout pass
   that put the holder back at its panel position must call `follow` before placing rows, or the
   rows jump to the top of a scrolled list.
8. **Before any `Destroy`, Adopt the holder back** to the panel and pin its position; destroy
   the list only once `find_uicomponent(list, "rows_holder")` comes back empty. `Destroy` takes
   every descendant with it. If the hand-back is refused, never hide the list - the rows are in
   it - hide only the slider and stop building lists.
9. **Size from data that is final.** Anything the refresh adds to the list after the list was
   built (the Exchange's log scan) changes its length, which changes the key, which rebuilds
   it at the top on the player's first scroll. Run it before computing the key.
10. **Skip writes whose text is already on screen**, because a drawn-whole list rewrites every
   row on every refresh. Keep `memo[row id .. "/" .. cell] = text` and return early on a match;
   the same for anything drawn from a series (a sparkline keyed by its values). Memo ROW cells
   only - a cell also written directly elsewhere makes the memo lie - and empty it when the panel
   is rebuilt, because new components have nothing written on them.

`EX.ensure_list`, `EX.drop_list`, `EX.follow_list`, `EX.scroll_poll` and `set_text` in
`zzz_derpy_chd_exchange.lua`; `tools/_scroll_harness.lua` tests it against stub components
whose `MoveTo` carries children, as the engine's does. `docs/GRAND_TRADE_EXCHANGE.md` s19.

### The windowed version, and why not

The first Exchange build (2026-10-01) and the Iron Court's Governors column draw a fixed pool
of cards, read `floor((clip_y - box_y) / pitch + 0.5)` on a 50ms poll, and refill the cards
when the first visible item changes. It scrolls - and every new position is a full redraw.
Measured on the Exchange: 25-200ms a redraw, so redrawing per tick froze the game during a
drag, and waiting for the drag to stop instead left the rows trailing the bar. Drawn whole
replaced it, and the Iron Court's Governors column was ported to drawn whole the same day
(`ICUI.gm_list` / `gm_follow` / `gm_scroll_poll` in `zzz_derpy_iron_court_ui_map.lua`). Its
holder is CREATED in `list_clip` (from the empty-row file `derpy_ic_gm_sp`) rather than adopted,
because its cards exist only for the list: when the list is rebuilt the holder and the cards go
with it, so steps 4 and 8's hand-back never arises. Not yet seen in game.

### What to position, and what to leave alone

The container, the clip window and the slider are yours to `MoveTo`. **`list_box` and `handle`
are not**: the List and VSlider callbacks own where those sit, and moving a `list_box` by hand
is how a list scrolls to somewhere it is not. `gen_guilds_ui.py` refuses either name in the
Lua's placement table for that reason.

### The check

`check_scroll_parts()` in `tools/gen_guilds_ui.py` asserts the five names, the four callbacks,
`sizetocontent` and the layout engine, and re-reads **CA's template**, not `tab_completer`, to
confirm the contract still holds after a patch. Checking against `tab_completer` is precisely
what let the inert build pass.

`[[wh3-scrolling-list-needs-listview-callback]]`

## Textures

**Every `imagepath` must be a real entry in a shipped pack.** A path that does not exist renders
as a **blank white square** with no error anywhere. `button_icon_close_24.png` survived a full
deploy that way; it does not exist in any pack. A byte-grep is not proof: it matches strings
*inside* other files, not pack entries. `gen_exchange_ui.py::_game_assets()` reads every path
out of the game's `ui*.pack` files with `tools/read_pack_index.py`, caches it to
`.skilltree_cache/ui_asset_paths.json`, and the selftest fails on any path not in that set.

**The same rule covers a path built at RUNTIME, and that one needs asking for.** `_game_assets()`
walks the three generated `.twui.xml` files, so it never sees a path a Lua `SetImagePath` call
assembles, and those are the ones a screenshot is least likely to catch, because they draw on
a page the player sees once. The Zharr Exchange's introduction resolves nine of them
(`EX.art(stem)` → `ui/campaign ui/effect_bundles/<stem>.png`), and `check_intro_art()` holds
every one against the same cached index rather than enumerating the packs a second time.

**Where to shop for icons.** `ui/campaign ui/effect_bundles/` holds 980 flat, consistently
framed icons (including a `trait_*` crest for every race) and is the right family for
anything drawn at 24x24. Do not mix it with `ui/buildings/icons/`, whose entries are bordered
art tiles and read as a different size class beside it. **Look at the art before choosing it**:
the packs are zstd behind a `u32` length prefix (`read_vanilla_loc._decompress`), so a contact
sheet of candidates is a dozen lines of Pillow, and picking by filename is guessing.

**`tile="true"` REPEATS the texture; it does not stretch it.** The generator emitted it on every
image at first, so a 339x51 button texture in a 100x26 box drew as a narrow repeated slab beside
the label (screenshotted 2026-09-04). Only a genuine background tile wants it. CA's own button
templates emit `this` / `uniqueguid` / `componentimage` / `width` / `height` and nothing else:
no tile, no dockpoint, no margin.

**`margin` is the 9-slice inset**: which border of the texture must not be stretched or
repeated. With `margin="0,0,0,0"` on a tiled texture the transparent edge repeats and shows
through as a grid of seams. It also must be smaller than half the component: margin 14 on a
26px-tall box makes the middle slice negative.

**A panel background is two layers**, copied from CA's `ui/templates/panel_frame.twui.xml`:
`panel_back_tile.png` at margin 5 and `panel_back_border.png` at margin 30, both at
`priority="60"`. One flat image stretched to panel size reads as no background at all.

**Inset the ground under `panel_back_border.png`.** Its outer 3px are transparent (alpha
0,0,0,25, then 255 at pixel 4, all sides and corners), so a picture drawn to the component's
edge shows past the brown line and the frame looks 5-10px inside the panel. The Great Guilds
draws tile, art, smoke and scrim at offset (4,4), size -8 (`GROUND_INSET`, 2026-09-30).

### Changing that background at runtime

**A panel's ground can be swapped from Lua, and the swap is addressed by INDEX.**
`SetImagePath(path, index)` replaces one of the images in the component's
`<componentimages>` list, counted in the order they are declared. CA's own words are that
an index set here "takes precedence over any set `script_icon_index` property", and with no
index at all it swaps image 0. The Great Guilds' panel declares five (tile, art, smoke,
scrim, frame) and the campaign Lua repaints image **1** as the player pages from guild to guild,
which is what makes the hall behind the text change with the guild on screen.

Three things follow, and each of them fails in silence:

- **The index is positional, so a new layer renumbers it.** Insert anything above the art
  and the same call now replaces the tile *underneath* it (hidden, so nothing on screen
  ever changes again) or the scrim, which is what every unplated label's contrast rests
  on. Nothing ties the Lua's constant to the generator's layer list, so
  `gen_guilds_ui.check_panel_bg()` does: it fails the build when `GGUI.BG_INDEX` stops
  matching the art's position in `PANEL_LAYERS`.
- **You cannot read back what is there.** `GetImagePath` hard-crashes the game, exactly as
  `GetTooltipText` does, so "only repaint when it changed" has to be a variable you keep,
  and a memo of that shape is wrong the moment the panel is destroyed and recreated, which
  presents as a panel stuck on its default ground. Repainting unconditionally on a refresh
  driven by clicks (not by a timer) is the cheaper correct answer.
- **A swapped-in ground is a text-contrast change, not a decoration change.** The Guilds
  panel's ground was picked on what it measures under its own scrim (p99 luminance 34,
  peak 131) because the Help tab draws twenty-one lines straight onto it with no plate
  between. Every picture in `Modding Files/reference/` measures brighter than that (the
  darkest is p99 55, most are 70 to 95), so `tools/make_guild_backgrounds.py` multiplies
  each one down until it measures what the original ground measures, reading that ceiling
  off the shipped file rather than from a number typed into the script. It also trims the
  letterbox bars and the bottom 16% of each source, because CA's logo is burnt into the
  artwork and a 9% crop left its crown sitting in the middle of five of the six grounds.

`tools/preview_guilds_panel.py <guild>` renders the panel with that guild's ground, since a
preview that only reads the `.twui.xml` draws the one background nobody with the mod
installed ever sees.

**The `offset` of an `<image>` is its top-left corner, docked or not.** Corrected 2026-12-23; this page used to
say that `dockpoint` and `offset` add up. In `ui3.pack`, 2,869 of the 3,863 layers docked `Center` at a size of
their own carry exactly the offset that centres them, and none carries zero. CA's body at (9,3) inside a 418x530
frame is one of them. A 20px cross at (5,5) docked `Center` in our 30px button draws centred in game. So write the
offset you would write with no dockpoint, and copy CA's only when both of your sizes match CA's. For a panel's
ground, a full-size body layer with no dockpoint is still the safe shape, because the border draws over the body.

**For a bar, a rule or any solid block use `ui/skins/default/1x1_blank_white.png` with a
`colour`.** A decorative texture squeezed to a few pixels averages out to nothing: the sparkline
bars were 7x14 slices of a 127x29 banner and read as faint dots; the row divider was
`parchment_divider.png` (256x256) squashed to 948x3 and was invisible. Colours are `#RRGGBBAA`,
alpha **last**.

**A left/right pair comes from ONE texture and `x_flipped="true"`.** CA ships no mirrored
arrow anywhere in `ui/skins/default`. Its own `ui/templates/cycle_button_arrow_next.twui.xml`
and `cycle_button_arrow_previous.twui.xml` name the **same five imagepaths** and differ by
exactly one attribute on the `<image>` metrics:

```xml
<image ... componentimage="..." width="49" height="45" x_flipped="true"/>
```

Two traps sit on top of that, and both shipped:

- **`x_flipped`, not `flipped`.** The short name is not an attribute the engine knows, and an
  unknown attribute is ignored in silence: two arrows pointing the same way, no error. Worse,
  a build-time check written against `flipped="true"` passes on **both** names, because it is a
  substring of the real one. Count the full string, and count it in the **rendered** file: a
  missing emitter in a generator looks identical from the generator's own side.
- **Flip every state.** The glyph is a layer of `standard` *and* `hover`; flipping only
  `standard` mirrors the arrow the instant the mouse arrives.

**`button_cycle_arrow_active.png` is not a glyph; it is a whole button.** That template names
the `button_cycle_arrow_*` files and nothing else, so the texture is an arrow-*shaped* red plate
with its own bronze border, 49x45. Laid over a plate of your own it reads as a slab with a mark
on it. `button_indicator_arrow_active.png` is the same kind of file. The bare directional glyph
that does exist is **`ui/skins/default/icon_credits_back.png`**: a flat bronze triangle pointing
LEFT on transparency, 56x56, the same family as `icon_cross_small` and `icon_question_mark`,
so it sits on `button_round_small_active.png` exactly the way a close or help button does.

**A 9-slice cannot bend, so a curved border is ART.** CA's frame is four straight rails and
four corner ornaments; there is no rotation and nothing that follows a path, so a round or
half-round widget gets its border the same way it gets its fill - as a picture the same size
as the box, declared after everything it covers. Do not invent the metal: **measure CA's**.
`ui/skins/default/panel_back_border.png` is the same six pixels on all four sides - one of
soft edge at alpha 25, three of bronze, then black at alpha 172 and 54 going inward - and the
bronze is **lit from above**, so the top rail's outer pixel is `(181,152,107)` and the bottom
rail's is `(76,44,19)`. Interpolating those three rails by the outward normal's up-component
gives an arc that belongs to the same panel; one flat bronze all the way round does not. Three
pixels is right against a panel edge and reads as a hairline round a 210px radius - resample
the ramp to widen it rather than padding it, so the bevel keeps CA's shape.
(`tools/gen_ic_ui.py::rim_pixels`, the Iron Court dial, 2026-09-13.)

**To see a texture before you ship it**, pull it out of the pack and look: `read_pack_index.read`
gives the bytes, `read_vanilla_loc._decompress` strips the `u32`+zstd wrapper, and Pillow will
build a contact sheet. Twelve candidates on one sheet answered "which of these is a bare arrow"
in one look, after two rounds of guessing from filenames had produced the wrong texture twice.

`[[wh3-twui-arrow-direction-is-flipped-attribute]]` `[[wh3-twui-particle-colour-is-rgba]]`

### Drawing a line between two points

A stretched image and `SetImageRotation(index, radians)` draw a line anywhere on the screen (2026-12-28). With no pivot given, the image turns about its own centre, measured in a screenshot at 0, 45, 90 and 135 degrees.
So `Resize` it to the line's length, `MoveTo` it so that its centre is the middle of the line, and turn it by `math.atan2(dy, dx)`. Passing
half the width and height as the pivot moves the image away. `common.take_screenshot` leaves the interface out;
`tools/wh3_window_grab.ps1` includes it. With a UI scale the two differ: 1600x900 for the script was 1280x720 in the picture.

For a line between two points of the battlefield, `WorldSpaceToScreenSpace` gives x and y, but its `w` is the straight distance from the camera, **not** the depth.
Work the depth out yourself, `(point - camera) . forward`, or a box drawn with it drifts off its object towards the edges of the screen. A point behind the camera has to be cut off first.

A component made at runtime is sorted by the `priority` in its **layout file**. `PropagatePriority` after `CreateComponent` does not sort it again. The battle root has `box_selection` at -10,
`tactical_map` and `unit_id_holder` at -1 and `hud_battle` at 0, so a world overlay at -3 stays under the interface.

## Text

```xml
<component_text texthalign="Center" textvalign="Center"
                textxoffset="4.00,0.00" textyoffset="0.00,0.00"
                texthbehaviour="Never split"
                font_m_size="12" font_m_colour="#FFF8D7FF"
                font_m_leading="3" fontcat_name="body_12"/>
```

- `texthalign` is **horizontal**, `textvalign` is **vertical**. The generator had them the other
  way round.
- The value is American **`Center`**. `Centre` is not in the engine's vocabulary and an unknown
  value is **ignored in silence**, so every button label sat left and high. Counted in
  `ui3.pack`: `textvalign` Center 8734 / Bottom 219, `texthalign` Center 3981 / Right 631.
- **`fontcat_name` is a name from a fixed vocabulary, not a size.** Counted across `ui.pack`,
  `ui2.pack` and `ui3.pack`: **32 distinct values**, and the only `body_*` sizes CA has are
  **body_10, body_12, body_16** (plus `body_12_bold`, `body_12_italic`, `body_alternative_12`).
  The header family is `header_12/14/16/18`, `header_16_bold/18_bold/20_bold/24_bold`,
  `header_alternative_18`. An unknown value is **not an error and not a blank**: the engine falls
  back, so the label draws at a size nobody chose, and `font_m_size` does not rescue it. The
  example above said `body_13` and the shared emitter built the name as `"body_%d" % size`, so
  every size-14 label in the Zharr Exchange and The Great Guilds shipped `body_14`. Fixed at
  source: `EU.fontcat()` snaps a requested size to the nearest real category or takes an explicit
  `fontcat=`, and `gen_guilds_ui.check()` refuses on any name outside `EU.FONTCATS`.
- Set the string from Lua with `SetStateText`. Do not build a padded single-line header: the
  font is proportional, so spaces never line up with the columns below. Use **one label per
  column** and keep its x in step with the row's.
- **`font_m_colour` did not colour a runtime-created text cell** (measured 2026-11-15, the
  Director's World Chronicle). Its labels (`header_14`, `#FFD37A`) and description lines
  (`body_12`, `#C8B48C`), created with `CreateComponent` and filled with `SetText`, drew at
  (252, 245, 213), the cream every other cell had. In the same panel, `[[col:yellow]]` markup drew
  yellow. Whether the font category or `SetText` overrides the attribute is not known. Colour
  through markup with a name from `db/ui_colours_tables` (CA's own faded body text is
  `ui_font_faded_grey_beige`, `A99F89`), and leave the cells at one cream, or the offline preview
  draws colours the game does not. The Director's generator checks each markup name against the table.
- A text offset larger than the box draws the text *outside* it: the first header carried
  `textyoffset="44.00,0.00"` in a 22px box, so it drew below itself behind row 1 and was
  invisible on screen. Vertical centring replaces every hand-tuned y nudge.

## Sound

UI click sound is a component **attribute**, not a script call:

```xml
soundcategory="UI_GBL_TMP_Square_Large_Text_Button"
```

`common.trigger_soundevent` takes a sound **event**; CA's UI clicks are driven by these
**categories**. An invented category name is silent with no error, so harvest real ones out of
`ui3.pack`. Four that are confirmed:

| Category | Uses in ui3.pack | For |
|---|---|---|
| `UI_GBL_HUD_Purchase` | 7 | a generic buy |
| `UI_GBL_TMP_Square_Large_Text_Button` | 39 | the rectangular text button |
| `UI_GBL_TMP_Round_Medium_Button` | 38 | a 48px round HUD button |
| `UI_GBL_TMP_Round_Small_Button` | 232 | a small round button |

A panel created at runtime is not an animated CA panel and has no open/close sound of its own.
The opener's and the close button's own clicks are what a player hears, and that is enough.

`gen_exchange_ui.py::selftest()` asserts every `interactive="true"` component carries a
`soundcategory`.

## Tooltips

**Literal text, never a loc key.** This section said the opposite until 2026-09-06 and the
example below used to be `{{tr:...}}`; both were wrong.

```xml
tooltipslocalised="true" componentleveltooltip="Buy a lot||Bought at the price shown."
```

`Title||Body` is CA's split, and it **only works as literal attribute text**. Routed through a
loc key of your own the pipes render verbatim on screen (screenshotted twice). `{{tr:X}}` is a
*text replacement* lookup (`ui_text_replacements_localised_text_X`) and that consumer is what
applies the split; a bare loc key never reaches it. All 498 vanilla loc values containing `||`
live in `ui_text_replacements`. CA writes 1,076 literal tooltips against 178 `{{tr:}}` ones.

The cost is that literal text is not localisable. That is the trade.

**A tooltip needs an INTERACTIVE component or it is never reached.** Counted in `ui3.pack`: of
1,747 `componentleveltooltip`s, **1,670 sit on an element declaring `interactive="true"`**, and
several of the 77 that do not are placeholders (`[PH] ...`, keyboard mash). CA's own words for
the flag, from `cco/documentation.html`: *"Interactivity determines if a component can handle
mouse interactions like clicks and mouseovers."* A tooltip on a plain text cell is set, correct
and invisible. Add `SetInteractive(true)` beside it. A cell that is not clickable can still be
hoverable.

**Write a runtime tooltip BEFORE the hover, never in a `ComponentMouseOn` listener.** That event
does not reach a component made on the ui root. The Great Guilds' opener wrote its tooltip there
from 2026-09-24 and showed none until 2026-10-11, with no error in the log. The HUD hub's v1
hover failed the same way. Write it when drawing, or on the UI clock as the component goes from
hidden to shown (`GGUI.tip_poll`, in the 300ms follow poll). If it reads loc, keep it out of
turn handlers: a loc read there was a turn-1 CTD that `pcall` did not catch.

**Length.** Over roughly 60 characters a tooltip without the `||` split renders in a box that
does not grow and clips mid-glyph on line two. CA's own literal tooltips that skip the split run
to a **median of 42 characters**.

### When the component's meaning changes between views: set it at runtime

A `componentleveltooltip` is one string for the life of the component. If a cell is reused (a
gold price in one view, a percentage in the next), no single attribute is true, and the pair goes
on at runtime instead:

```lua
c:SetTooltipText(text, true)     -- true = all states, or only the default state answers
c:SetInteractive(true)
```

Proven in game 2026-09-06 on plain text cells. **Keep these under ~60 characters and skip the
`||` split entirely**: the split has only ever been verified through the XML attribute, never
through `SetTooltipText`.

**And a view with nothing to say must CLEAR every cell, not skip it.** Reported from play
2026-09-08: the Zharr Exchange's Log view answered on hover with the Houses view's trend legend,
"^ up, v down, - held", over the line "Delisted. The house is gone." The writer returned early
for a view that had no tooltip table, so the cells kept what the last view wrote. Two halves,
and the second is the one that is easy to miss:

- **Walk the cell map, not the view's own entries.** Iterating this view's tooltips writes only
  the columns it explains; a column it does not mention is never touched and keeps what it had.
- **Walk every row, not just the ones this view draws.** A hidden row still holds its old text
  and is one view switch from showing it.

Clearing is a write, and the pair has to come apart:

```lua
c:SetTooltipText(text, true)
c:SetInteractive(text ~= "")     -- an empty tooltip on an interactive cell still eats the
                                 -- mouse and draws an empty box over the row
```

None of this fails loudly: the text is set, the component is valid, nothing throws, and it is
invisible in a screenshot taken with the pointer off the row. Only a player hovering the wrong
column ever sees it. `[[wh3-shared-cells-must-be-cleared-not-skipped]]`

Never **read** a HUD button's tooltip or image at runtime: `GetTooltipText` and `GetImagePath`
both hard-crash at the same address. `Position()` and `Bounds()` are safe.

`[[wh3-tooltip-pipe-split-needs-literal-text]]` `[[wh3-gettooltiptext-reads-current-state]]`
`[[wh3-placeholder-loc-key-silent-empty-tooltip]]`

## Your panel does not block the map until you say so

A runtime-created panel draws over the campaign map and **consumes nothing**. Hovering it raises
the region and army tooltips of whatever sits behind it, because a component that cannot handle
a mouseover does not eat one either.

```lua
panel:SetVisible(visible)
panel:SetInteractive(visible)    -- follows visibility; NEVER a literal true
```

**An interactive container does not swallow its children's clicks**: CA's rituals panel ships
`agent_list`, `bottom` and `action` interactive with working children inside them.

**In battle the 3D units see through it differently** (measured 2026-12-28): the unit under the pointer stays hovered, ring, outline
and order path drawn, unless the part over it is visible as well as interactive. Opacity 0, or nothing in it to draw, still
blocks; a hidden one does not, nor does CA's `first_person_ui` made interactive.

**Interactive-while-hidden is the worse bug**: a panel-sized dead zone in the middle of the map
that nothing on screen explains, and that no player would ever file against your mod. Write the
flag in the one place visibility is written, from the same variable.

## Pinning UI to the campaign map

Measured on the Iron Court's Governors view (2026-09-30, builds 6D8BE636 to FBCCB439). A pin
that follows a settlement
as the camera moves is a component with one callback and a context, nothing more:

```xml
<callbackwithcontextlist>
    <callback_with_context callback_id="ContextWorldSpaceComponent"
        context_object_id="CcoCampaignSettlement" context_function_id="Position">
        <child_m_user_properties>
            <property name="depth_disabled" value="1"/>
        </child_m_user_properties>
    </callback_with_context>
</callbackwithcontextlist>
```

- **CA's own, verbatim**: `dlc25_black_towers.twui.xml`'s `template_black_tower_slot` and
  `kislev_atamans.twui.xml`. Kislev's template carries no `offset_x/y/z`. Set the context from Lua
  with `component:SetContextObject(cco("CcoCampaignSettlement", settlement_cqi))`.
- **No `ContextOpacitySetter`.** CA's black-tower slot carries a fade; copy it and the pin draws
  NOTHING. The fade reads the component's own screen y, and a pin made from Lua starts at its
  holder's corner, y = 0: 0/50 is fully transparent (build A06C68A6, 2026-09-29 - the marker
  tracked its settlement and took clicks, and was invisible). 26 of CA's 28 pinned layouts carry
  no fade.
- **Stand it on the point with CA's map-pin anchor**, `component_anchor_point="0.50,1.00"` - the
  box's bottom centre, as `worldroots_forest` and `dlc27_nor_seafang_overlay` do. It works on a
  runtime-made component: the pin's tip touched its settlement (build 7F0D1A29). A box's height
  is then what sets how far above the point its art draws.
- **The holder is the panel's FIRST child and takes no clicks.** Children draw in declaration
  order and a component made at runtime is its parent's LAST child: made straight into the panel,
  the pins drew over the column and took its clicks. Declared first, everything the file declares
  after it draws over them, and bare map beside a pin still takes the click.
- **Repaint a pin in place; never remake it per refresh.** A new one starts at the holder's
  corner until the engine places it, so remaking every pin on every click flashes them all there.
  Destroy only the pin whose settlement moved or went.
- **A runtime child lands at its parent's origin** (measured 2026-09-04), so sibling components
  with identical boxes, the same anchor and the same context stand on the same point. That is how
  the pin carries a masked face, two text plates and a badge that are not its children - five
  siblings, made in draw order: pin, face, name plate, loyalty plate, badge.
- **`maskimage`** is a component-level attribute, between `uniqueguid` and `currentstate`. Its
  value is the GUID of the component's own mask `componentimage`, listed LAST in every state (CA's
  `drag_icon` in `kislev_atamans.twui.xml`). It clips the WHOLE component, so a badge meant to
  sit over a masked face is a sibling, not a layer. The face drew round in game (build 6D8BE636).
  TWUI Studio's rasteriser has no maskimage: the preview draws that face square.
- **A `Center` text ignores `textyoffset` except to shrink.** Seen in game 2026-12-23: a tab label with
  `textvalign="Center" textyoffset="26.00,0.00"` in a 50px button was drawn smaller, still in the middle, on top of
  its icon. Bottom padding from 3 to 12 px, set live, did not move the line either. For a label under an icon use
  CA's shape, `textvalign="Bottom" textyoffset="0.00,12.00"`
  (`hellforge_panel_unit_tab.twui.xml`).
- **A button beside `resources_bar` needs a priority.** With 1600x900 of UI space it lands under CA's minimap frame
  (`bar_small_top`, priority 1) and only its rim shows, though it still takes clicks (seen 2026-12-23). Priority 2 puts
  it above the frame and below the minimap's contents (20) and the panels (40 and up); not yet confirmed in game.
- **A text wider than its box is shrunk, then cut with "...".** Seen in game 2026-12-23. `tools/read_cuf.py` reads
  CA's own `.cuf` fonts, and its widths matched `TextDimensions()` on seven labels to the pixel, so text fit can be
  settled with the game shut: `read_cuf.font("body_12").width(text)`.
- **`textyoffset` is (top, bottom) PADDING, not a shift.** CA sets both figures in 2,236 text
  blocks (`"4.00,8.00"`, `"0.00,12.00"`); a negative value is clamped to nothing (build 7F0D1A29).
  To put one line on a plate inside a taller box, centre it with no padding and size the box so
  the plate is its middle.
- **Letting the map have the mouse:** `panel:SetInteractive(false)` and the backdrop, image 0,
  cleared to a transparent file. With both, drag, edge-scroll, zoom and the camera keys all work
  through the open panel (build 6D8BE636). A pin whose art covers its settlement takes that
  settlement's click - stand it above the point. **Open:** the game's own map tooltips did not
  appear over bare map with the court open; hiding the HUD (`show_hud(false)` hides every visible
  root child) is the suspect, since CA's world-space UI lives under `root > 3d_ui_parent`
  (`wh_campaign_interventions.lua`). Unprobed.
- **No script call tints a map region** - CA's docs and all 7,540 shipped scripts offer
  `highlight_*` and no colour. A party's colour went on the pin's name plate instead.

**Over a battle unit** (Third-Person Battles' unit bars, measured 2026-10-19). It uses the
same callback on
`CcoBattleUnit.Position`, CA's own `template_3d_unit` in `ui/dev_ui/custom_dev_ui/common/example.twui.xml`.

- **`cco` is not in `_G` in battle.** It is a callable table in `core:get_env()`, the environment a mod file runs in.
  A module with a local of the same name must take the global first: `local context = cco` at file scope. The bar
  went unbound and sat at the screen's corner on `_G.cco`. The id is `tostring(unit:unique_ui_id())`, and that works
  for enemy units too.
- **`offset_y` is metres above the unit**, a property of the callback itself (`child_m_user_properties`).
  CA's callback doc lists `offset_x/y/z`, `depth_disabled`, `dock_top`, `show_offscreen` and the
  `height_offset_*` distance scaling. A value set per unit means one layout per height.
- **The engine hides the pin while its unit is off screen or behind the camera**, and stops refilling it.
  On screen, the box's bottom centre stood on the projected point within 2 px.
- **The engine owns the pinned component's own visibility.** It sets it every frame (shown while on screen), so a
  `SetVisible` on it is undone: a probe flipped two pins and both were back 2 s later. Show and hide a plain parent
  instead. `CreateComponent` returns the layout's top component, so the callback goes one level below it
  (`root > derpy_tp_bar > pin > base`). Shipped wrong on 2026-10-19: the distance limit showed bars on units 300-500 m
  off and hid the ones beside him, while the harness, which had no engine, passed.
- **`ContextFillBar` uses its PARENT for 100%** (CA's doc), so the fills are children of the bar's base. Children of a
  runtime-made component land at its corner, so give them the parent's box. Draw an edge as an image larger than the
  box, at offset -1,-1, and not as an offset child. `ContextColourSetter` on `AllianceColour` colours a fill by side:
  CA's `ui_colours` gives ours `#A2EC17`, an ally `#68CEFF` and an enemy `#FF2D2D`. `get_context_value` reads a
  Colour as nil, so the drawn colour can only be checked by eye.

## Clicks

One global listener, filtered on the component id, because `ComponentLClickUp` fires for every
click in the game:

```lua
core:add_listener("zharr_exchange_click", "ComponentLClickUp",
    function(context)
        local s = context.string
        return s == EX.BUTTON or s == "close_button" or s == "btn_buy" or s == "btn_sell"
    end,
    function(context)
        local clicked = UIComponent(context.component)
        local row = UIComponent(clicked:Parent())   -- the button carries no key
        local id = row:Id()
        ...
    end, true)
```

`context.string` is the clicked component's **id**, so every row's Buy button reports the same
`btn_buy`. Walk up to the parent row and read its id to know which one. That is why row
components are named `<row>_<key>`.

Anything that changes game state must be multiplayer-safe: route it through
`CampaignUI.TriggerCampaignScriptEvent(faction_cqi, trigger_string)` and do the work in the
`UITrigger` handler. The Exchange has done this since 2026-09-09: every click that changes the
game goes through `EX.mp_send`, which in single player calls the operation directly. That route
has never been run on two machines.

## Reaching a CA panel from your own

`PanelOpenedCampaign` fires for **every** panel, so the filter is mandatory, and the panel's
list is filled from its context a frame *after* it opens:

```lua
core:add_listener("zharr_exchange_rites_panel", "PanelOpenedCampaign",
    function(context) return context.string == "rituals_panel" end,
    function() cm:callback(EX.hide_cards, 0.1, "zharr_hide_cards") end, true)
```

Hiding cards you own inside CA's list is component-side and by id:

```lua
local list = find_uicomponent(core:get_ui_root(), "rituals_panel", "panel_frame",
                              "context_rituals_list")
for i = 0, list:ChildCount() - 1 do
    local e = UIComponent(list:Find(i))
    local rk = string.match(e:Id(), "CcoCampaignRitual%d+(.+)")
    if rk and string.sub(rk, 1, string.len(EX.PREFIX)) == EX.PREFIX then e:SetVisible(false) end
end
```

The Exchange dropped its trade rituals on 2026-09-05, and `EX.hide_cards` and this listener
went with them. The author's commission panel, in another mod, still reaches
`context_rituals_list` this way.

`[[wh3-panelopened-fires-for-every-panel]]`

## Placing a button on the HUD

**The HUD is not laid out when the first-tick callback runs.** Reading `button_rituals` then
reported a position off the edge of the screen: our button was placed at 2517,1429 on a
2717x1419 display, invisible. Once the HUD settles the same button reads 1705,846.

The anchor can also be **absent** at that moment, so a one-shot `CreateComponent` silently did
nothing forever. Retry **creation and placement**, and reject an off-screen answer:

```lua
function EX.place_button(attempt)
    local root = core:get_ui_root()
    local b = find_uicomponent(root, EX.BUTTON)
    -- CREATE ON THE UI ROOT. Never on the anchor - see "the anchor is a ruler" below.
    if not is_uicomponent(b) then
        root:CreateComponent(EX.BUTTON, EX.BUTTON_FILE)
        b = find_uicomponent(root, EX.BUTTON)
    end
    local x, y, anchor = EX.button_anchor()
    if not is_uicomponent(b) or not x or x < 0 or x + 48 > sw then
        if attempt < 8 then
            cm:callback(function() EX.place_button(attempt + 1) end, 2.0, "..." .. attempt)
        end
        return
    end
    b:MoveTo(x, y); b:SetVisible(true)
    -- READ IT BACK. Nothing else in the engine reports a lost layout fight.
    local ax, ay = b:Position()
    if ax ~= x or ay ~= y then out("MoveTo OVERRIDDEN - something else lays this out") end
end
```

### The anchor is a RULER, never a parent

An earlier version of the snippet above did `UIComponent(rites:Parent()):CreateComponent(...)`.
**That is a bug, and it shipped.** `button_rituals:Parent()` is `button_group_management`, which
carries

```xml
<LayoutEngine type="RadialList" starting_angle="3.64773798" arc="3.490659"
              spacing="0.715584993" radius="95" clockwise="true"/>
```

A layout group **owns** its children's positions, so the button became an extra slot on the
Chaos Dwarf ring and CA moved it back onto the arc on every re-layout. `MoveTo` does not lose a
fight with a layout engine; it never gets to have one.

Create on the UI root (the same parent a runtime panel uses, no `LayoutEngine`, always present)
and only **read** coordinates off the anchor. Reading cannot be overridden; being a child can.

The same ownership is the route when you **want** a slot in CA's group. Resource Overhaul's
provisions button (2026-10-20) is a copy of
CA's recruitment button under `button_group_army`; native `Layout()` grew that frame from 329 to
388 logical pixels and recentred all four buttons, with no `MoveTo` at all. A copied CA button
has ten states, and badge text written on one is gone on the next: write it on every state and
put the current state back.

### A component's box is not its art

Three HUD anchors have now been wrong, all the same way:

| anchor | what went wrong |
|---|---|
| `button_rituals:Parent()` | RadialList owns its children |
| `root:Bounds()` for the screen size | `Bounds()` includes children; use `Dimensions()` |
| `resources_bar_holder:Position()` | its own child **overhangs it on both sides** |

That last one, measured live on 1920x1080:

```
resources_bar_holder   pos 564,0    792x67
resources_bar          pos 431,-4  1019x60    <- the art, 133px left and 94px right of its parent
```

The holder's 792x67 box describes nothing that is drawn. **Measure the component that is
actually drawn, live, on every placement call**. Never derive a HUD position from CA's XML
(the strip's `docked Top Center` + `anchor 0.50` + `offset 404` works out to ~968 by hand and is
wrong by 460px), and never from a parent's declared size.

**And this cuts both ways: nothing is clipped to its parent.** CA's `resources_bar`
overhanging its holder by 133px is not a special case, it is the rule. An `<image>` in a
component's `<imagemetrics>` draws at exactly the rect it is given, so a rect larger than
the component paints *outside the panel*, over the campaign map.

MEASURED IN GAME 2026-09-12. The Great Guilds panel's 790x700 ground was overscanned to
822x732 at offset `-16,-16`, on the assumption that the engine would crop the picture's dead
outer rows to the component. It does not. The art and its scrim ringed the panel with 16px
of black **outside the gold frame**. The outermost thing a panel draws must be its frame.

There is no "overscan to crop" idiom in twui: a picture's own edges are what you get. If an
art file's edge is unusable, the frame's 9-slice `margin` is the knob, or pick other art.
Deliberate insets go the other way and are safe for exactly the same reason: a **negative**
`dw`/`dh` with `dockpoint="Center"` draws inside the component and cannot escape, which is
what every icon and button plate here uses. A positive `dw`/`dh` is always a bug, and
`tools/gen_guilds_ui.py` `check()` now refuses one.

### Its END is not fixed either

`resources_bar` is docked `Top Center`, anchor 0.5, with a `HorizontalList`
`sizetocontent="true"` (ui3.pack `hud_campaign_resource_bar_wh3.twui.xml`). It GROWS BOTH
WAYS as effect icons and faction widgets appear. Its right end measured 1294..1452 across
one day's logs on the same 1920x1080 screen, and a button placed off that end moved every
few turns. **Anchor to its centre (`bx + bw/2`), which is fixed**, and place in the row
under it (`by + bh + gap`), which it never covers. CA hangs a few widgets below the
strip's middle (Middenland's Drakwald threat bar, the Dwarf grudge holder), so keep clear
of the centre itself. The Guilds and Exchange buttons did this briefly on 2026-09-27. The
player had it reverted: they want the buttons BESIDE the bar and accept that they move
with it. Ask before moving an opener off the top row.

**With two or more of the openers installed, a hub takes over (2026-10-01).** There were four
openers until the Director's World Chronicle made five on 2026-11-15. One 48px
hub button sits in the Exchange's old slot, and hovering it shows the mods' own buttons in a
COLUMN under it on a plate, unfolding out of the hub over 125ms and folding back into it when the mouse has been gone for one 100ms poll. **The plate is baked, not referenced:** drawn straight from CA's 256px `panel_stack`, the nine-slice squeezed the top and bottom frame 8:1 into a 76px box and both edges blurred in game. `tools/sync_derpy_hub.py` joins the file's edges down to 76x128 as `ui/derpy_hub/plate.png` (each pack ships the same bytes), so nothing is scaled across. The plate is interactive, so the gaps between buttons count as hovered, and it is `Adopt`ed in front of the hub and buttons in the root's child list so it draws behind them. **Hover is
polled, not heard:** version 1 opened on `ComponentMouseOn`/`MouseOff` and in game the column
only ever opened on a click (2026-10-01). Version 2 asks `IsMouseOverChildren()` every 100ms,
on the hub and on the open column's buttons, and counts a hidden one as not hovered. The hub is `Modding Files/source/derpy_hub/derpy_hud_hub.lua`, copied into
each pack as `derpy_hub_<ic|gg|ex|mr|lb|dr>.lua` by `tools/sync_derpy_hub.py`, and the copy with
the highest `HUB_VERSION` serves all of them. Each mod appends `{key, button, order, label, live,
wants}` to `DERPY_HUB_QUEUE` and has ONE guard: while `DERPY_HUB.manages(key)` is true it
neither moves nor shows its button. The hub's poll only ever HIDES column buttons, because
`ICUI.show_hud` restores every root child when the court closes.

**The left bar submod (2026-10-11, `derpy_hub_left_bar.pack`, hub version 6).** Its copy,
`derpy_hub_lb.lua`, sets `DERPY_HUB_LEFT_BAR`, and the hub then lives in CA's top-left
`menu_bar > buttongroup` with even one mod installed. That group is a `HorizontalList` with
`sizetocontent` (`ui/common ui/menu_bar.twui.xml`, ui3.pack), and the bar art and its end
ornament are the group's own images, so a child made IN it is laid out by CA and the bar grows
round it. MCT puts its button there the same way. The hub is `CreateComponent`ed there from
CA's `ui/templates/round_small_button` (38px, resting state `active`, not `standard`), so it
matches its neighbours and takes the culture skin. It is never `MoveTo`'d. `place()` reads its
`Position()` each poll and hangs the column and plate under it. **The icon is baked:** that
template draws image 0 at the full 38px and CA's icons for it are 38px files with a ~22px glyph,
so the hub's 60px icon is shrunk to 24px on a 38px canvas (`ui/derpy_hub/icon_small.png`).
With no menu bar the hub hands every button back, as it does with no strip. Build with
`py tools/sync_derpy_hub.py --pack-left-bar`. The copy is a full hub at a higher version, so it
serves packs still shipping version 5.

**What they do instead is FOLLOW the end.** No event fires when a component changes size,
so placement at load and turn start leaves the button where the end used to be, and it
jumps later. `cm:repeat_real_callback` (the UI clock, local, MP-safe for a pure MoveTo)
re-reads the anchor every 300ms and moves only on a change: `GGUI.follow_bar`,
`EX.follow_bar`.

### A fallback must not resolve to different geometry

The teleport that followed: the anchor fell back to the holder when the child was not yet
readable, so the first-tick placement and the first click disagreed by 133px and the button
visibly jumped. Both lines were in `script_log`:

```
opener button at 512,9 (resources_bar_holder)
opener button at 379,9 (resources_bar_holder)
```

**A fallback that resolves to a different position turns "not ready yet" into a guaranteed
visible jump.** Fall back only when the anchor is *absent entirely* (a CA rename); while it is
merely still loading, retry. And put the anchor's name in the log line. A silent fallback
otherwise reads as the button moving on its own.

`[[wh3-uicreated-fires-before-world]]` `[[wh3-layout-group-overrides-moveto]]`
`[[wh3-bounds-includes-children-dimensions-does-not]]`

## `find_uicomponent` returns `false`, not `nil`

This cost a full debugging round and a deploy. `find_uicomponent` returns boolean `false` when
it finds nothing, so `tostring(c ~= nil)` prints `true` for a component that does not exist
while `if c then` takes the false branch. **Use `is_uicomponent(c)`**, always, including in
debug probes, which is where the wrong answer did the damage.

The same probe had a mistyped component name in it. A wrong name and a genuinely missing
component are indistinguishable at the call site, so check the constant before believing the
probe.

`[[wh3-lua-nil-vs-false-and-call-each]]`

## `is_uicomponent()` is a TYPE test: never cache a component

The companion trap, and a worse one, because the guard *looks* like it is doing the checking.
`is_uicomponent(c)` answers "is this a UIComponent value", **not** "does this component still
exist". A component the engine has since destroyed passes it happily.

So a cache like this is a bug with a delayed fuse:

```lua
EX.rows[res] = find_uicomponent(holder, name)   -- held for the whole session
...
local row = EX.rows[res]
if is_uicomponent(row) then                     -- passes, even when row is dead
    set_text(row, "row_name", ...)              -- -> find_uicomponent(<dead parent>, ...)
end
```

The failure surfaces one call later and **inside CA's code**, which is what makes it hard to
trace back:

```
ERROR: find_single_uicomponent() called but supplied parent [UIComponent (...)] is not a ui component
ERROR: uicomponent_descended_from() called but supplied uicomponent [UIComponent (...)] is not a ui component
ERROR: output_uicomponent() called but supplied object [UIComponent (...)] is not a ui component
```

One session logged **1,350 of these in eight minutes** and grew `script_log` from 988KB to
2.2MB; the HUD button stopped responding because CA's click plumbing could not even *log* the
clicked component before erroring. There is no liveness accessor to call instead (a dead handle
is indistinguishable from a live one until you use it), so **the rule is not to keep one**. Look
the component up fresh. Two `find_uicomponent` calls on a panel open cost nothing.

The one thing worth caching is a *number* you derived from a component (a measured anchor
position), never the component itself.

`[[wh3-is-uicomponent-is-a-type-test]]`

### `UIComponent()` casts an ADDRESS, never a component

CA documents `UIComponent(address)` as casting "a component memory address, returned by several
functions such as `uicomponent:Find`". Handing it a value that is already a UIComponent
(`find_uicomponent`'s answer, or the result of an earlier cast) is outside that contract: a
2026-10-20 bridge probe that did exactly that was the last command before a crash (null read,
`Warhammer3.exe+0x1334F80`). Not traced to the
instruction, but the fix costs nothing: cast only what `Find(i)`, `Parent()` or a context hands
back as an address, and call methods on a component directly.

## Hover states

Two separate things have to be right, and getting either wrong is silent.

**1. The transition map is what makes a state reachable.** A `<hover>` state with no
`<transitionmap>` edge pointing at it is never entered: the state is in the file, the engine
has no way to reach it, and the button simply never lights. The vocabulary, read out of CA's own
`ui/templates/round_small_button.twui.xml` in `ui3.pack`:

| `index` | edge |
|---|---|
| omitted (0) | mouse enters |
| `1` | mouse leaves |
| `2` | mouse down |

CA's eleven-state button is an explicit graph: `active -> [(0, hover)]`,
`hover -> [(1, active), (2, down)]`. The minimum useful pair is two states and two edges:

```xml
<standard this="SGUID" name="standard" width="100" height="26" interactive="true" ...>
  <imagemetrics>...the unlit texture...</imagemetrics>
  <transitionmap>
    <transition transition_m_target_state="HGUID"/>
  </transitionmap>
  <component_text .../>
</standard>
<hover this="HGUID" name="hover" width="100" height="26" interactive="true" ...>
  <imagemetrics>...the lit texture...</imagemetrics>
  <transitionmap>
    <transition index="1" transition_m_target_state="SGUID"/>
  </transitionmap>
  <component_text .../>
</hover>
```

`<componentimages>` is a **component**-level list; each state's `<imagemetrics>` picks the
entries it draws by GUID. A texture used by both states appears twice in that list, which is
harmless. CA does the same.

Every state needs its own `<component_text>` or the label draws in the engine's default font the
instant the mouse arrives. Every `_active` texture in `ui/skins/default` has a `_hover` sibling.

**2. `SetStateText` writes to the CURRENT STATE ONLY**. CA documents it in those words. A
button with a hover state whose label is set once draws *nothing* while the mouse is over it,
and the label returns when the mouse leaves. Write it into each state, and **restore** the state
rather than forcing `standard`: a panel that refreshes after a click is refreshing a button the
mouse is by definition still over.

```lua
local was = c:CurrentState()
c:SetState("hover")    c:SetStateText(text)
c:SetState("standard") c:SetStateText(text)
if was and was ~= "" and was ~= "standard" then c:SetState(was) end
```

Do this only for components that actually have two states; `SetState` with a name a component
does not have returns false, and calling it on every text cell of every row is unmeasured noise.

A **tab** is still not worth it: it needs `selected` and `selected_hover` too, doubling the
states again for a control that a pair of arrow buttons and a page counter already expresses.

`[[wh3-hover-state-needs-transitionmap]]` `[[wh3-setstatetext-is-per-state]]`

### A tab or list line without a button plate

CA ships art for a line you can select: `ui/skins/default/selectable_non_button_hover_gradient.png`, a red fade to the right, and `selectable_non_button_tile_bg.png`, a dark red texture. The Resource Vault's side tabs (2026-12-24) use the fade as each tab's hover state and draw the open tab with **one** strip of both pictures, created before the tabs so it lies under them, and moved with `MoveTo`. That replaces swapping two images on every tab. A tab still needs a faint wash in its standard state, as a row does, to take the mouse. Seen in game 2026-12-24: the fade, the strip and the clicks all work.

## Effects on a runtime panel

What the Iron Court uses for "a seat was taken", each seen in game on 2026-09-28 on a component
created at runtime, from a survey of which CA panel does what.

- **A glowing edge is an image LAYER, swapped, not a state.** Ship the layer in the component's
  state holding `MASK_NONE` (a transparent image), then `SetImagePath(path, index)` writes the
  glow in and `MASK_NONE` takes it out. Write it on **every** redraw, including the "no edge"
  case. A list row is recycled from view to view, so a row that is only ever lit keeps the last
  view's edge.
- **`glow_pulse_t0` is a layer attribute and it runs on a runtime component.** On the image
  layer: `shader_name="glow_pulse_t0"` and `shadertechnique_vars="min,max,interval,offset"`. CA's
  Tower of Zharr furnace uses `1.00,1.30,0.80,0.00`, and it breathes visibly. The layer's
  `colour` alpha is how you dim one: `#FFFFFF66` for a stalled seat, with no second art file.
- **The main menu's drifting smoke is `smoke_overlay_t0`, and it is undocumented** - absent
  from the shader table in `uicomponent.html`, so copy CA's values rather than deriving them.
  The main menu's idle state uses `8,10,0,0`, and its hover, selected and new states drop the
  first number to 4, 2 and 1. At 8 on a 790px panel it drew a dense orange mottle; the Great
  Guilds ships `2.00,10.00,0.00,0.00` with colour `#FF822E3C` (2026-09-30, seen in campaign at
  8). The main menu's mask `porthole_back.png` is opaque grey and would cover a panel's art;
  `ui/skins/default/panel_back_smoke.png` (flat black, alpha 102) is CA's panel-sized one. On an
  `<image>` the attribute is `shadertechnique_vars`; on a `<state>` it is `shadervars` and
  applies to every layer. Put the layer where it does not renumber a runtime-swapped index.
- **A nine-slice margin over half the component's short side is a silent mess.** The top and
  bottom slices overlap: a 40px-margin glow on a 61px list row painted the whole row and put a
  full-strength corner block at each end, and nothing warned. Give a short component its own
  narrower art, and check every layer's margin against the box it is drawn on.
- **CA's district rim has ROUNDED corners.** On a square card, the corners stay dark. The Iron
  Court draws its own `seat_rim.png`, 128px nine-slice with a 40px margin, in CA's measured red
  and alpha profile but with square corners.
- **A one-shot burst is a SpriteAnimation in its own `.twui.xml`, with no `paused` property.**
  That is the Hell-Forge's shape, and it plays once from creation. Create it into the host per
  claim, `MoveTo` its centre, and `Destroy` it from a `cm:callback`. The callback must
  **re-find everything by name**, since the panel may be closed by then. **Destroy the old burst
  before creating a new one**: a second click that finds the old burst and returns draws
  nothing.
- **`pulse_uicomponent(button, on, strength, false)` on a HUD button is visible**, but faint.
  Nothing stops it except the same call with `false`, so stop it explicitly when there is
  nothing left to show.
- **A flash that must outlive the click's own redraw is STATE, not paint.** In single player the
  panel redraws right after the answer, and a painted-only flash is wiped before it is seen.
  Keep it in a table, repaint it from the draw function, and clear the table from the callback.
- **`[[col:green]]...[[/col]]` inside `SetText` draws nothing itself.** Measure widths with the
  tags stripped, or a width check fails a line that fits.

## What you cannot do

- **Widen a panel title plate.** A renamed header clips silently at about 19 characters.
- **Two prices on one rites-panel row**, or colouring a two-resource cost:
  `can_afford_resource_cost` returns one boolean for the whole row.
- **Give a runtime component a CCO context** it did not inherit, except by `SetContextObject`
  with a CCO type you can name.
- **Call a CCO function with an argument**: `AgentSubtypeCap(key)` and friends null-deref the
  game.

`[[wh3-panel-title-plate-cannot-widen]]` `[[wh3-runtime-component-has-no-context]]`

## Build-time checks that earned their place

Each of these was added after the fault it catches shipped at least once. This is the list to
copy into the next UI generator:

| Check | Fault it caught |
|---|---|
| every GUID unique, and paired between the two sections | silent non-draw |
| every `imagepath` present in a shipped `ui*.pack` | blank white square |
| every `interactive` component has a `soundcategory` | a silent panel |
| `texthalign`/`textvalign` in the engine's vocabulary | labels left and high |
| `fontcat_name` in `EU.FONTCATS` | every label in a fallback font |
| header x == row column x + holder inset | headers not over their columns |
| no column's width reaches the next column's x | "TrendLast 12 turns" |
| a RUNTIME width override may only cover columns that view leaves empty | a description drawn underneath the widened column beside it |
| the last column leaves under 24px inside the row | 90px of dead space right of Sell |
| the panel background keeps two layers with non-zero margins | tiling seams |
| no `\|\|` in any **loc** value (literal attribute text only) | pipes drawn verbatim on screen |
| every tooltip's component is interactive | a correct tooltip nothing can reach |
| the panel's interactive flag follows its visibility | a dead zone on the map after close |
| on-disk TSV row counts match `build()` | a stale table nearly shipped a removed feature |
| every component in the XML is named by some layout table | a cell nothing ever places, hidden on every page, drawing nowhere |
| the XML's geometry constants equal the runtime's own copies | the fortieth bar walked off the end of the plot |
| a label is asserted on its TEXT, not on its visibility | a dead commodity's price scale beside "nothing chosen" |
| a scrolling list declares all five names AND all four callbacks | a list that draws, stacks, clips and never moves |
| a row inside a list has no child components | a cell left hanging mid-panel the moment the list scrolls |
| a clickable component has `interactive="true"` on a state | a click target that raises no event at all |
| a runtime image index still names the layer it was written for | a background that silently stops changing, or a scrim replaced by a picture |
| every runtime-swapped picture is on disk AND measured | a blank ground, or unplated text on a picture half again too bright |

The last three are 2026-09-09 and are worth a sentence each. **A component the layout tables do
not name cannot draw at all** once the hide pass walks their union: the fault flips from "draws
in the wrong place forever" to "never draws", which is quieter still. **A generator that lays a
chart out at build time and a runtime that re-positions every bar from its own copies of the
same constants share nothing but a comment**, and a pitch one pixel wider on one side is silent
in both directions. And **a drawn label is not a placed one**: the layout pass shows every cell
the current view names, so visibility proves the cell is there and says nothing about whether
anything wrote into it.

The override row is 2026-09-12 and is the runtime twin of the row above it. A list whose columns are shared by several views needs one of them wider for the view that draws a sentence, and `Resize` is the only way to get it - but **resizing a cell does not move the cells to its right**: their x is fixed in the `.twui.xml`, so a column two widened from 180 to 1102 at x=568 covers columns three and four whole. That is correct as long as the view writes into column two alone, and it is one line drawn on top of another the moment the same view puts text in a covered column - which is invisible to a static check, because the static widths are all still legal. The check has to run at DRAW time and compare the cells that actually carry text: The Iron Court's harness walks every tab and asserts that no two cells with text overlap in x.

Two lessons about the checks themselves, from the same day:

- **A check that reads its expectation from the code it is checking asserts only that the code
  equals itself.** A layout harness that asked the function under test both which components to
  create *and* which set to verify was blind by construction: delete a layout table and its
  cells were never created either, so nothing was left visible and the mutant walked. The
  harness now scans for the layout tables itself and reports what the function under test is
  missing.
- **A harness that stubs a setter away cannot tell "painted" from "left up".** Record what
  `SetImagePath` and `SetStateText` were handed and assert on that, not on `SetVisible`.

## Reading CA's names LIVE: the context viewer

CA ships a UI inspector and it is off by default: **Settings -> Modding -> Enable context
viewer**. It gives you a **Component Tree** (every component, searchable, with a Live Update
Tree toggle) and a **Context menu** showing the CCO context objects and their queries under the
cursor: `CcoCampaignRoot`, `FactionList (837)`, `SettlementList (753)` and so on, which is
where a `context_key` in a `.twui.xml` expression comes from.

**Turn it on before doing any HUD work.** Two rounds of this workspace's UI debugging were spent
reconstructing by hand what it shows at a glance: byte-scanning `ui3.pack` for component ids
and firing `wh3_eval` probes for positions.

### The names are exact, and several are plural

The first search that failed here was `resource_bar`. The component is **`resources_bar`**
(plural), and a near-miss returns nothing, which looks exactly like
"this component does not exist": the same indistinguishable-failure shape as a mistyped name
in a `find_uicomponent` probe. Confirmed live in the viewer, the chain is

```
root > hud_campaign > resources_bar_holder > resources_bar
```

with `resources_bar` as child **0** of the holder and 43 children of its own (`treasury_holder`,
`court_boon_holder`, and one holder per race mechanic). The detail pane names the parent for
you (`CcoComponent ParentContext` reads `16. resources_bar_holder`), so a component
found by search tells you its whole chain without walking the tree.

The tree also starts collapsed at `root`, so expand or use the search box rather than expecting
to see the HUD laid out.

### What it does NOT replace

It shows you names and context. It does **not** tell you that a component's box differs from its
art: `resources_bar_holder` looks like a perfectly good anchor in the tree and is a 792x67 box
around a 1019x60 child that overhangs it on both sides. **Names come from the viewer; geometry
still has to be measured at runtime** with `Position()` and `Dimensions()`. See "A component's
box is not its art" above.

Never read a HUD button's `GetTooltipText()` or `GetImagePath()`: both hard-crash. Position and
bounds are safe.

`[[wh3-panel-icons-derived-in-twui]]`

## Reading CA's names offline

- Textures and layout files: `tools/read_pack_index.py` lists every path in any `.pack`, and
  returns the bytes of uncompressed entries, with RPFM closed. `.twui.xml` is text, so a
  byte-grep reaches it; DB table contents it never reaches.
- Display names: `tools/read_vanilla_loc.py` parses CA's `text/db/*.loc`: zstd behind a `u32`
  prefix, then `\xff\xfeLOC`, a `u32` version, a `u32` count, then `u16` char count plus
  UTF-16LE for **both** key and value. That is how the Exchange shows "Salt" rather than
  `rom_lead`; the resource keys and their display names disagree in vanilla (`res_rom_lead` is
  Salt, `res_rom_glass` is Dwarf Beer, `res_rom_textiles` is Pottery).
- Icons: `resources_tables.icon_filepath`, read out of the same cache.

`[[wh3-byte-grep-reaches-text-not-db]]` `[[wh3-vanilla-loc-readable-offline]]`
