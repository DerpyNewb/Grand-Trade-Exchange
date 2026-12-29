"""Generate the Zharr Exchange's .twui.xml files.

    py tools/gen_exchange_ui.py            # writes them
    py tools/gen_exchange_ui.py --check    # build only, write nothing
    py tools/gen_exchange_ui.py --selftest

WHY GENERATED. A GUID that collides with another file, or one that appears in <components>
with no matching node in <hierarchy>, is a SILENT non-draw - no error, no log line, the widget
simply never appears. The sparkline alone is 12 bar components per row. Hand-writing that is
how you get a collision, so the GUIDs are assigned by a counter here and the selftest asserts
every one is unique and paired.

GUID RANGES, so nothing here can collide with what already ships:
    DE14xxxx  derpy_chd_rite_costs / _totals / _fire   (the commission panel widgets)
    DE15xxxx  RETIRED (was derpy_chd_ex_delta). Do not reuse.
    DE16xxxx  derpy_chd_exchange_panel                 <- this file
    DE17xxxx  derpy_chd_exchange_row                   <- this file
    DE18xxxx  derpy_chd_exchange_button                <- this file
    DE1Axxxx  derpy_chd_ex_list                        <- this file
    DE1Bxxxx  derpy_chd_ex_sp                          <- this file
    DE1Cxxxx  derpy_chd_exchange_panel_large           <- this file
    DE1Dxxxx  derpy_chd_exchange_row_large             <- this file
    DE1Exxxx  derpy_chd_exchange_card                  <- this file
    DE1Fxxxx  derpy_chd_exchange_card_large            <- this file
    DE20xxxx  derpy_chd_ex_head                        <- this file
    DE21xxxx  derpy_chd_ex_head_large                  <- this file
    GG21xxxx  derpy_gg_panel / _card / _row            (The Great Guilds,
                                                        owned by tools/gen_guilds_ui.py)
"""
import io
import re
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Modding Files", "pack", "ui", "campaign ui")

SPARK_BARS = 12       # sparkline width, in turns of history
SPARK_BAR_W, SPARK_PITCH, SPARK_H = 6, 8, 20      # EX.SPARK_BAR_W / _PITCH / _H
SPARK_W = SPARK_BARS * SPARK_PITCH
# THE DEEP CHART on the Trade tab's Chart page. All five must match the Lua's (EX.DEEP_BARS, EX.CHART_*):
# it reaches the bars by name and sizes them itself. check_chart_geometry pins them across the two files.
DEEP_BARS  = 40
CHART_PITCH = 14
CHART_BAR_W = 11
CHART_H     = 430
CHART_W     = 566
CHART_GUT   = 44      # the y labels' column, left of the plot
# THE SHORTEST BAR A LOW PRICE DRAWS, so the lowest step in the window is still visible. It is also
# why the LOW gridline is at CHART_H - 6: the bottom of the scale is the top of that stub.
CHART_FLOOR = 6
# THE TABS, in the order they run down the rail. selftest() asserts this is exactly EX.MODES from the
# Lua: a tab with no mode is a dead button, a mode with no tab is a view the player cannot reach.
TAB_MODES = ["trade", "stats", "offer", "houses", "deals", "log", "help"]
TAB_W, TAB_H = 214, 60
SUB_SLOTS = 3   # EX.SUB_SLOTS in the Lua; selftest() pins the two together
CHIPS = 4       # EX.CHIPS
INTRO_CARDS, INTRO_LINES = 9, 4     # EX.intro_lines' count, and the most lines a card's sentence takes
HEAD_COLS = 4   # EX.HEAD_COLS

ROW_W, ROW_H, CARD_H, HEAD_H = 870, 28, 56, 34
PANEL_W, PANEL_H = 1148, 736
PAGE_X = 242          # the page's left edge, beside the rail: EX.PAGE_X
PIP_W = 56            # three 18px pieces, EX.PIP_PITCH apart

GAME = r"F:\SteamLibrary\steamapps\common\Total War WARHAMMER III"

# HOVER. The state machine is NOT implicit: a <hover> state the engine has no <transitionmap> edge to
# reach is simply never entered, and that is a silent non-draw of the ordinary kind. See
# _state() for the index vocabulary, read out of CA's ui/templates/round_small_button.twui.xml.
# THE HUD OPENER: CA's own round HUD button chrome with our logo on top. button_round_medium_*
# is THE standard (555 uses of _active across ui3.pack, 0 for the parchment plate on any HUD
# button). The underlay goes down first (CA's base plate beneath every round button), then
# the frame, then the logo.
#
# MARGIN 0 ON BOTH, deliberately. A 9-slice margin on a ROUND texture stretches its middle and
# pins its corners, which turns a circle into a squarish blob.
OPENER_LAYERS = [
    {"path": "ui/skins/default/button_round_medium_underlay.png",
     "offset": (0, 0), "dw": 0, "dh": 0, "margin": 0, "dock": None},
    {"path": "ui/skins/default/button_round_medium_active.png",
     "offset": (0, 0), "dw": 0, "dh": 0, "margin": 0, "dock": None},
    {"path": "ui/skins/default/icon_trade.png",
     "offset": (10, 10), "dw": -20, "dh": -20, "margin": 0, "dock": "Center"},
]
# The underlay and the logo are unchanged; only the plate between them lights.
OPENER_HOVER = [
    {"path": "ui/skins/default/button_round_medium_underlay.png",
     "offset": (0, 0), "dw": 0, "dh": 0, "margin": 0, "dock": None},
    {"path": "ui/skins/default/button_round_medium_hover.png",
     "offset": (0, 0), "dw": 0, "dh": 0, "margin": 0, "dock": None},
    {"path": "ui/skins/default/icon_trade.png",
     "offset": (10, 10), "dw": -20, "dh": -20, "margin": 0, "dock": "Center"},
]
# A 1x1 white pixel, stretched and tinted. A small slice of decorative art reads as a faint dot at
# bar size, not a bar. Colours are #RRGGBBAA - alpha LAST.
BAR_BG = "ui/skins/default/1x1_blank_white.png"

# CA sound categories, counted out of ui3.pack so every one is real:
#   UI_GBL_HUD_Purchase                    generic buy
#   UI_GBL_TMP_Square_Large_Text_Button    a text button's click (39 uses)
#   UI_GBL_TMP_Round_Medium_Button         a 48px round HUD button (38 uses)
#   UI_GBL_TMP_Round_Small_Button          a small round button (232 uses)
# The panel has no open/close sound of its own - it is not an animated CA panel - so opening
# and closing are heard as the opener's and the close button's own clicks, which is what a
# player actually hears anyway.
SND_BUY = "UI_GBL_HUD_Purchase"
SND_SELL = "UI_GBL_TMP_Square_Large_Text_Button"
SND_OPEN = "UI_GBL_TMP_Round_Medium_Button"
SND_CLOSE = "UI_GBL_TMP_Round_Small_Button"
# Placeholder only. Lua rewrites this per row with the resource's own icon_filepath, read
# straight out of CA's resources_tables - see EX.INFO in zzz_derpy_chd_exchange.lua.
ICON_BG = "ui/campaign ui/effect_bundles/resource_gold.png"
# TOOLTIPS ARE LITERAL TEXT HERE, NOT A {{tr:}} LOC KEY, and the "||" is why.
#
# "Title||Body" is how CA splits a tooltip's title from its body, and a long tooltip without the
# split renders in a box that does not grow and clips on line two. Routing the same string
# through a loc key of our own prints the pipes VERBATIM on screen.
#
# The difference is the resolver. CA's `{{tr:X}}` is a TEXT REPLACEMENT lookup, not a plain
# translate - it resolves `ui_text_replacements_localised_text_X`, and whatever consumes that
# table is what applies the split. A bare loc key of our own reaches the tooltip by some other
# path that does no such processing, so the pipes survive to the screen.
#
# CA's own split is 1,076 literal values against 178 `{{tr:}}` ones, so literal text is both the
# majority route and the one with no indirection to get wrong. The cost is that these strings are
# not localisable; that is the trade, and it is why they live here rather than in the loc.
# THE LAST SENTENCE IS THE AI-TURN GATE EXPLAINING ITSELF. The gate greys the button between
# FactionTurnEnd and FactionTurnStart (EX.gate_button), and a greyed control with no reason
# reads as a bug. As a permanent line it needs no state to restore, and it teaches the rule
# BEFORE the player meets it rather than only once they are already blocked.
# check_ai_turn_gate() refuses to let the gate and this sentence part company.
# THE TITLE LINE IS RACE-NEUTRAL, and this string is only a FALLBACK. EX.button_tip()
# overwrites the whole tooltip at runtime with the player's own market name; what is left
# here is what shows if that setter never runs.
#
# THE BODY MUST MATCH EX.TIP_OPEN_BODY in zzz_derpy_chd_exchange.lua word for word -
# check_button_tip() in gen_zharr_exchange.py fails the build if the two drift.
TIP_OPEN = ("The Exchange||Buy and sell the world's trade goods at prices set by how "
            "scarce they are on the map, and by who controls them. Closed while the other "
            "powers take their turn.")
TIP_TAB = "Switch to this view."
TIP_CLOSE = "Close"
TIP_BUY = ("Buy a lot||Bought at the price shown. Buying repeatedly drives this commodity's "
           "price up.")
# The spread is not spelled out here: the Sell column shows the actual figure, and a
# tooltip repeating a number that is already on the row is one more place for it to go stale.
TIP_SELL = ("Sell a lot||Sold at the Sell price, which is under the Buy price. The exchange "
            "keeps the difference, so a round trip cannot mint gold.")

# THE ORDER TICKET'S OWN FOUR TOOLTIPS. Literal text for the same reason every tooltip above
# is: {{tr:}} prints the "||" title split as two literal pipes (see the block above TIP_OPEN).
TIP_ORD_SIDE = "Buy or sell||What this standing order does once its price is reached."
TIP_ORD_CMP = ("At or below / at or above||Whether the order fires once the price falls to "
               "this level, or once it rises to it.")
TIP_ORD_STEP = ("Adjust the price||Move the order's target price one step up or down. "
                "Prices here always move in fixed steps.")
TIP_ORD_PLACE = ("Place the order||Stands until the price crosses the level shown, then "
                  "fills automatically on a later turn.")
TIP_AMOUNT = ("Amount per click||How many lots a Buy or Sell moves, and the size a new "
              "standing order is placed at. Cycles 1, 5, 10, 25; the - and + beside it step "
              "one lot at a time. A lot is 10 of a commodity, 100 of Armaments or Raw "
              "Materials, 5 of a house share.")
TIP_AMOUNT_STEP = ("One lot at a time||The button between these cycles the round sizes. "
                   "Use these to reach the ones in between.")

# THE PANEL BACKGROUND IS TWO LAYERS WITH 9-SLICE MARGINS, copied from CA's own
# ui/templates/panel_frame.twui.xml. Do not simplify it back to one image.
#
# `margin` is the 9-slice inset: it tells the engine which border of the texture must NOT be
# stretched or repeated. With margin="0,0,0,0" a tiled texture repeats raw, and
# panel_back_tile.png's transparent edge then shows through as a grid of seams across the
# panel.
#
# CA's recipe at 418x530: border at full size margin 30, body inset 9,3 at margin 5, priority 60.
# Scaled to our size below.
PANEL_LAYERS = [
    {"path": "ui/skins/default/panel_back_tile.png",
     "offset": (0, 0), "dw": 0, "dh": 0, "margin": 5, "tile": True, "dock": None},
]
# ITS OWN COMPONENT, not the panel's second layer: the rail's smoke has to draw between the two.
BORDER_LAYERS = [
    {"path": "ui/skins/default/panel_back_border.png",
     "offset": (0, 0), "dw": 0, "dh": 0, "margin": 30, "tile": True, "dock": None},
]


class C(object):
    """One component. Children are nested in the hierarchy and flat in <components>."""

    def __init__(self, name, w, h, **kw):
        self.name, self.w, self.h, self.kw = name, w, h, kw
        self.kids = []
        self.gid = None
        self.sid = None

    def add(self, child):
        self.kids.append(child)
        return child

    def walk(self):
        yield self
        for k in self.kids:
            for d in k.walk():
                yield d


def assign(root, prefix):
    """Two GUIDs per component - the component and its standard state - from one counter."""
    n = [0]

    def guid():
        n[0] += 1
        return "%s%04X-D000-4000-B%015X" % (prefix, n[0], n[0])

    for c in root.walk():
        c.gid = guid()
        c.sid = guid()
        # A THIRD GUID PER COMPONENT, always minted even where no hover is authored. Handing
        # them out unconditionally keeps the counter - and therefore every GUID in the file -
        # independent of which components happen to carry a hover this build, so adding one
        # later does not renumber the rest.
        c.hid = guid()
    return root


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def hierarchy(c, depth=2):
    tab = "\t" * depth
    if not c.kids:
        return '%s<%s this="%s"/>\n' % (tab, c.name, c.gid)
    out = '%s<%s this="%s">\n' % (tab, c.name, c.gid)
    for k in c.kids:
        out += hierarchy(k, depth + 1)
    out += "%s</%s>\n" % (tab, c.name)
    return out


def _spec(kw, key):
    """The image layer list for one state. `image` is shorthand for a single standard layer."""
    if kw.get(key):
        return list(kw[key])
    if key == "layers" and kw.get("image"):
        return [{"path": kw["image"], "offset": (0, 0), "dw": 0, "dh": 0,
                 "margin": kw.get("imagemargin", 0), "colour": kw.get("colour_img"),
                 "tile": kw.get("tile", False), "dock": None}]
    return []


def _state(c, name, sguid, entries, target):
    """One <state> block. `entries` are (componentimage guid, metrics guid, layer) tuples.

    `target` is the state GUID this one transitions to, or None for a component with only the
    one state.

    THE TRANSITION MAP IS WHAT MAKES HOVER WORK, and authoring the extra state without it is
    the silent failure here - the state exists, the engine has no edge to reach it by, and the
    button simply never lights. The index vocabulary is read out of CA's own
    ui/templates/round_small_button.twui.xml, whose active state carries an index-less
    transition to hover and whose hover state carries index="1" back to active:
        (omitted) = 0  mouse enters
        1              mouse leaves
        2              mouse down
    Only 0 and 1 are used here. A press state would need 2 and its own texture, and the button
    already has a click sound, so it buys nothing.
    """
    kw = c.kw
    st = ['this="%s"' % sguid, 'name="%s"' % name,
          'width="%d"' % c.w, 'height="%d"' % c.h]
    if kw.get("interactive"):
        st.append('interactive="true"')
    # NO dockpoint / dock_offset. The engine ignores both on these runtime-created
    # components: every child renders at its parent's origin, stacked, so only the
    # last-drawn one is visible. uicomponent:MoveTo works, so EX.layout() in
    # zzz_derpy_chd_exchange.lua positions every component explicitly. The same is true of
    # SetDockOffset at runtime.
    st.append('uniqueguid="%s"' % sguid)
    out = "\t\t\t\t<%s\n\t\t\t\t\t%s>\n" % (name, "\n\t\t\t\t\t".join(st))

    if entries:
        out += "\t\t\t\t\t<imagemetrics>\n"
        for cig, mg, lay in entries:
            ox, oy = lay.get("offset", (0, 0))
            dock = lay.get("dock", "Center")
            out += ('\t\t\t\t\t\t<image\n\t\t\t\t\t\t\tthis="%s"\n'
                    '\t\t\t\t\t\t\tuniqueguid="%s"\n\t\t\t\t\t\t\tcomponentimage="%s"\n'
                    '\t\t\t\t\t\t\toffset="%.2f,%.2f"\n\t\t\t\t\t\t\twidth="%d"\n'
                    '\t\t\t\t\t\t\theight="%d"\n'
                    % (mg, mg, cig, ox, oy,
                       c.w + lay.get("dw", 0), c.h + lay.get("dh", 0)))
            if lay.get("tile"):
                out += '\t\t\t\t\t\t\ttile="true"\n'
            # MIRRORS THE GLYPH HORIZONTALLY. x_flipped, NOT flipped: the shorter name
            # is not an attribute the engine knows, and an unknown attribute is ignored
            # in silence. The name is copied out of CA's own
            # ui/templates/cycle_button_arrow_next.twui.xml, where it is the ONLY
            # difference from the previous button.
            if lay.get("flip"):
                out += '\t\t\t\t\t\t\tx_flipped="true"\n'
            if dock:
                out += '\t\t\t\t\t\t\tdockpoint="%s"\n' % dock
            if lay.get("colour"):
                out += '\t\t\t\t\t\t\tcolour="%s"\n' % lay["colour"]
            m = float(lay.get("margin", 0))
            out += '\t\t\t\t\t\t\tmargin="%.2f,%.2f,%.2f,%.2f"/>\n' % (m, m, m, m)
        out += "\t\t\t\t\t</imagemetrics>\n"

    if target:
        # index is OMITTED on the enter edge and 1 on the leave edge - CA's own shape.
        idx = "" if name == "standard" else '\n\t\t\t\t\t\t\tindex="1"'
        out += ('\t\t\t\t\t<transitionmap>\n\t\t\t\t\t\t<transition%s\n'
                '\t\t\t\t\t\t\ttransition_m_target_state="%s"/>\n'
                '\t\t\t\t\t</transitionmap>\n' % (idx, target))

    if kw.get("text"):
        # EMITTED ON EVERY STATE, not just standard. A state with no component_text draws its
        # label in the engine's default font, so a hover state missing this block changes the
        # typeface the instant the mouse arrives.
        #
        # The STRING is a separate problem and it is solved in Lua: SetStateText writes to the
        # CURRENT state only, so a dynamic label ("Buy 10") set once would leave the hover state
        # blank. EX.set_state_text walks the states and writes each. See its comment.
        out += ('\t\t\t\t\t<component_text\n'
                # texthalign is HORIZONTAL, textvalign is VERTICAL - counted in ui3.pack:
                # textvalign is Center 8734 / Bottom 219, texthalign is Center 3981 /
                # Right 631. British "Centre" is not a value the engine accepts; an unknown
                # value is ignored in silence and the label sits left and high.
                '\t\t\t\t\t\ttexthalign="%s"\n\t\t\t\t\t\ttextvalign="%s"\n'
                '\t\t\t\t\t\ttextxoffset="%s"\n\t\t\t\t\t\ttextyoffset="%s"\n'
                '\t\t\t\t\t\ttexthbehaviour="Never split"\n'
                '\t\t\t\t\t\tfont_m_size="%d"\n\t\t\t\t\t\tfont_m_colour="%s"\n'
                '\t\t\t\t\t\tfont_m_leading="3"\n\t\t\t\t\t\tfontcat_name="%s"/>\n'
                % (kw.get("align", "Left"), kw.get("valign", "Center"),
                   kw.get("tx", "4.00,0.00"),
                   # NO TOP PADDING BY DEFAULT. textyoffset is (top, bottom) padding and the
                   # engine draws a line at the box's FREE height: the old "8.00,0.00" default
                   # left the Trade numbers and both footers at well under the body size they
                   # name, beside names and buttons that set 0 (author's screenshot,
                   # 2026-10-11: "the text and numbers inside the table ... remain way too
                   # small" at Large).
                   kw.get("ty", "0.00,0.00"), kw.get("size", 12),
                   kw.get("colour", "#FFF8D7FF"),
                   # NAMED by large(); the normal files still build it from the size.
                   kw.get("fontcat", "body_%d" % kw.get("size", 12))))

    out += "\t\t\t\t</%s>\n" % name
    return out


def component(c):
    kw = c.kw
    attrs = ['this="%s"' % c.gid, 'id="%s"' % c.name, 'tooltipslocalised="true"']
    if kw.get("tooltip"):
        # literal, not {{tr:}} - see the TIP_* block for the measurement behind that
        attrs.append('componentleveltooltip="%s"' % _esc(kw["tooltip"]))
    if kw.get("priority"):
        attrs.append('priority="%d"' % kw["priority"])
    # UI sound. This is a component ATTRIBUTE (it sits beside priority in CA's own templates),
    # not a script call - common.trigger_soundevent takes a sound EVENT, and CA's UI clicks are
    # driven by these CATEGORIES instead. Names harvested from ui3.pack; an invented one is
    # silent with no error, so only use categories that actually appear there.
    if kw.get("sound"):
        attrs.append('soundcategory="%s"' % kw["sound"])
    attrs += ['uniqueguid="%s"' % c.gid,
              'currentstate="%s"' % c.sid, 'defaultstate="%s"' % c.sid]
    out = "\t\t<%s\n\t\t\t%s>\n" % (c.name, "\n\t\t\t".join(attrs))

    # ONE component_image PER LAYER OF EVERY STATE, concatenated. <componentimages> is a
    # COMPONENT-level list and each state's <imagemetrics> picks the entries it draws by GUID -
    # CA's round_small_button carries seven images and each of its eleven states references a
    # different handful. A texture used by both states therefore appears twice here, which is
    # harmless and keeps the index arithmetic below trivial.
    std_spec = _spec(kw, "layers")
    hov_spec = _spec(kw, "hover")
    layers = []
    for i, lay in enumerate(std_spec + hov_spec):
        # Two fresh guid slots per layer, well inside the -D0xx- space at these layer counts.
        layers.append((c.gid.replace("-D000-", "-D%03d-" % (i * 2 + 1)),
                       c.gid.replace("-D000-", "-D%03d-" % (i * 2 + 2)), lay))
    if layers:
        out += "\t\t\t<componentimages>\n"
        for cig, _mg, lay in layers:
            out += ('\t\t\t\t<component_image\n\t\t\t\t\tthis="%s"\n'
                    '\t\t\t\t\tuniqueguid="%s"\n\t\t\t\t\timagepath="%s"/>\n'
                    % (cig, cig, _esc(lay["path"])))
        out += "\t\t\t</componentimages>\n"

    # THE STATE LIST. One state where no hover is authored - which is every text cell, the
    # sparkline bars and the panel itself - and two where one is, wired to each other by the
    # transition map inside _state().
    out += "\t\t\t<states>\n"
    if hov_spec:
        out += _state(c, "standard", c.sid, layers[:len(std_spec)], c.hid)
        out += _state(c, "hover", c.hid, layers[len(std_spec):], c.sid)
    else:
        out += _state(c, "standard", c.sid, layers, None)
    out += "\t\t\t</states>\n\t\t</%s>\n" % c.name
    return out


def layout(root, comment):
    out = '<?xml version="1.0"?>\n<layout\n\tversion="142"\n\tcomment="%s"\n' % _esc(comment)
    out += '\tprecache_condition="">\n\t<hierarchy>\n'
    out += hierarchy(root)
    out += "\t</hierarchy>\n\t<components>\n"
    for c in root.walk():
        out += component(c)
    out += "\t</components>\n</layout>\n"
    return out


# THE LOOK: a rail of tabs down the left and one page beside it (docs/ZHARR_EXCHANGE.md section 12). Every colour is
# here, every texture is CA's and every font is one of CA's categories.
WHITE = BAR_BG
_TOGGLE = "ui/skins/default/button_square_togle_%s.png"          # CA's own spelling
_SELECT = "ui/skins/default/selectable_non_button_%s.png"
CREAM, GOOD, BAD = "#B8AE98E6", "#7DC846FF", "#C8281EFF"
BAR_FADED, TRACK = "#B8AE9869", "#FFFFFF20"
BAND, HAIRLINE, RULE, HEAD_RULE = "#FFFFFF0A", "#FFFFFF12", "#FFFFFF1C", "#FFFFFF3C"
STRONG, TITLE_FONT = "header_16_bold", "header_24_bold"


def _flat(path, colour=None, margin=0, offset=(0, 0), dw=0, dh=0):
    return {"path": path, "colour": colour, "margin": margin, "offset": offset, "dw": dw, "dh": dh, "dock": None}


def _plate(state):
    return [_flat(_TOGGLE % state, margin=8)]


CARD = [_flat("ui/skins/default/panel_back_tile_stone.png", margin=5),
        _flat("ui/skins/default/panel_back_inner_frame.png", margin=12)]
FIELD = [_flat(WHITE, colour="#0000006E")]                        # a dark field a number sits in


def _picture(icon, art, paint, across, size, middle):
    """An `art`-pixel picture whose `paint` box is drawn `across` pixels wide, centred on `middle` of a `size` box."""
    x0, y0, x1, y1 = paint
    k = across / float(max(x1 - x0, y1 - y0))
    side = int(round(art * k))
    at = (int(round(middle[0] - (x0 + x1) * k / 2)), int(round(middle[1] - (y0 + y1) * k / 2)))
    return _flat("ui/skins/default/%s.png" % icon, offset=at, dw=side - size[0], dh=side - size[1])


def cell(name, w, h=20, tx="0.00,0.00", **kw):
    return C(name, w, h, text=True, tx=tx, ty="0.00,0.00", **kw)


def strong(name, w, h=24, **kw):
    return cell(name, w, h, size=16, fontcat=STRONG, **kw)


def button(name, w, h, tip, sound=SND_CLOSE):
    return cell(name, w, h, interactive=True, layers=_plate("active"), hover=_plate("hover"), sound=sound,
                align="Center", tooltip=tip)


def fill(name, w, h, colour):
    return C(name, w, h, image=WHITE, colour_img=colour)


# EACH TAB'S PICTURE: CA's icon, its side, and the box its paint fills, because their margins differ and each is sized
# and centred by its paint. The question mark is narrow, so it is drawn smaller.
TAB_ICON = {"trade": ("icon_trade", 26, (1, 1, 25, 25), 32), "stats": ("icon_province_view", 55, (12, 16, 44, 43), 32),
            "offer": ("icon_minor_rituals", 63, (15, 9, 51, 55), 32),
            "houses": ("icon_income_large", 54, (6, 5, 48, 50), 32),
            "deals": ("icon_diplomacy", 55, (11, 11, 45, 45), 32), "log": ("icon_factions", 63, (14, 14, 51, 52), 32),
            "help": ("icon_question_mark", 38, (15, 11, 26, 30), 24)}
TAB_ICON_X, TAB_LABEL_X = 35, 68


def _tab(mode):
    icon, art, paint, across = TAB_ICON[mode]
    pic = _picture(icon, art, paint, across, (TAB_W, TAB_H), (TAB_ICON_X, TAB_H / 2.0))
    return strong("derpy_chd_ex_tab_" + mode, TAB_W, TAB_H, interactive=True, sound=SND_CLOSE, tooltip=TIP_TAB,
                  layers=[_flat(WHITE, colour="#00000033"), pic],
                  hover=[_flat(_SELECT % "hover_gradient", colour="#FFFFFF60"), pic], tx="%.2f,0.00" % TAB_LABEL_X)


# THE SEVEN COLUMN HEADERS PLUS THE RENT'S. Each is aligned like the cell under it (selftest pins the pair), and every
# width is a placeholder: the Lua's layout tables size them per view.
HEADERS = (("hdr_name", "Left"), ("hdr_supply", "Right"), ("hdr_trend", "Left"), ("hdr_spark", "Left"),
           ("hdr_price", "Right"), ("hdr_sell", "Right"), ("hdr_hold", "Right"), ("hdr_rent", "Right"))


def build_panel():
    """The rail, the page's furniture, and every part any page places. Drawn in this order, so a part's plate comes
    before what sits on it. Every x and y is the Lua's (EX.PANEL_LAYOUT_*): the engine ignores a runtime component's."""
    root = C("root", PANEL_W, PANEL_H)
    p = root.add(C("derpy_chd_exchange_panel", PANEL_W, PANEL_H, layers=PANEL_LAYERS, priority=60))
    # The rail's red smoke, then the frame over it: as a layer of the panel itself the smoke could not keep its own
    # width when the panel grows.
    p.add(C("rail_smoke", 220, PANEL_H - 4, image="ui/skins/default/panel_back_tile_smoke.png"))
    p.add(C("panel_border", PANEL_W, PANEL_H, layers=BORDER_LAYERS))
    p.add(C("rail_crest", 46, 46, image=ICON_BG))
    p.add(strong("rail_name1", 144, 22))
    p.add(strong("rail_name2", 144, 22))
    p.add(C("rail_head", 202, 2, image="ui/skins/default/separator_line.png"))
    p.add(fill("rail_foot", 202, 1, RULE))
    p.add(fill("rail_rule", 1, PANEL_H - 12, "#8A4A2CFF"))
    # The strip that lights the open tab, under the tabs: their own art is a dark wash and a picture.
    p.add(C("tab_lit", TAB_W, TAB_H, layers=[_flat(_SELECT % "tile_bg"),
                                             _flat(_SELECT % "hover_gradient", colour="#FFFFFFB8")]))
    for mode in TAB_MODES:
        p.add(_tab(mode))
    # What waits behind a tab: a tithe due, the deals on the table.
    p.add(cell("badge_offer", 48, 28, layers=_plate("active"), align="Center"))
    p.add(cell("badge_deals", 34, 28, layers=_plate("active"), align="Center"))

    p.add(cell("title_text", 826, 38, size=24, fontcat=TITLE_FONT))
    p.add(cell("sub_title", 826, 22))
    p.add(fill("title_rule", 888, 2, RULE))
    cross = _picture("icon_cross_small", 38, (11, 12, 28, 29), 18, (36, 36), (18, 18))
    p.add(C("close_button", 36, 36, interactive=True, layers=_plate("active") + [cross],
            hover=_plate("hover") + [cross], sound=SND_CLOSE, tooltip=TIP_CLOSE))
    # A PAGE'S SECTIONS, three slots the Lua labels per view, and the plate that covers the open one.
    for i in range(1, SUB_SLOTS + 1):
        p.add(button("derpy_chd_ex_sub_%d" % i, 100, 34, TIP_TAB))
    p.add(cell("sub_on", 100, 34, layers=_plate("selected"), align="Center"))

    # FOUR FIGURES ABOVE A LIST, or under the chart (no pictures there).
    for i in range(1, CHIPS + 1):
        p.add(C("chip_%d" % i, 215, 52, layers=CARD))
        p.add(C("chip_%d_icon" % i, 26, 26, image=ICON_BG))
        p.add(cell("chip_%d_head" % i, 159, 20))
        p.add(strong("chip_%d_val" % i, 159, 24))

    for hid, align in HEADERS:
        p.add(cell(hid, 90, 22, align=align))
    p.add(fill("head_rule", ROW_W, 1, HEAD_RULE))
    p.add(button("btn_amt_down", 30, 28, TIP_AMOUNT_STEP))
    p.add(button("btn_amount", 138, 28, TIP_AMOUNT))
    p.add(button("btn_amt_up", 30, 28, TIP_AMOUNT_STEP))

    # THE TITHE, above the altar's list while one is due.
    p.add(C("tithe_card", 888, 64, layers=CARD))
    p.add(C("tithe_icon", 40, 40, image=ICON_BG))
    p.add(strong("tithe_head", 640, 26))
    p.add(cell("tithe_line", 650, 22))
    p.add(button("btn_tithe", 142, 36, "Pay the tithe out of your holdings."))

    p.add(C("rows_holder", ROW_W, 504))
    p.add(cell("empty_text", ROW_W - 20, 24))

    # THE CHART: gridlines first, so the bars paint over them; then forty bars, the newest one bright.
    for name in ("chart_grid_hi", "chart_grid_mid", "chart_grid_lo"):
        p.add(fill(name, CHART_W, 1, "#FFFFFF1A"))
    chart = p.add(C("chart", CHART_W, CHART_H))
    for i in range(DEEP_BARS):
        chart.add(fill("cbar_%02d" % i, CHART_BAR_W, CHART_H, CREAM if i == DEEP_BARS - 1 else "#B8AE9878"))
    p.add(fill("chart_base", CHART_W, 1, HEAD_RULE))
    for name in ("chart_y_hi", "chart_y_mid", "chart_y_lo"):
        p.add(cell(name, CHART_GUT, 22, align="Right"))
    for name, align in (("chart_x_left", "Left"), ("chart_x_mid", "Center"), ("chart_x_right", "Right")):
        p.add(cell(name, 120, 22, align=align))
    p.add(cell("chart_note", CHART_W, 22))

    # THE STANDING ORDER, one card beside the plot. It acts on the good the chart shows. Each choice of two is two
    # buttons and a plate that covers the chosen one.
    p.add(C("ord_card", 248, 482, layers=CARD))
    p.add(C("chart_icon", 34, 34, image=ICON_BG))
    p.add(strong("ord_title", 172, 20))
    p.add(cell("ord_sub", 178, 20))
    p.add(fill("ord_line1", 220, 1, RULE))
    for name in ("ord_lab_side", "ord_lab_cmp", "ord_lab_price", "ord_lab_qty"):
        p.add(cell(name, 216, 20))
    p.add(button("ord_buy", 106, 32, TIP_ORD_SIDE))
    p.add(button("ord_sell", 106, 32, TIP_ORD_SIDE))
    p.add(button("ord_le", 106, 32, TIP_ORD_CMP))
    p.add(button("ord_ge", 106, 32, TIP_ORD_CMP))
    p.add(cell("ord_side_on", 106, 32, layers=_plate("selected"), align="Center"))
    p.add(cell("ord_cmp_on", 106, 32, layers=_plate("selected"), align="Center"))
    p.add(button("ord_down", 36, 32, TIP_ORD_STEP))
    p.add(strong("ord_price", 136, 32, layers=FIELD, align="Center"))
    p.add(button("ord_up", 36, 32, TIP_ORD_STEP))
    p.add(button("ord_qty_down", 36, 32, TIP_AMOUNT_STEP))
    p.add(strong("ord_qty", 136, 32, interactive=True, layers=FIELD, hover=[_flat(WHITE, colour="#FFFFFF22")],
                 sound=SND_CLOSE, align="Center", tooltip=TIP_AMOUNT))
    p.add(button("ord_qty_up", 36, 32, TIP_AMOUNT_STEP))
    p.add(fill("ord_line2", 220, 1, RULE))
    p.add(cell("ord_cost", 216, 22))
    p.add(cell("ord_standing", 216, 20))
    p.add(cell("ord_standing2", 216, 20))
    p.add(button("ord_place", 216, 40, TIP_ORD_PLACE))

    # THE WELCOME: who you are to this market, then a card a concept. No line of twui wraps, so a card's sentence is
    # as many cells as it needs lines and the Lua splits it (EX.wrap).
    for i in range(1, INTRO_CARDS + 1):
        first = i == 1
        p.add(C("intro_%d" % i, 888 if first else 439, 62 if first else 116, layers=CARD))
        side = 40 if first else 36
        p.add(C("intro_%d_icon" % i, side, side, image=ICON_BG))
        if not first:
            p.add(strong("intro_%d_head" % i, 358, 26))
        for j in range(1, (2 if first else INTRO_LINES) + 1):
            p.add(cell("intro_%d_l%d" % (i, j), 808 if first else 358, 21))

    # THE FOOT, one line: what the page has to say on the left, and a hint on the right when there is room for it.
    p.add(C("foot_rule", 888, 4, image="ui/skins/default/panel_back_divider.png"))
    p.add(cell("footer_text", 884, 22))
    p.add(cell("footer_text2", 884, 22, align="Right"))
    return assign(root, "DE16")


def build_row():
    """A one-line row: the goods lists, the houses, a fund's members, the log and the guide."""
    root = C("root", ROW_W, ROW_H)
    r = root.add(C("derpy_chd_exchange_row", ROW_W, ROW_H))
    r.add(fill("band", ROW_W, ROW_H, BAND))
    r.add(fill("divider", ROW_W, 1, HAIRLINE))
    r.add(C("icon", 24, 24, image=ICON_BG))
    r.add(C("crest", 24, 24, image=ICON_BG))
    r.add(cell("row_name", 150))
    r.add(cell("row_supply", 56, align="Right"))
    r.add(cell("row_trend", 24))
    # Up and down are one cell with two pictures; the Lua picks.
    r.add(C("row_arrow", 16, 18, image="ui/skins/default/arrow_increase_1.png"))
    spark = r.add(C("spark", SPARK_W, SPARK_H))
    for i in range(SPARK_BARS):
        spark.add(fill("bar_%02d" % i, SPARK_BAR_W, SPARK_H, CREAM if i == SPARK_BARS - 1 else BAR_FADED))
    r.add(cell("row_price", 84, align="Right"))
    r.add(cell("row_sell", 84, align="Right"))
    r.add(cell("row_hold", 52, align="Right"))
    r.add(cell("row_rent", 50, align="Right"))
    # THE STOCKPILE BONUS under a holding: a piece a level. bar_g is the levels reached, bar_a the next one filling.
    # The Ownership page and a fund's members use the same two and bar_r for a share, on bar_bg.
    r.add(C("pips", PIP_W, 3, layers=[_flat(WHITE, colour=TRACK, offset=(i * 19, 0), dw=18 - PIP_W) for i in range(3)]))
    r.add(fill("bar_bg", 100, 3, TRACK))
    r.add(fill("bar_a", 100, 3, CREAM))
    r.add(fill("bar_g", 100, 3, GOOD))
    r.add(fill("bar_r", 100, 3, BAD))
    r.add(button("btn_buy", 99, 28, TIP_BUY, SND_BUY))
    r.add(button("btn_sell", 99, 28, TIP_SELL, SND_SELL))
    return assign(root, "DE17")


def build_card():
    """A two-line row: an offer, a contract, a bond, a standing order or a fund. Its cells keep the row's names, so
    one draw serves both files; lab_* are the column headings, written on the card."""
    root = C("root", ROW_W, CARD_H)
    r = root.add(C("derpy_chd_exchange_card", ROW_W, CARD_H))
    r.add(fill("band", ROW_W, CARD_H, BAND))
    r.add(fill("divider", ROW_W, 1, HAIRLINE))
    r.add(C("icon", 36, 36, image=ICON_BG))
    r.add(strong("row_name", 316, 24))
    r.add(cell("row_trend", 316, 20))
    for lab, val in (("lab_price", "row_price"), ("lab_sell", "row_sell"), ("lab_hold", "row_hold")):
        r.add(cell(lab, 90, 20, align="Right"))
        r.add(cell(val, 90, 24, size=16, align="Right"))
    r.add(button("btn_buy", 118, 34, TIP_BUY, SND_BUY))
    r.add(button("btn_sell", 99, 34, TIP_SELL, SND_SELL))
    return assign(root, "DE1E")


def build_head():
    """A heading between two parts of a list: a turn of the log, "Yours", a fund's members and their columns."""
    root = C("root", ROW_W, HEAD_H)
    r = root.add(C("derpy_chd_ex_head", ROW_W, HEAD_H))
    r.add(C("hd_band", ROW_W, 26, layers=[_flat(_SELECT % "hover_gradient", colour="#80808090")]))
    r.add(fill("hd_rule", ROW_W, 1, HEAD_RULE))
    r.add(cell("hd_text", 320, 22))
    for i in range(1, HEAD_COLS + 1):
        r.add(cell("hd_c%d" % i, 130, 22, align="Right"))
    return assign(root, "DE20")


def build_button():
    root = C("root", 48, 48)
    root.add(C("derpy_chd_exchange_button", 48, 48, interactive=True, sound=SND_OPEN,
               layers=OPENER_LAYERS, hover=OPENER_HOVER, tooltip=TIP_OPEN))
    return assign(root, "DE18")


# THE SCROLLING LIST (docs/superpowers/specs/2026-10-01-zharr-exchange-scroll-lists-
# design.md). Emitted with the Great Guilds' emitter exactly as gen_ic_ui.gm_list_xml() emits
# the Iron Court's: this module's emitter has no clipchildren, layout engine, slider properties
# or moveable. The sizes are placeholders - the Lua MoveTo's and resizes every part.
LIST_ROWS, HANDLE_H = 18, 40


def build_list():
    import gen_guilds_ui as GG
    GE = GG.EU
    h = LIST_ROWS * 28
    root = GE.C("root", ROW_W, h)
    lst = root.add(GE.C("listview", ROW_W, h, interactive=True, callbacks=["Listview"]))
    clip = lst.add(GE.C("list_clip", ROW_W, h, clipchildren=True, relativeresize=True,
                        interactive=True))
    clip.add(GE.C("list_box", ROW_W, 1, interactive=True, callbacks=["List"],
                  docking="Top Left",
                  layoutengine={"type": "List", "sizetocontent": True,
                                "margins": "0.00,0.00", "columns": [ROW_W]}))
    # CA's event message slider, end caps and arrows included (GG.ca_vslider). EX.ensure_list
    # MoveTo's it into the right-hand gutter and places the four end parts from GG.CA_SLIDER.
    lst.add(GG.ca_vslider(h - 2 * GG.CA_SLIDER["cap"], HANDLE_H))
    GE.assign(root, "DE1A")
    return GE.layout(root, "derpy: the Zharr Exchange's scrolling list. Created at runtime; "
                     "rows_holder is adopted into list_clip. Generated by "
                     "tools/gen_exchange_ui.py; do not hand-edit.")


def build_sp():
    """ONE EMPTY ROW: no image, no text, no children, not interactive - it gives the list its
    length and is what the engine scrolls. The real rows are drawn over it."""
    root = C("root", ROW_W, 28)
    root.add(C("derpy_chd_ex_sp", ROW_W, 28))
    return assign(root, "DE1B")


# THE LARGE SIZE. No runtime call changes a text size (it is the fontcat_name, a fixed CA
# list), so MCT's "Large" is a second panel and row file, every size scaled by
# LARGE_N/LARGE_D, that EX.build_panel creates instead. Must match EX.SIZES.large in the Lua;
# check_mct pins the two. The list and its spacer are sized by the Lua alone, so they need no
# copy.
#
# 9-SLICE MARGINS ARE NOT SCALED: they are texture pixels, and a bigger one slices the art in
# the wrong place.
LARGE_N, LARGE_D, LARGE_SUFFIX = 4, 3, "_large"
# fontcat -> (font_m_size, fontcat_name), every name from CA's list. 4/3 is body_12 -> body_16,
# the one step the list offers. ONE BODY SIZE AT LARGE (author, 2026-10-11: "make all the text
# the same font size"): a card's figures are body_16 at both sizes, and the page's title is
# already CA's largest header.
LARGE_FONT = {"body_12": (16, "body_16"), "body_16": (16, "body_16"),
              "header_16_bold": (20, "header_20_bold"), "header_24_bold": (24, "header_24_bold")}


def zl(v):
    """One length at the large size: the same rounding as EX.z in the Lua."""
    return (v * LARGE_N + LARGE_D // 2) // LARGE_D


def _zpair(s):
    return ",".join("%.2f" % (float(v) * LARGE_N / LARGE_D) for v in s.split(","))


def large(root, prefix):
    """The same tree at the large size, with GUIDs of its own."""
    for c in root.walk():
        c.w, c.h = zl(c.w), zl(c.h)
        kw = c.kw
        for key in ("layers", "hover"):
            if kw.get(key):
                kw[key] = [dict(lay, offset=tuple(v * LARGE_N / LARGE_D
                                                  for v in lay.get("offset", (0, 0))),
                                dw=zl(lay.get("dw", 0)), dh=zl(lay.get("dh", 0)))
                           for lay in kw[key]]
        if kw.get("text"):
            kw["tx"] = _zpair(kw.get("tx", "4.00,0.00"))
            kw["ty"] = _zpair(kw.get("ty", "0.00,0.00"))
            kw["size"], kw["fontcat"] = LARGE_FONT[kw.get("fontcat", "body_%d" % kw.get("size", 12))]
    return assign(root, prefix)


FILES = [
    ("derpy_chd_exchange_panel.twui.xml", build_panel,
     "derpy: the Zharr Exchange panel. Created at runtime into the campaign UI root by "
     "script/campaign/mod/zzz_derpy_chd_exchange.lua - no CA file is overridden. The 40 trade "
     "ritual cards are HIDDEN from CA's rites panel with SetVisible(false) so they stop "
     "crowding the Hell-Forge commissions - cm:lock_ritual does not remove them - and the "
     "trade runs here as cm:treasury_mod plus cm:faction_add_pooled_resource, because "
     "cm:perform_ritual never charges the treasury. Generated by tools/gen_exchange_ui.py; "
     "do not hand-edit."),
    ("derpy_chd_exchange_row.twui.xml", build_row,
     "derpy: one commodity row of the Zharr Exchange. Lua creates one per instrument into the "
     "panel's rows_holder. The bar_NN components are the sparkline - Lua sets each one's height "
     "with SetCanResizeHeight/Resize and stands them on the strip's foot. "
     "Generated by tools/gen_exchange_ui.py; do not hand-edit."),
    ("derpy_chd_exchange_card.twui.xml", build_card,
     "derpy: a two-line row of the Zharr Exchange (an offer, a contract, a bond, a standing order, a fund). "
     "Generated by tools/gen_exchange_ui.py; do not hand-edit."),
    ("derpy_chd_ex_head.twui.xml", build_head,
     "derpy: a heading inside one of the Zharr Exchange's lists. Generated by tools/gen_exchange_ui.py; do not "
     "hand-edit."),
    ("derpy_chd_exchange_button.twui.xml", build_button,
     "derpy: the campaign-bar button that opens the Zharr Exchange. Created at runtime next to "
     "CA's button_rituals. Generated by tools/gen_exchange_ui.py; do not hand-edit."),
    ("derpy_chd_ex_list.twui.xml", build_list, None),
    ("derpy_chd_ex_sp.twui.xml", build_sp,
     "derpy: one empty row of the Zharr Exchange's scrolling list. Generated by "
     "tools/gen_exchange_ui.py; do not hand-edit."),
    ("derpy_chd_exchange_panel_large.twui.xml", lambda: large(build_panel(), "DE1C"),
     "derpy: the Zharr Exchange panel at MCT's Large size, 4/3 of derpy_chd_exchange_panel. "
     "Generated by tools/gen_exchange_ui.py; do not hand-edit."),
    ("derpy_chd_exchange_row_large.twui.xml", lambda: large(build_row(), "DE1D"),
     "derpy: one Zharr Exchange row at MCT's Large size, 4/3 of derpy_chd_exchange_row. "
     "Generated by tools/gen_exchange_ui.py; do not hand-edit."),
    ("derpy_chd_exchange_card_large.twui.xml", lambda: large(build_card(), "DE1F"),
     "derpy: one two-line Zharr Exchange row at MCT's Large size, 4/3 of derpy_chd_exchange_card. "
     "Generated by tools/gen_exchange_ui.py; do not hand-edit."),
    ("derpy_chd_ex_head_large.twui.xml", lambda: large(build_head(), "DE21"),
     "derpy: one Zharr Exchange list heading at MCT's Large size, 4/3 of derpy_chd_ex_head. "
     "Generated by tools/gen_exchange_ui.py; do not hand-edit."),
]
BUILDERS = (build_panel, build_row, build_card, build_head, build_button)


def _game_assets():
    """Every file path in the game's ui packs, cached. Used to prove a texture exists."""
    import json
    cache = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         ".skilltree_cache", "ui_asset_paths.json")
    if os.path.isfile(cache):
        return set(json.load(open(cache, encoding="utf-8")))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import read_pack_index as rpi
    data = os.path.join(GAME, "data")
    out = set()
    for name in sorted(os.listdir(data)):
        if not name.endswith(".pack") or not name.startswith("ui"):
            continue
        try:
            out.update(rpi.paths(os.path.join(data, name)))
        except Exception:
            pass
    assert out, "no ui pack read from %s" % data
    json.dump(sorted(out), open(cache, "w", encoding="utf-8"))
    return out


def _our_imagepaths():
    """imagepath values across the panel, row and button files, minus our own placeholder."""
    found = set()
    for build in BUILDERS:
        for c in build().walk():
            for key in ("layers", "hover"):
                for lay in (c.kw.get(key) or []):
                    found.add(lay["path"])
            if c.kw.get("image"):
                found.add(c.kw["image"])
    # AND THE SCROLLING LIST'S, which build_list emits through the Guilds emitter.
    import gen_guilds_ui as GG
    found |= GG.ca_vslider_paths()
    return found


def selftest():
    """What only the files can say. Where things sit on a page - headers over their columns, overlaps, a line over its
    box, one page's leftovers on another - is tools/preview_exchange.py --selftest, measured on the shipped Lua."""
    import read_cuf
    real_cats = set(read_cuf.categories())
    seen = {}
    for name, fn, _c in FILES:
        root = fn()
        if isinstance(root, str):      # emitted by the Guilds emitter, checked below
            continue
        ids = [c.name for c in root.walk()]
        assert len(ids) == len(set(ids)), "%s has duplicate component ids: %s" % (name, ids)
        for c in root.walk():
            for g in (c.gid, c.sid, c.hid):
                assert g not in seen, "GUID %s reused (%s and %s) - a silent non-draw" % (
                    g, seen.get(g), name)
                seen[g] = name
        # every guid in <components> must have a node in <hierarchy>, or it never draws
        xml = layout(root, "t")
        for c in root.walk():
            assert xml.count('this="%s"' % c.gid) >= 2, "%s: %s unpaired" % (name, c.name)
        assert xml.count("<root") == 2 and xml.count("</layout>") == 1
        # TEXT IS CENTRED, NEVER PADDED: the engine draws a line at its box's free height, and
        # an 8px top pad drew the Trade numbers at a fraction of the names' size (2026-10-11).
        pads = set(re.findall(r'textyoffset="([^"]+)"', xml)) - {"0.00,0.00"}
        assert not pads, "%s pads text vertically %s - text draws small" % (name, sorted(pads))
        # ONE INK. The game draws a runtime component's text in this cream whatever its file says, so another colour here
        # is one no player sees. EX.MUTED and [[col:]] markup do the colouring.
        inks = set(re.findall(r'font_m_colour="([^"]+)"', xml))
        assert inks <= {"#FFF8D7FF"}, "%s sets text colours the game ignores: %s" % (name, sorted(inks))
        # REAL CATEGORIES ONLY. An invented one draws a fallback at a size nobody chose.
        cats = set(re.findall(r'fontcat_name="([^"]+)"', xml))
        assert cats <= real_cats, "%s names %s, which CA does not ship" % (name, sorted(cats - real_cats))
    names = {c.name for c in build_row().walk()}
    assert sum(1 for n in names if re.match(r"bar_\d", n)) == SPARK_BARS
    # ONE DRAW SERVES A ROW AND A CARD, so every cell both have answers to one name.
    card = {c.name for c in build_card().walk()}
    for want in ("icon", "row_name", "row_trend", "row_price", "row_sell", "row_hold", "btn_buy", "btn_sell"):
        assert want in names and want in card, "%s is missing from a row or a card" % want

    lua = io.open(os.path.join(ROOT, "Modding Files", "pack", "script", "campaign", "mod",
                               "zzz_derpy_chd_exchange.lua"), encoding="utf-8").read()
    # COMMENT LINES ARE STRIPPED FIRST: the blocks explaining a trap quote the bad call.
    code = chr(10).join(l for l in lua.splitlines() if not l.lstrip().startswith("--"))

    # NO :Bounds() ANYWHERE, the ui root included. It INCLUDES CHILDREN, so during load the root's is larger than the
    # display: the opener lands off screen, passes an on-screen guard that asks the same inflated question, and the
    # panel centres inside a screen that does not exist. core:get_screen_resolution() is ui_root:Dimensions().
    bad = re.findall(r"(\w+):Bounds\(\)", code)
    assert not bad, "%s:Bounds() in the campaign script - use Dimensions()" % ", ".join(sorted(set(bad)))
    assert "core:get_screen_resolution()" in code, (
        "nothing reads the screen resolution any more - EX.screen() is what centres the panel "
        "and bounds-checks the opener button")

    # THE NUMBERS BOTH FILES CARRY. The Lua places what this file draws, so each pair has to agree.
    def lua_num(key):
        m = re.search(r"(?m)^EX\.%s\s*=\s*(\d+)" % key, lua)
        assert m, "EX.%s is gone from the campaign script" % key
        return int(m.group(1))
    for key, mine in (("BUTTON_SIZE", build_button().w), ("BASE_W", PANEL_W), ("BASE_H", PANEL_H),
                      ("PAGE_X", PAGE_X), ("ROW_W", ROW_W), ("ROW_PITCH", ROW_H), ("CARD_H", CARD_H),
                      ("SUB_SLOTS", SUB_SLOTS), ("CHIPS", CHIPS), ("INTRO_LINES", INTRO_LINES),
                      ("SPARK_BARS", SPARK_BARS)):
        assert lua_num(key) == mine, "EX.%s is %d and this file draws %d" % (key, lua_num(key), mine)
    assert lua_num("PIP_PITCH") * 3 - 1 == PIP_W, "EX.PIP_PITCH does not step along the three pips"
    cols = re.search(r"EX\.HEAD_COLS = \{(.*)\}", lua).group(1)
    assert re.findall(r'"(hd_c\d+)"', cols) == ["hd_c%d" % i for i in range(1, HEAD_COLS + 1)], (
        "EX.HEAD_COLS places %s and a heading has %d columns" % (cols, HEAD_COLS))
    # A TAB WITH NO MODE is a button nobody places; a mode with no tab is a page with no way in.
    modes = re.findall(r'"(\w+)"', re.search(r"EX\.MODES = \{(.*?)\}", lua).group(1))
    assert modes == TAB_MODES, "TAB_MODES here is %s but EX.MODES in the Lua is %s" % (TAB_MODES, modes)

    def placed(table_name):
        body = lua.split(table_name + " = {", 1)[1].split(chr(10) + "}", 1)[0]
        return set(re.findall(r'\{\s*"(\w+)"\s*,\s*-?\d+', body))
    # btn_buy is Sacrifice on Offerings and Cancel on the orders page, and Ownership has nothing to press. A placed
    # btn_sell there is a live Sell button.
    for tbl, buy in (("EX.ROW_LAYOUT_STATS", False), ("EX.ROW_LAYOUT_OFFER", True), ("EX.ROW_LAYOUT_ORDERS", True)):
        cells = placed(tbl)
        assert ("btn_buy" in cells) == buy and "btn_sell" not in cells, "%s places the wrong buttons" % tbl

    for build in BUILDERS:
        for c in build().walk():
            # Alignment values the engine actually accepts. "Centre" is silently ignored.
            a, v = c.kw.get("align", "Left"), c.kw.get("valign", "Center")
            assert a in ("Left", "Center", "Right"), "%s: bad texthalign %r" % (c.name, a)
            assert v in ("Top", "Center", "Bottom"), "%s: bad textvalign %r" % (c.name, v)

    # EVERY imagepath must be a real entry in a shipped pack. A path that does not exist
    # renders as a blank white square with no error anywhere. Do not trust a byte-grep for a
    # texture name: it matches strings inside other files, not pack entries.
    missing = [pa for pa in sorted(_our_imagepaths()) if pa not in _game_assets()]
    assert not missing, "imagepath not present in any shipped pack:\n  " + "\n  ".join(missing)

    # HOVER STATES. A state with no edge into it is never entered, one with no edge out stays lit, one without its own
    # <component_text> changes the typeface under the mouse, and one that draws what the standard state draws reads as
    # a dead button. None of the four raises anything, and a clickable part with no hover at all is a fifth.
    for name, fn, _c in FILES:
        root = fn()
        if isinstance(root, str):      # CA's listview parts carry no hover; checked below
            continue
        xml = layout(root, "")
        for c in root.walk():
            if not c.kw.get("interactive"):
                assert not c.kw.get("hover"), (
                    "%s: %s has a hover state but is not interactive, so the engine will "
                    "never enter it" % (name, c.name))
                continue
            assert c.kw.get("hover"), (
                "%s: %s is clickable but has no hover state - it will not light on mouseover"
                % (name, c.name))
            assert c.kw.get("sound"), "%s: %s is clickable but silent" % (name, c.name)
            block = xml.split('id="%s"' % c.name, 1)[1].split("</%s>" % c.name, 1)[0]
            assert '<hover' in block, "%s: %s emitted no hover state" % (name, c.name)
            # BOTH EDGES. index is omitted on enter (0) and 1 on leave - CA's own shape, read
            # out of ui/templates/round_small_button.twui.xml.
            assert 'transition_m_target_state="%s"' % c.hid in block, (
                "%s: %s has a hover state with nothing transitioning INTO it" % (name, c.name))
            assert 'transition_m_target_state="%s"' % c.sid in block, (
                "%s: %s never transitions back out of hover - it lights once and stays lit"
                % (name, c.name))
            assert block.count('index="1"') == 1, (
                "%s: %s should carry exactly one leave edge" % (name, c.name))
            if c.kw.get("text"):
                assert block.count("<component_text") == 2, (
                    "%s: %s has a label but %d component_text blocks; both states need one or "
                    "the font changes on mouseover"
                    % (name, c.name, block.count("<component_text")))
            assert _spec(c.kw, "hover") != _spec(c.kw, "layers"), (
                "%s: %s hover draws exactly the standard textures - nothing will change"
                % (name, c.name))

    # TOOLTIPS: literal text, and long ones need the title split or they clip.
    #
    # A {{tr:}} loc key puts "||" on screen as two pipes; a long tooltip with no "||" renders
    # in a box that does not grow and is cut mid-glyph on line two.
    # CA's own files set the threshold: of its literal tooltips on a component 60x60 or smaller,
    # 67% of those over 90 characters carry the split against 0% of those under 40.
    tips = [c.kw["tooltip"] for build in BUILDERS
            for c in build().walk() if c.kw.get("tooltip")]
    assert tips, "no tooltips found - did the attribute name change?"
    for t in tips:
        assert not t.startswith("{{"), (
            "%r goes through a resolver; a loc key renders || literally, so tooltip text must be "
            "literal here" % t[:40])
        assert len(t) <= 60 or "||" in t, (
            "tooltip is %d chars with no title split - it will clip mid-glyph on line two. "
            "Use \"Title||Body\". Offending text: %r" % (len(t), t[:60]))

    # THE LIST'S SLIDER. Its handle is a clickable control like any other; vslider itself is the track, clicked
    # through and never sounded in CA's own template. The Lua places its parts, so its numbers must be the generator's.
    import gen_guilds_ui as GG
    for c in GG.ca_vslider(400).walk():
        if c.kw.get("interactive") and c.name != "vslider":
            assert c.kw.get("sound"), "slider %s is clickable but silent" % c.name
    S = GG.CA_SLIDER
    m = re.search(r"EX\.SLIDER_W, EX\.SLIDER_CAP, EX\.HANDLE_H, EX\.SCROLL_MS = "
                  r"(\d+), (\d+), (\d+), \d+", lua)
    assert m and (int(m.group(1)), int(m.group(2)), int(m.group(3))) == (
        S["w"], S["cap"], HANDLE_H), "EX.SLIDER_W/CAP/HANDLE_H disagree with GG.CA_SLIDER"
    for part in ("frame_top", "frame_bottom", "top", "bottom"):
        want = '{ "%s", %d, %d }' % ((part,) + S[part])
        assert want in lua, "EX.SLIDER_PARTS lacks %s - the Lua would misplace it" % want

    # A margin of 0 on a nine-sliced ground shows the tile's seams.
    assert any(l["margin"] > 0 for l in PANEL_LAYERS), "the panel's ground is not nine-sliced"

    # THE SCROLLING LIST: CA's listview, spelled the way the engine binds it.
    lst = build_list()
    bad = GG.check_scroll_parts({"derpy_gg_list.twui.xml": lst})
    assert not bad, "derpy_chd_ex_list: %s" % bad
    sp = build_sp()
    spx = layout(sp, "t")
    kids = [c for c in sp.walk()]
    assert [c.name for c in kids] == ["root", "derpy_chd_ex_sp"], [c.name for c in kids]
    row = kids[1]
    assert not row.kids and not row.kw.get("text") and not row.kw.get("image") \
        and not row.kw.get("interactive"), (
        "the empty row must have no children, no text, no image and take no mouse - a row "
        "inside a list with anything in it scrolls away from its own cells (docs/CUSTOM_UI.md)")
    assert "DE1A" in lst and 'this="DE1B' in spx, "the GUID prefixes moved"

    print("selftest ok: %d files, %d guids, %d sparkline bars, the Lua's sizes agree"
          % (len(FILES), len(seen), SPARK_BARS))


def main():
    written = []
    for name, fn, comment in FILES:
        got = fn()
        xml = got if isinstance(got, str) else layout(got, comment)
        if "--check" not in sys.argv:
            with io.open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(xml)
        written.append((name, len(xml)))
    for name, size in written:
        print("  %6dB  %s" % (size, name))
    print("--check: nothing written" if "--check" in sys.argv else "\nwrote %d files to %s"
          % (len(written), OUT))


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        main()
