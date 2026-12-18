#!/usr/bin/env python3
"""Generate the sir-otto Serato-style skin for Mixxx 2.5 (classic XML skin).

Layout follows Serato DJ Pro's "Extended" view: top bar, two deck panels side by
side, two full-width waveforms stacked, library below.  Colours/sizes live in
the THEME dict.  Output: skins/serato-style/build/Serato/
Run: python3 tools/gen_skin.py
"""
import os, re, shutil, subprocess
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "Serato"                      # folder name (install to ~/.mixxx/skins/Serato)
# SIROTTO_LOCAL=1 builds your own copy in build-local/ (not in git): artwork in <repo>/local/art/ replaces the
# file of the same name in art/. That is how a private picture gets into the top bar without being published.
LOCAL = bool(os.environ.get("SIROTTO_LOCAL"))
OUT = os.path.join(HERE, "..", "build-local" if LOCAL else "build", NAME)
P = "skin:"  # resolved relative to the skin folder

T = dict(
    bg="#111111", top="#222222", win="#222222", fx="#333333", panel="#262626", panel2="#1c1c1c", disc="#181818", line="#303030", deckline="#262626",
    text="#ffffff", dim="#9a9a9a", dim2="#5c5c5c",
    btn="#1c1c1c", btnline="#1c1c1c", btnhover="#303030",
    blue="#0067a9", bluetext="#3d9fe6", pink="#ff4fd8", red="#c8102e", orange="#e8822a",
    wave_low="#ff2a00", wave_mid="#2dff00", wave_high="#2f5bff",
    font='"Helvetica Neue", "Helvetica", "Arial", "Liberation Sans", sans-serif',
)

# ---------------------------------------------------------------- helpers
def tag(name, inner="", **attrs):
    a = "".join(f' {k}="{v}"' for k, v in attrs.items())
    return f"<{name}{a}>{inner}</{name}>"

def group(children, layout="horizontal", obj=None, size=None, policy=None, minsize=None, maxsize=None, extra="", attrs=""):
    s = f"<WidgetGroup{attrs}>"
    if obj: s += tag("ObjectName", obj)
    s += tag("Layout", layout)
    if policy: s += tag("SizePolicy", policy)
    if size: s += tag("Size", size)
    if minsize: s += tag("MinimumSize", minsize)
    if maxsize: s += tag("MaximumSize", maxsize)
    s += extra + "<Children>" + "".join(children) + "</Children></WidgetGroup>"
    return s

def track_group(g, *args, **kw):
    """A group that belongs to a deck: a track dragged from the library and dropped anywhere on it loads there
    (and dragging from it carries the deck's track). Plain groups pass drops by."""
    s = group(*args, **kw)
    assert s.startswith("<WidgetGroup>") and s.endswith("</WidgetGroup>")
    return ("<TrackWidgetGroup>" + tag("Group", g) + tag("TrackColorAlpha", "0") +
            s[len("<WidgetGroup>"):-len("</WidgetGroup>")] + "</TrackWidgetGroup>")

def spacer(policy="me,min", size=None):
    return group([], obj="Spacer", policy=policy, size=size)

def conn(key, button=None, from_widget=None, to_widget=None, prop=None, transform=None):
    # test stand-ins ([Skin],vctest_*) are read from mixxx.cfg, so a test can start from any state
    s = "<Connection>" + (tag("ConfigKey", key, persist="true") if key.startswith("[Skin],vctest") else tag("ConfigKey", key))
    if transform: s += tag("Transform", transform)
    if button: s += tag("ButtonState", button)
    if from_widget is not None: s += tag("ConnectValueFromWidget", "true" if from_widget else "false")
    if to_widget is not None: s += tag("ConnectValueToWidget", "true" if to_widget else "false")
    if prop: s += tag("BindProperty", prop)
    return s + "</Connection>"

def button(text, key, obj="Btn", size=None, states=2, momentary=False, display=None, texts=None, tip=None, policy=None, extra=""):
    """Text button styled by QSS (WPushButton[displayValue="1"] = on)."""
    s = "<PushButton>" + tag("ObjectName", obj)
    if tip: s += tag("TooltipId", tip)
    if size: s += tag("Size", size)
    if policy: s += tag("SizePolicy", policy)
    s += tag("NumberStates", str(states))
    for i in range(states):
        t = texts[i] if texts else text
        s += "<State>" + tag("Number", str(i)) + tag("Text", escape(t)) + "</State>"
    if momentary:
        s += tag("LeftClickIsPushButton", "true")
    s += conn(key, button="LeftButton", to_widget=(display is None))
    if display:
        s += conn(display, from_widget=False)
    return s + extra + "</PushButton>"

def icon_button(key, icons, obj="IconBtn", size="28f,28f", momentary=False, display=None, policy="f,f", tip=None, mode="STRETCH_ASPECT"):
    """Button drawn from img/ic_<name>.svg, one name per state (QSS still paints its background)."""
    s = "<PushButton>" + tag("ObjectName", obj)
    if tip: s += tag("TooltipId", tip)
    s += tag("Size", size) + tag("SizePolicy", policy) + tag("NumberStates", str(len(icons)))
    for i, ic in enumerate(icons):
        f = f"{P}img/ic_{ic}.svg"
        s += ("<State>" + tag("Number", str(i)) + f'<Unpressed scalemode="{mode}">{f}</Unpressed>' +
              f'<Pressed scalemode="{mode}">{f}</Pressed>' + "</State>")
    if momentary:
        s += tag("LeftClickIsPushButton", "true")
    s += conn(key, button="LeftButton", to_widget=(display is None))
    if display:
        s += conn(display, from_widget=False)
    return s + "</PushButton>"

def number(key, obj, text=None, digits=0, size=None, policy=None, align=None):
    s = "<Number>" + tag("ObjectName", obj)
    if text: s += tag("Text", escape(text))
    if size: s += tag("Size", size)
    if policy: s += tag("SizePolicy", policy)
    if align: s += tag("Alignment", align)
    return s + tag("NumberOfDigits", str(digits)) + conn(key) + "</Number>"

def gap(w=None, h=None):
    return spacer(policy="f,f", size=f"{w or 1}f,{h or 1}f")

def label(text, obj, size=None, align=None, policy=None):
    s = "<Label>" + tag("ObjectName", obj) + tag("Text", escape(text))
    if size: s += tag("Size", size)
    if policy: s += tag("SizePolicy", policy)
    if align: s += tag("Alignment", align)
    return s + "</Label>"

def track_prop(group_, prop, obj, policy="me,min", elide="right"):
    return ("<TrackProperty>" + tag("ObjectName", obj) + tag("SizePolicy", policy) +
            tag("Property", prop) + tag("Group", group_) + tag("Elide", elide) + "</TrackProperty>")

# ---------------------------------------------------------------- deck parts
def fixed_icon(icon):
    # An icon at the left of a wide button is its own small button next to a plain one: an image in a button is
    # either stretched over it or ("TILE") drawn twice the size on a high-DPI screen.
    f = f"{P}img/ic_{icon}.svg"
    return f'<Unpressed scalemode="STRETCH">{f}</Unpressed><Pressed scalemode="STRETCH">{f}</Pressed>'

CUE_ICON_W = 26

def hotcue_pad(g, n, bar=16):
    # Serato pad: black area with the name, coloured bar with a play triangle along the bottom; empty = "+"
    # (the "+" is the box's background image, so it sits in the middle of the whole pad)
    fill = button("", f"{g},hotcue_{n}_activate", obj="CuePadFill", states=1, momentary=True, size="0me,9f", policy="me,f")
    top = button("", f"{g},hotcue_{n}_activate", obj="CuePad", states=2, texts=["", f" Cue {n}"],
                 display=f"{g},hotcue_{n}_status", policy="me,me", tip="hotcue")
    top = top.replace(escape(f" Cue {n}") + "</Text>", escape(f" Cue {n}") + "</Text><Alignment>left</Alignment>")
    def strip_part(size, policy, icon):
        return ("<HotcueButton>" + tag("ObjectName", "CueStrip") + tag("SizePolicy", policy) +
                tag("Size", size) + tag("Group", g) + tag("Hotcue", str(n)) + tag("NumberStates", "3") +
                "".join("<State>" + tag("Number", str(i)) + (fixed_icon("cueplay") if icon and i else "") + "</State>"
                        for i in range(3)) + "</HotcueButton>")
    strip = group([strip_part(f"{CUE_ICON_W}f,{bar}f", "f,f", True), strip_part(f"0me,{bar}f", "me,f", False)],
                  obj="CueStripRow", policy="me,f", size=f"0me,{bar}f")
    return group([fill, top, strip], layout="vertical", obj="CuePadBox", policy="me,me",
                 extra=conn(f"{g},hotcue_{n}_status", prop="highlight"))

def hotcue_grid(g, bar=16):
    rows = [group([hotcue_pad(g, r * 4 + c + 1, bar) for c in range(4)], obj="CueRow", policy="me,me") for r in range(2)]
    return group(rows, layout="vertical", obj="CueGrid", policy="me,me")

def loop_grid(g, size=None):
    sizes = [["0.125", "1/8"], ["0.25", "1/4"], ["0.5", "1/2"], ["1", "1"]], [["2", "2"], ["4", "4"], ["8", "8"], ["16", "16"]]
    rows = []
    for row in sizes:
        # the cell outlines the selected size (only widget groups have Mixxx's "highlight" property)
        rows.append(group([group([button(lbl, f"{g},beatloop_{v}_toggle", obj="LoopBtn", states=2, momentary=True,
                                         display=f"{g},beatloop_{v}_enabled", policy="me,me")], obj="LoopCell", policy="me,me",
                                 extra=conn(f"{g},beatloop_size", prop="highlight", transform=f"<IsEqual>{v}</IsEqual>"))
                           for v, lbl in row],
                          obj="LoopRow", policy="me,me"))
    left = icon_button(f"{g},loop_halve", ["chev_l"], obj="LoopArrow", momentary=True, size="25f,0me", policy="f,me")
    right = icon_button(f"{g},loop_double", ["chev_r"], obj="LoopArrow", momentary=True, size="25f,0me", policy="f,me")
    return group([left, group(rows, layout="vertical", obj="LoopGrid", policy="me,me"), right], obj="LoopBox",
                 policy="me,me" if size is None else "me,f", size=size)

def transport(g):
    sync_off = button("OFF", f"{g},sync_enabled", obj="SyncOff", states=2, texts=["OFF", "OFF"], size="34f,22f",
                      policy="f,f", extra="")
    # OFF lights when sync is off: invert display
    sync_off = ("<PushButton>" + tag("ObjectName", "SyncOff") + tag("Size", "34f,22f") + tag("NumberStates", "1") +
                "<State><Number>0</Number><Text>OFF</Text></State>" + tag("LeftClickIsPushButton", "true") +
                "<Connection><ConfigKey>" + g + ",sync_enabled</ConfigKey><ButtonState>LeftButton</ButtonState>"
                "<Transform><Not/></Transform><ConnectValueToWidget>false</ConnectValueToWidget></Connection>"
                "</PushButton>")
    sync = button("SYNC", f"{g},sync_enabled", obj="SyncBtn", size="0me,22f", policy="me,f")
    start = button("⏮", f"{g},start", obj="TransportBtn", states=1, momentary=True, size="40f,22f", policy="f,f")
    play = button("▶", f"{g},play", obj="PlayBtn", size="0me,22f", policy="me,f", texts=["▶", "❚❚"],
                  display=f"{g},play_indicator")
    return group([sync_off, sync, spacer(size="10f,1f", policy="f,f"), start, play], obj="TransportRow", policy="me,f")

def pitch_column(g):
    slider = ("<SliderComposed>" + tag("ObjectName", "PitchSlider") + tag("TooltipId", "rate") +
              tag("Size", "22f,0me") + tag("SizePolicy", "f,me") +
              f'<Handle scalemode="STRETCH_ASPECT">{P}img/pitch_handle.svg</Handle>' +
              f'<Slider scalemode="STRETCH">{P}img/pitch_track.svg</Slider>' +
              tag("Horizontal", "false") + conn(f"{g},rate") + "</SliderComposed>")
    minus = button("−", f"{g},rate_temp_down", obj="NudgeBtn", states=1, momentary=True, size="20f,18f", policy="f,f")
    plus = button("+", f"{g},rate_temp_up", obj="NudgeBtn", states=1, momentary=True, size="20f,18f", policy="f,f")
    rng = ("<RateRange>" + tag("ObjectName", "RangeText") + tag("Group", g) + tag("Size", "40f,14f") +
           conn(f"{g},rateRange") + "</RateRange>")
    reset = button("R", f"{g},rate_set_zero", obj="NudgeBtn", states=1, momentary=True, size="20f,18f", policy="f,f")
    col1 = group([minus, plus, spacer(policy="f,me"), reset], layout="vertical", obj="NudgeCol", policy="f,me")
    return group([col1, slider], obj="PitchCol", policy="f,me")

def header(g, n):
    title = track_prop(g, "title", "TrackTitle")
    artist = track_prop(g, "artist", "TrackArtist")
    names = group([title, artist], layout="vertical", obj="TrackNames", policy="me,min")
    obpm = ("<NumberBpm>" + tag("ObjectName", "OrigBpm") + tag("Channel", str(n)) + tag("NumberOfDigits", "0") +
            tag("Alignment", "right") + conn(f"{g},file_bpm") + "</NumberBpm>")
    dur = track_prop(g, "durationTextCentiseconds", "TrackDuration", policy="min,min")
    right = group([obpm, dur], layout="vertical", obj="TrackStats", policy="min,min")
    key = ("<Key>" + tag("ObjectName", "KeyBox") + tag("Group", g) + tag("Size", "52f,20f") +
           tag("Alignment", "center") + conn(f"{g},visual_key") + "</Key>")
    keylock = button("♫", f"{g},keylock", obj="KeylockBtn", size="24f,20f", policy="f,f")
    keybox = group([key, keylock], layout="vertical", obj="KeyCol", policy="f,min")
    return group([names, right, keybox], obj="DeckHeader", policy="me,min")

def overview(g, n):
    return ("<Overview>" + tag("ObjectName", "TrackOverview") + tag("Size", "0me,16f") + tag("SizePolicy", "me,f") +
            tag("Group", g) + conn(f"{g},playposition") +
            tag("BgColor", T["panel"]) + tag("SignalColor", "#888888") +
            tag("SignalRGBLowColor", T["wave_low"]) + tag("SignalRGBMidColor", T["wave_mid"]) +
            tag("SignalRGBHighColor", T["wave_high"]) +
            tag("PlayedOverlayColor", "#99000000") + tag("PlayPosColor", "#ffffff") +
            tag("EndOfTrackColor", T["red"]) +
            "<DefaultMark><Align>bottom</Align><Color>#ff0000</Color><TextColor>#ffffff</TextColor><Text></Text></DefaultMark>"
            "<Mark><Control>cue_point</Control><Text></Text><Align>top</Align><Color>#e8822a</Color><TextColor>#ffffff</TextColor></Mark>"
            "</Overview>")

def deck_info(g, n):
    bpm = ("<NumberBpm>" + tag("ObjectName", "BigBpm") + tag("Channel", str(n)) + tag("NumberOfDigits", "1") +
           tag("Alignment", "center") + conn(f"{g},visual_bpm") + "</NumberBpm>")
    rate = ("<NumberRate>" + tag("ObjectName", "RateText") + tag("Channel", str(n)) + tag("NumberOfDigits", "1") +
            tag("Alignment", "center") + "</NumberRate>")
    rng = ("<RateRange>" + tag("ObjectName", "RangeText") + tag("Group", g) + tag("Alignment", "center") +
           conn(f"{g},rateRange") + "</RateRange>")
    pos = ("<NumberPos>" + tag("ObjectName", "DeckTime") + tag("Channel", str(n)) + tag("Alignment", "center") +
           tag("SizePolicy", "me,f") + tag("Size", "0me,40f") + "</NumberPos>")
    return group([spacer(policy="me,me"), bpm, group([rate, rng], obj="RateRow", policy="me,min"), pos, spacer(policy="me,me")], layout="vertical",
                 obj="DeckInfo", policy="f,me", size="104f,0me")

def spinny(g, n, px=128):
    sp = ("<Spinny>" + tag("ObjectName", "VirtualDeck") + tag("TooltipId", "spinny") + tag("Group", g) +
          tag("Size", f"{px}f,{px}f") + tag("SizePolicy", "f,f") +
          f'<PathBackground scalemode="STRETCH_ASPECT">{P}img/vdeck_bg.svg</PathBackground>' +
          f'<PathForeground scalemode="STRETCH_ASPECT">{P}img/vdeck_marker.svg</PathForeground>' +
          f'<PathGhost scalemode="STRETCH_ASPECT">{P}img/vdeck_ghost.svg</PathGhost>' +
          "</Spinny>")
    eject = button("⏏", f"{g},eject", obj="SmallIcon", states=1, momentary=True, size="20f,18f", policy="f,f")
    censor = button("⟲", f"{g},reverseroll", obj="SmallIcon", states=1, momentary=True, size="20f,18f", policy="f,f")
    icons = group([censor, spacer(policy="me,f", size="1me,1f"), eject], obj="VDeckIcons", policy="me,f")
    return group([sp, icons], layout="vertical", obj="VDeckCol", policy="f,me")

def meter_gain(g):
    knob = ("<KnobComposed>" + tag("ObjectName", "GainKnob") + tag("TooltipId", "pregain") + tag("Size", "22f,22f") +
            f"<Knob>{P}img/knob_indicator.svg</Knob><BackPath>{P}img/knob_bg.svg</BackPath>" +
            tag("MinAngle", "-135") + tag("MaxAngle", "135") + conn(f"{g},pregain") + "</KnobComposed>")
    vu = ("<VuMeter>" + tag("ObjectName", "DeckVu") + tag("Size", "8f,0me") + tag("SizePolicy", "f,me") +
          f"<PathBack scalemode=\"STRETCH\">{P}img/vu_back.png</PathBack><PathVu scalemode=\"STRETCH\">{P}img/vu_front.png</PathVu>" +
          tag("Horizontal", "false") + tag("PeakHoldSize", "4") + tag("PeakHoldTime", "600") +
          tag("PeakFallTime", "60") + tag("PeakFallStep", "2") + conn(f"{g},vu_meter") + "</VuMeter>")
    return group([knob, group([vu], obj="VuBox", policy="f,me")], layout="vertical", obj="GainCol", policy="f,me")

# ---- vinyl control (DVS): Serato's ABS / REL / INT
# Mixxx: [ChannelN],vinylcontrol_enabled (0 = Serato's INT) and vinylcontrol_mode (0 absolute, 1 relative, 2 constant).
# The buttons show by themselves on a deck that has a Vinyl Control input set in Preferences > Sound Hardware
# ([ChannelN],input_configured), as Serato shows them once DVS hardware is there. View > Show Vinyl Control Section
# ([Skin],show_vinylcontrol, Ctrl+3) shows them on every deck.
VC_SHOW = "[Skin],show_vinylcontrol"
VC_TEST = os.environ.get("SIROTTO_VC_TEST")   # tests only: skin-owned stand-ins for Mixxx's read-only / guarded controls

def vc_keys(g):
    """(enabled, mode, input configured) for a deck."""
    if VC_TEST:
        n = g[-2]
        return f"[Skin],vctest_en{n}", f"{g},vinylcontrol_mode", f"[Skin],vctest_in{n}"
    return f"{g},vinylcontrol_enabled", f"{g},vinylcontrol_mode", f"{g},input_configured"

def vc_shown(g, shown, hidden=None, layout="horizontal"):
    """shown() while the section is on or the deck has a vinyl input; hidden() (if any) otherwise."""
    inp = vc_keys(g)[2]
    auto = [only_if(inp, 1, shown(False), layout=layout)] + ([only_if(inp, 0, hidden(), layout=layout)] if hidden else [])
    return [only_if(VC_SHOW, 1, shown(True), layout=layout), only_if(VC_SHOW, 0, auto, layout=layout)]
VC_TIPS = {"ABS": "Absolute: the needle's place on the timecode record is the place in the track. Needle drops work.",
           "REL": "Relative: the record sets speed and direction only. Needle drops and skips are ignored.",
           "INT": "Internal: no vinyl control. The deck plays by itself.",
           "CON": "Constant (a Mixxx mode): the track keeps the record's last speed. Options > Vinyl Control changes it."}

def only_if(key, value, children, negate=False, layout="horizontal"):
    """Wrapper shown only while a control has (or, with negate, has not) a value. Hidden, it takes no room."""
    t = f"<IsEqual>{value}</IsEqual>" + ("<Not/>" if negate else "")
    return group(children, layout=layout, obj="VcWrap", policy="min,min", extra=conn(key, prop="visible", transform=t))

def set_button(text, sets, obj, size, tip):
    """A button that writes fixed values: sets = [(control, value), ...], in that order, when pressed."""
    s = ("<PushButton>" + tag("ObjectName", obj) + tag("Tooltip", escape(tip)) + tag("Size", size) + tag("SizePolicy", "f,f") +
         tag("NumberStates", "1") + "<State>" + tag("Number", "0") + tag("Text", escape(text)) + "</State>")
    for key, value in sets:
        s += ("<Connection>" + tag("ConfigKey", key) + tag("Transform", f"<IsEqual>{value}</IsEqual>") +
              tag("ButtonState", "LeftButton") + tag("EmitOnDownPress", "true") +
              tag("ConnectValueToWidget", "false") + "</Connection>")
    return s + "</PushButton>"

def vc_lit(text, obj, size, toggles_section=False):
    if toggles_section:   # the lit badge opens and closes the section
        return ("<PushButton>" + tag("ObjectName", obj) + tag("Tooltip", escape(
                    VC_TIPS[text] + " Click: show or hide ABS / REL / INT (also View > Show Vinyl Control Section).")) +
                tag("Size", size) + tag("SizePolicy", "f,f") + tag("NumberStates", "2") +
                "".join("<State>" + tag("Number", str(i)) + tag("Text", text) + "</State>" for i in (0, 1)) +
                conn(VC_SHOW, button="LeftButton") + "</PushButton>")
    return "<Label>" + tag("ObjectName", obj) + tag("Text", text) + tag("Tooltip", escape(VC_TIPS[text])) + tag("Size", size) + \
           tag("SizePolicy", "f,f") + tag("Alignment", "center") + "</Label>"

def vc_cells(g, size, lit="VcLit", unlit="VcBtn", lit_toggles=False):
    """[ABS, REL, INT]: the mode in use is lit; a press on another one switches to it."""
    en, mode, _ = vc_keys(g)
    cells = []
    for text, m in (("ABS", 0), ("REL", 1)):
        on = only_if(en, 1, [only_if(mode, m, [vc_lit(text, lit, size, lit_toggles)]),
                             only_if(mode, m, [set_button(text, [(mode, m)], unlit, size, VC_TIPS[text])], negate=True)])
        off = only_if(en, 0, [set_button(text, [(mode, m), (en, 1)], unlit, size, VC_TIPS[text])])
        cells.append(group([on, off], obj="VcWrap", policy="f,f", size=size))
    on = only_if(en, 1, [set_button("INT", [(en, 0)], unlit, size, VC_TIPS["INT"])])
    off = only_if(en, 0, [vc_lit("INT", lit, size, lit_toggles)])
    cells.append(group([on, off], obj="VcWrap", policy="f,f", size=size))
    return cells

def vc_current(g, size, obj="DeckMode"):
    """Only the mode in use, as one badge (the section is closed). A click opens the section."""
    en, mode, _ = vc_keys(g)
    on = only_if(en, 1, [only_if(mode, m, [vc_lit(t, obj, size, True)]) for t, m in (("ABS", 0), ("REL", 1), ("CON", 2))])
    off = only_if(en, 0, [vc_lit("INT", obj, size, True)])
    return group([on, off], obj="VcWrap", policy="f,f", size=size)

def badge(n):
    g = f"[Channel{n}]"
    num = label(str(n), "DeckBadge", size="24f,24f", align="center")
    modes = vc_shown(g, lambda by_menu: vc_cells(g, "28f,16f", lit="DeckMode", unlit="DeckModeOff", lit_toggles=by_menu),
                     hidden=lambda: [vc_current(g, "28f,16f")], layout="vertical")
    return group([num] + modes + [spacer(policy="f,me")], layout="vertical", obj="BadgeCol", policy="f,me")

MODES = [("ver", "VERTICAL"), ("hor", "HORIZONTAL"), ("ext", "EXTENDED"), ("lib", "LIBRARY")]  # Serato's order

def visible_in(mode):
    """Connection that shows a group only in one display mode ([Skin],sirotto_mode = index in MODES)."""
    i = [m for m, _ in MODES].index(mode)
    return conn("[Skin],sirotto_mode", prop="visible", transform=f"<IsEqual>{i}</IsEqual>")

def deck_lower(g, mirror):
    controls = group([transport(g), loop_grid(g)], layout="vertical", obj="DeckControls", policy="f,me", size="270f,0me")
    cue_icons = group([label("◆", "TabIcon", size="18f,18f", align="center"), spacer(policy="f,me")],
                      layout="vertical", obj="TabCol", policy="f,me")
    lower = [cue_icons, hotcue_grid(g), controls]
    return group(lower if not mirror else list(reversed(lower)), obj="DeckLower", policy="me,me")

def deck(n, mirror):
    """Extended layout deck panel."""
    g = f"[Channel{n}]"
    main = group([header(g, n), overview(g, n), deck_lower(g, mirror)], layout="vertical", obj="DeckMain", policy="me,me")
    side = [deck_info(g, n), spinny(g, n), meter_gain(g)]
    left = [badge(n), pitch_column(g)]
    parts = left + [main] + side if not mirror else list(reversed(side)) + [main] + list(reversed(left))
    return group(parts, obj=f"Deck{n}", policy="me,f", size="0me,176f")

def waveform(n, vertical=False):
    return ("<Visual>" + tag("ObjectName", f"Waveform{n}") + tag("TooltipId", "waveform_display") +
            tag("Channel", str(n)) + tag("SizePolicy", "me,me") +
            (tag("Orientation", "vertical") if vertical else "") +
            tag("BgColor", "#000000") + tag("SignalColor", "#999999") +
            tag("SignalRGBLowColor", T["wave_low"]) + tag("SignalRGBMidColor", T["wave_mid"]) +
            tag("SignalRGBHighColor", T["wave_high"]) +
            tag("SignalLowColor", T["wave_low"]) + tag("SignalMidColor", T["wave_mid"]) + tag("SignalHighColor", T["wave_high"]) +
            tag("BeatColor", "#3a3a3a") + tag("AxesColor", "#00000000") + tag("PlayPosColor", "#ffffff") +
            tag("EndOfTrackColor", T["red"]) +
            "<DefaultMark><Align>top|right</Align><Color>#ff0000</Color><TextColor>#ffffff</TextColor><Text> %1 </Text></DefaultMark>"
            "<Mark><Control>cue_point</Control><Text>CUE</Text><Align>top|right</Align><Color>#e8822a</Color><TextColor>#ffffff</TextColor></Mark>"
            "<MarkRange><StartControl>loop_start_position</StartControl><EndControl>loop_end_position</EndControl>"
            "<EnabledControl>loop_enabled</EnabledControl><Color>#2f9e44</Color><Opacity>0.35</Opacity>"
            "<DisabledColor>#ffffff</DisabledColor><DisabledOpacity>0.15</DisabledOpacity></MarkRange>"
            "</Visual>")

def singletons():
    # each waveform exists once and moves between layouts
    return "".join("<SingletonDefinition>" + tag("ObjectName", f"{pre}Wave{n}") + "<Children>" + waveform(n, pre == "V") +
                   "</Children></SingletonDefinition>" for pre in ("", "V") for n in (1, 2))

def waves(obj, size):
    return group([waveform(1), group([], obj="BeatMatchStrip", policy="me,f", size="0me,4f"), waveform(2)],
                 layout="vertical", obj=obj, policy="me,me" if size is None else "me,f", size=size)

# ---- Extended: decks on top, long stacked waveforms
def layout_extended():
    decks = group([deck(1, False), deck(2, True)], obj="DeckRow", policy="me,f")
    return group([decks, waves("Waveforms", "0me,230f")], layout="vertical", obj="LayoutExt", policy="me,f",
                 extra=visible_in("ext"))

# ---- Horizontal: virtual decks left/right, horizontal waveforms in the middle
def hor_side(g, n, mirror):
    info = deck_info(g, n)
    col = group([spinny(g, n, 150), info], layout="vertical", obj="HorVDeck", policy="f,me")
    parts = [badge(n), pitch_column(g), col, meter_gain(g)]
    return group(parts if not mirror else list(reversed(parts)), obj=f"HorSide{n}", policy="f,me")

def hor_top(g, n):
    return group([header(g, n), overview(g, n)], layout="vertical", obj=f"HorHead{n}", policy="me,f")

def overview_v(g, n):
    # Serato Vertical: the whole track as a thin strip beside its waveform, cue markers and where you are
    return ("<Overview>" + tag("ObjectName", "VOverview") + tag("Orientation", "vertical") + tag("Size", "25f,0me") +
            tag("SizePolicy", "f,me") + tag("Group", g) + conn(f"{g},playposition") +
            tag("BgColor", "#0c0c0c") + tag("SignalColor", "#888888") +
            tag("SignalRGBLowColor", T["wave_low"]) + tag("SignalRGBMidColor", T["wave_mid"]) +
            tag("SignalRGBHighColor", T["wave_high"]) +
            tag("PlayedOverlayColor", "#aa000000") + tag("PlayPosColor", "#ff2020") + tag("EndOfTrackColor", T["red"]) +
            "<DefaultMark><Align>left</Align><Color>#ff0000</Color><TextColor>#ffffff</TextColor><Text></Text></DefaultMark>"
            "<Mark><Control>cue_point</Control><Text></Text><Align>left</Align><Color>#e8822a</Color><TextColor>#ffffff</TextColor></Mark>"
            "</Overview>")

def vwaves():
    # Serato Vertical: the two waveforms side by side, scrolling top to bottom
    return group([waveform(1, True), group([], obj="BeatMatchStrip", policy="f,me", size="4f,0me"), waveform(2, True)],
                 obj="HorWaves", policy="me,me")

def loop_tools(g):
    # where Serato shows its two saved-loop rows: manual loop + beat jump
    r1 = [button(t, f"{g},{k}", obj="SlotBtn", states=1, momentary=True, policy="me,me") for t, k in
          [("IN", "loop_in"), ("OUT", "loop_out"), ("RELOOP", "reloop_toggle")]]
    r2 = [button(t, f"{g},{k}", obj="SlotBtn", states=1, momentary=True, policy="me,me") for t, k in
          [("◀ JUMP", "beatjump_backward"), ("JUMP ▶", "beatjump_forward")]]
    return group([group(r1, obj="SlotRow", policy="me,f", size="0me,26f"),
                  group(r2, obj="SlotRow", policy="me,f", size="0me,26f")], layout="vertical", obj="SlotRows", policy="me,f")

def saved_loop(g, slot):
    # Serato saved loop N = Mixxx hot cue 8+N (Mixxx's Serato import puts loops there). Click: empty = save the
    # current loop (or an auto loop of the selected size), saved = loop on / off. Right-click: clear.
    h = 8 + slot
    txt = ["", f"Loop {slot}", f"Loop {slot}"]
    def part(obj, size, policy, icon):
        return ("<PushButton>" + tag("ObjectName", obj) + tag("Size", size) + tag("SizePolicy", policy) + tag("NumberStates", "3") +
                "".join("<State>" + tag("Number", str(i)) +
                        (fixed_icon("addloop") if icon else tag("Text", escape(t)) + tag("Alignment", "left")) + "</State>"
                        for i, t in enumerate(txt)) +
                tag("LeftClickIsPushButton", "true") + tag("RightClickIsPushButton", "true") +
                conn(f"{g},hotcue_{h}_activateloop", button="LeftButton", to_widget=False) +
                conn(f"{g},hotcue_{h}_clear", button="RightButton", to_widget=False) +
                conn(f"{g},hotcue_{h}_status", from_widget=False) + "</PushButton>")
    return group([part("SavedLoopIc", "38f,26f", "f,f", True), part("SavedLoop", "0me,26f", "me,f", False)],
                 obj="SavedLoopBox", policy="me,me", extra=conn(f"{g},hotcue_{h}_status", prop="highlight"))

def saved_loops(g):
    return group([saved_loop(g, 1), saved_loop(g, 2)], layout="vertical", obj="SlotRows", policy="me,f", size="0me,60f")

# ---- Vertical, measured on Serato DJ Pro at 1920 x 1080 (all sizes in px at that size)
V_TOP, V_HEAD, V_BODY = 43, 59, 250      # top bar; deck header; deck body
PW, PH, DISC = 207, 215, 183             # platter box under the transport row; the disc's diameter
DX, DY = 12, 15                          # where the disc sits in that box

# Serato colours the key by its Camelot number. Mixxx key numbers (1-12 major C..B, 13-24 minor) -> Camelot number
CAMELOT = {1: 8, 2: 3, 3: 10, 4: 5, 5: 12, 6: 7, 7: 2, 8: 9, 9: 4, 10: 11, 11: 6, 12: 1,
           13: 5, 14: 12, 15: 7, 16: 2, 17: 9, 18: 4, 19: 11, 20: 6, 21: 1, 22: 8, 23: 3, 24: 10}
KEY_HUES = {1: 162, 2: 120, 3: 80, 4: 50, 5: 30, 6: 10, 7: 340, 8: 310, 9: 275, 10: 245, 11: 215, 12: 188}

def key_colour(camelot):
    import colorsys
    r, g_, b = colorsys.hls_to_rgb(KEY_HUES[camelot] / 360, 0.58 if camelot not in (4, 5) else 0.5, 0.9)
    return "#%02x%02x%02x" % (round(r * 255), round(g_ * 255), round(b * 255))

def vkey(g):
    # one label per key, only the current key's is shown: that is how a skin colours the key (read-only)
    def one(k):
        key = ("<Key>" + tag("ObjectName", f"VKey{CAMELOT[k]}" if k else "VKey0") + tag("Group", g) + tag("Size", "64f,30f") +
               tag("SizePolicy", "f,f") + tag("Alignment", "right") + conn(f"{g},visual_key") + "</Key>")
        return group([key], obj="VOver", policy="f,f", size="64f,30f",
                     extra=conn(f"{g},visual_key", prop="visible", transform=f"<IsEqual>{k}</IsEqual>"))
    return group([one(k) for k in range(0, 25)], obj="VOver", policy="f,f", size="64f,30f")

def vheader(g, n, mirror):
    num = label(str(n), "DeckNum", size="27f,0me", align="center", policy="f,me")
    names = group([track_prop(g, "title", "VTitle"), track_prop(g, "artist", "VArtist")], layout="vertical",
                  obj="TrackNames", policy="me,me")
    repeat = button("Repeat", f"{g},repeat", obj="VRepeat", size="50f,18f", policy="f,f", tip="repeat")
    repcol = group([spacer(policy="f,me", size="1f,1me"), repeat, gap(1, 3)], layout="vertical", obj="VKeyCol", policy="f,me")
    keycol = group([vkey(g), spacer(policy="f,me", size="1f,1me")], layout="vertical", obj="VKeyCol", policy="f,me")
    bpm = ("<NumberBpm>" + tag("ObjectName", "VHeadBpm") + tag("Channel", str(n)) + tag("NumberOfDigits", "0") +
           tag("Alignment", "right") + tag("Size", "0min,30f") + conn(f"{g},file_bpm") + "</NumberBpm>")
    dur = track_prop(g, "durationTextCentiseconds", "VLength", policy="min,min")
    right = group([bpm, dur], layout="vertical", obj="VStats", policy="min,me", minsize="78,0")
    main = track_group(g, [names, repcol, keycol, right], obj="VHeader", policy="me,me")
    # Serato: edit grid, key tools. Here: move the beat grid to where you are; match the other deck's key
    tools = group([icon_button(f"{g},beats_translate_curpos", ["pencil"], obj="HeadTool", size="27f,28f", momentary=True,
                               tip="beats_translate_curpos"),
                   icon_button(f"{g},sync_key", ["piano"], obj="HeadTool", size="27f,28f", momentary=True, tip="sync_reset_key")],
                  layout="vertical", obj="VTools", policy="f,me")
    parts = [num, gap(4), main, gap(4), tools] if not mirror else [main, gap(4), tools, gap(4), num]
    return group(parts, obj="VHeadRow", policy="me,f", size=f"0me,{V_HEAD}f")

def vdisc(g, n):
    # Serato's platter: white disc, black ring, red needle, BPM / pitch / times written over it. Mixxx's own
    # platter is an OpenGL window that hides anything written over it, so the needle is a rotating image instead:
    # sir-otto-skin.js (loaded by the controller mappings) turns it, 33 1/3 rpm of track time.
    sk = f"[Skin],sirotto_d{n}"
    disc = group([], obj="VDisc", policy="me,me", extra=f'<BackPath scalemode="STRETCH">{P}img/vdisc.svg</BackPath>')
    knob = ("<KnobComposed>" + tag("ObjectName", "VNeedle") + tag("Size", f"{DISC}f,{DISC}f") + tag("SizePolicy", "f,f") +
            f"<Knob>{P}img/vdisc_needle.svg</Knob>" + tag("MinAngle", "0") + tag("MaxAngle", "360") +
            conn(f"{sk}_angle", from_widget=False) + "</KnobComposed>")
    needle = group([gap(1, DY), group([gap(DX), knob, spacer(policy="me,f", size="1me,1f")], obj="VOver", policy="me,f"),
                    spacer(policy="me,me")], layout="vertical", obj="VOver", policy="me,me")
    # BPM: big whole number, small decimal (from the script); Mixxx's plain BPM while no sir-otto controller runs
    split = group([spacer(policy="me,f", size="1me,1f"),
                   number(f"{sk}_bpm_int", "VBpmInt", size="0min,34f", policy="min,f", align="right"),
                   number(f"{sk}_bpm_dec", "VBpmDec", text=".%1", size="0min,34f", policy="min,f", align="left"),
                   spacer(policy="me,f", size="1me,1f")], obj="VOver", policy="me,f", size="0me,34f",
                  extra=conn("[Skin],sirotto_owner", prop="visible"))
    plain = ("<NumberBpm>" + tag("ObjectName", "VBpm") + tag("Channel", str(n)) + tag("NumberOfDigits", "1") +
             tag("Alignment", "center") + tag("Size", "0me,34f") + tag("SizePolicy", "me,f") + conn(f"{g},visual_bpm") +
             conn("[Skin],sirotto_owner", prop="visible", transform="<Not/>") + "</NumberBpm>")
    unit = label("BPM", "VBpmUnit", size="0me,9f", align="center", policy="me,f")
    pos = ("<NumberPos>" + tag("ObjectName", "VTimes") + tag("Channel", str(n)) + tag("Alignment", "center") +
           tag("Size", "150f,58f") + tag("SizePolicy", "f,f") + "</NumberPos>")
    posrow = group([spacer(policy="me,f", size="1me,1f"), pos, spacer(policy="me,f", size="1me,1f")], obj="VOver", policy="me,f")
    # centres (px from the top of the box): BPM 58, "BPM" 77, times 136 and 161
    texts = group([gap(1, 40), split, plain, unit, spacer(policy="me,me"), posrow, gap(1, PH - 120 - 58)],
                  layout="vertical", obj="VOver", policy="me,me")
    rate = ("<NumberRate>" + tag("ObjectName", "VRate") + tag("Channel", str(n)) + tag("NumberOfDigits", "1") +
            tag("Alignment", "right") + tag("Size", "0min,20f") + tag("SizePolicy", "min,f") + "</NumberRate>")
    pct = label("%", "VRate", size="0min,20f", policy="min,f")
    rng = ("<RateRange>" + tag("ObjectName", "VRange") + tag("Group", g) + tag("Display", "range") + tag("Alignment", "left") +
           tag("Size", "0min,20f") + tag("SizePolicy", "min,f") + conn(f"{g},rateRange") + "</RateRange>")
    pm = label("±", "VRange", size="0min,20f", policy="min,f")
    half = lambda kids, w: group([spacer(policy="me,f", size="1me,1f")] + kids + [spacer(policy="me,f", size="1me,1f")],
                                 obj="VOver", policy="f,f", size=f"{w}f,20f")
    # pitch centred 42 px left of the middle, range 41 px right of it (Serato: x 586 and 669, disc centre 628)
    prow = group([gap(22), half([rate, pct], 80), gap(18), half([pm, rng], 50), spacer(policy="me,f", size="1me,1f")],
                 obj="VOver", policy="me,f")
    pitch = group([gap(1, 84), prow, spacer(policy="me,me")], layout="vertical", obj="VOver", policy="me,me")
    keylock = icon_button(f"{g},keylock", ["note_g", "note_b"], tip="keylock")
    slip = icon_button(f"{g},slip_enabled", ["slip_g", "slip_b"], tip="slip_mode")
    censor = icon_button(f"{g},reverseroll", ["censor_g"], momentary=True, tip="reverse")
    eject = icon_button(f"{g},eject", ["eject_w"], momentary=True, tip="eject")
    top = group([keylock, spacer(policy="me,f", size="1me,1f"), slip], obj="VOver", policy="me,f")
    bot = group([censor, spacer(policy="me,f", size="1me,1f"), eject], obj="VOver", policy="me,f")
    icons = group([top, spacer(policy="me,me"), bot], layout="vertical", obj="VOver", policy="me,me")
    # Mixxx stacks the first child on top: icons and text first, then the needle, the disc underneath
    return track_group(g, [icons, pitch, texts, needle, disc], layout="stacked", obj="VDiscStack", policy="f,f", size=f"{PW}f,{PH}f")

def vdeck_block(g, n):
    start = icon_button(f"{g},start", ["prev_w"], obj="TransportBtn", momentary=True, size="30f,24f", tip="back_start")
    play = icon_button(f"{g},play", ["play_w", "play_b"], obj="PlayBtn", size="69f,24f", display=f"{g},play_indicator", tip="play_cue_set")
    modes = vc_shown(g, lambda by_menu: vc_cells(g, "28f,24f"))   # 3 x 28 + spacing: a gap stays before the transport buttons
    trans = group(modes + [spacer(policy="me,f", size="1me,1f"), start, gap(3), play], obj="VOver", policy="me,f", size="0me,24f")
    prog = ("<Overview>" + tag("ObjectName", "ProgressStrip") + tag("Size", "0me,4f") + tag("SizePolicy", "me,f") +
            tag("Group", g) + conn(f"{g},playposition") + tag("BgColor", "#111111") + tag("SignalColor", "#111111") +
            tag("SignalRGBLowColor", "#111111") + tag("SignalRGBMidColor", "#111111") + tag("SignalRGBHighColor", "#111111") +
            tag("PlayedOverlayColor", "#cfcfcf") + tag("PlayPosColor", "#ffffff") + "</Overview>")
    return group([trans, gap(1, 3), prog, gap(1, 4), vdisc(g, n)], layout="vertical", obj="VOver",
                 policy="f,f", size=f"{PW}f,{V_BODY}f")

def ring_knob(key, px, tip=None, obj="RingKnob"):
    # Serato's gain / master knob: a 270 degree ring, brighter up to the value
    return ("<KnobComposed>" + tag("ObjectName", obj) + (tag("TooltipId", tip) if tip else "") + tag("Size", f"{px}f,{px}f") +
            tag("SizePolicy", "f,f") + tag("MinAngle", "-135") + tag("MaxAngle", "135") + tag("ArcRadius", str(px / 2 - 5)) +
            tag("ArcThickness", "6") + tag("ArcBgThickness", "6") + tag("ArcColor", "#c8c8c8") + tag("ArcBgColor", "#5a5a5a") +
            conn(key) + "</KnobComposed>")

def vmeter(g):
    def vu(side):
        return ("<VuMeter>" + tag("ObjectName", "DeckVu") + tag("Size", "11f,0me") + tag("SizePolicy", "f,me") +
                f"<PathBack scalemode=\"STRETCH\">{P}img/vu_back.png</PathBack><PathVu scalemode=\"STRETCH\">{P}img/vu_front.png</PathVu>" +
                tag("Horizontal", "false") + tag("PeakHoldSize", "4") + tag("PeakHoldTime", "600") +
                tag("PeakFallTime", "60") + tag("PeakFallStep", "2") + conn(f"{g},vu_meter_{side}") + "</VuMeter>")
    meters = group([spacer(policy="me,me"), vu("left"), gap(4), vu("right"), spacer(policy="me,me")], obj="VOver", policy="me,me")
    return group([gap(1, 2), ring_knob(f"{g},pregain", 36, tip="pregain"), gap(1, 8), meters], layout="vertical", obj="VOver",
                 policy="f,me", size="36f,0me")

def manual_loops(g):
    r = [button(t, f"{g},{k}", obj="LoopBtn", states=1 if not d else 2, momentary=not d, display=d, policy="me,me") for t, k, d in
         [("In", "loop_in", None), ("Out", "loop_out", None), ("Reloop", "reloop_toggle", None),
          ("Loop", "beatloop_activate", f"{g},loop_enabled")]]
    return group(r, obj="CueRow", policy="me,f", size="0me,59f")

def vpads(g, n):
    sk = f"[Skin],sirotto_d{n}"
    cues = group([hotcue_grid(g, bar=22), gap(1, 2), saved_loops(g), gap(1, 8), loop_grid(g, size="0me,57f")],
                 layout="vertical", obj="VOver", policy="me,me", attrs=f' trigger="{sk}_tab_cue"')
    slots = group([group([saved_loop(g, r * 2 + c + 1) for c in range(2)], obj="CueRow", policy="me,me") for r in range(4)],
                  layout="vertical", obj="SlotRows", policy="me,me")
    loops = group([manual_loops(g), gap(1, 3), slots, gap(1, 8), loop_grid(g, size="0me,57f")],
                  layout="vertical", obj="VOver", policy="me,me", attrs=f' trigger="{sk}_tab_loop"')
    return (f'<WidgetStack currentpage="{sk}_tab" persist="true">' + tag("ObjectName", "VPadStack") + tag("SizePolicy", "me,me") +
            "<Children>" + cues + loops + "</Children></WidgetStack>")

def vtabs(n):
    sk = f"[Skin],sirotto_d{n}"
    return group([icon_button(f"{sk}_tab_cue", ["tabcue_w", "tabcue_w"], obj="VTab", size="27f,59f"), gap(1, 3),
                  icon_button(f"{sk}_tab_loop", ["tabloop_g", "tabloop_w"], obj="VTab", size="27f,60f"),
                  spacer(policy="f,me", size="1f,1me")], layout="vertical", obj="VOver", policy="f,me", size="27f,0me")

def vert_deck(n, mirror):
    g = f"[Channel{n}]"
    body = [vtabs(n), gap(4), vpads(g, n), gap(21), vdeck_block(g, n), gap(13), vmeter(g), gap(3)]
    body = group(body if not mirror else list(reversed(body)), obj="VOver", policy="me,f", size=f"0me,{V_BODY}f")
    return group([vheader(g, n, mirror), gap(1, 14), body], layout="vertical", obj=f"VDeck{n}", policy="me,me")

def vwaves_with_overviews():
    return group([overview_v("[Channel1]", 1), gap(2), waveform(1, True), group([], obj="BeatMatchStrip", policy="f,me", size="58f,0me"),
                  waveform(2, True), gap(2), overview_v("[Channel2]", 2)], obj="HorWaves", policy="me,me")

def layout_vertical():
    center = group([vwaves_with_overviews()], obj="VCenter", policy="f,me", size="338f,0me")
    return group([vert_deck(1, False), center, vert_deck(2, True)], obj="LayoutVer", policy="me,f", size=f"0me,{6 + V_HEAD + 14 + V_BODY + 13}f",
                 extra=visible_in("ver"))

def layout_horizontal(vertical=False):
    heads = group([hor_top("[Channel1]", 1), hor_top("[Channel2]", 2)], obj="HorHeads", policy="me,f")
    middle = group([hor_side("[Channel1]", 1, False), vwaves() if vertical else waves("HorWaves", None),
                    hor_side("[Channel2]", 2, True)],
                   obj="HorMiddle", policy="me,f", size="0me,360f" if vertical else "0me,280f")
    lowers = group([group([deck_lower("[Channel1]", False)], obj="HorLower1", policy="me,f", size="0me,104f"),
                    group([deck_lower("[Channel2]", True)], obj="HorLower2", policy="me,f", size="0me,104f")],
                   obj="HorLowers", policy="me,f")
    return group([heads, middle, lowers], layout="vertical", obj="LayoutVer" if vertical else "LayoutHor",
                 policy="me,f", extra=visible_in("ver" if vertical else "hor"))

# ---- Library: one slim strip per deck, the rest is library
def mini_deck(n, mirror):
    g = f"[Channel{n}]"
    names = group([track_prop(g, "title", "MiniTitle"), track_prop(g, "artist", "TrackArtist")],
                  layout="vertical", obj="TrackNames", policy="me,min")
    bpm = ("<NumberBpm>" + tag("ObjectName", "MiniBpm") + tag("Channel", str(n)) + tag("NumberOfDigits", "1") +
           tag("Alignment", "center") + conn(f"{g},visual_bpm") + "</NumberBpm>")
    pos = ("<NumberPos>" + tag("ObjectName", "MiniTime") + tag("Channel", str(n)) + tag("Alignment", "center") +
           "</NumberPos>")
    key = ("<Key>" + tag("ObjectName", "KeyBox") + tag("Group", g) + tag("Size", "44f,20f") +
           tag("Alignment", "center") + conn(f"{g},visual_key") + "</Key>")
    play = button("▶", f"{g},play", obj="PlayBtn", size="34f,22f", policy="f,f", texts=["▶", "❚❚"],
                  display=f"{g},play_indicator")
    sync = button("SYNC", f"{g},sync_enabled", obj="SyncBtn", size="48f,22f", policy="f,f")
    top = track_group(g, [label(str(n), "DeckBadge", size="24f,24f", align="center"), names,
                 group([bpm, pos], layout="vertical", obj="MiniStats", policy="min,min"), key, sync, play],
                obj="MiniTop", policy="me,min")
    return group([top, overview(g, n)], layout="vertical", obj=f"MiniDeck{n}", policy="me,f")

def layout_library():
    return group([mini_deck(1, False), mini_deck(2, True)], obj="MiniRow", policy="me,f", extra=visible_in("lib"))

FX_BEATS = ["1/16", "1/8", "1/4", "1/2", "3/4", "1", "2", "4", "8", "16", "32"]   # = SIROTTO.BEATS (sir-otto-skin.js)

def arc_knob(inner, size=38):
    # Serato's FX knob: grey cap with a white pointer, inside a white 270 degree ring
    return (tag("Size", f"{size}f,{size}f") + tag("SizePolicy", "f,f") +
            f"<Knob>{P}img/fxknob_indicator.svg</Knob><BackPath>{P}img/fxknob_bg.svg</BackPath>" +
            tag("MinAngle", "-135") + tag("MaxAngle", "135") + tag("ArcRadius", str(size / 2 - 2.5)) +
            tag("ArcThickness", "3") + tag("ArcBgThickness", "3") + tag("ArcColor", "#ffffff") +
            tag("ArcBgColor", "#ffffff") + inner)

def fx_unit(u):
    grp = f"[EffectRack1_EffectUnit{u}]"
    assign = []
    for t, k in (("1", "[Channel1]"), ("2", "[Channel2]"), ("M", "[MasterOutput]")):
        assign += [gap(3), button(t, f"{grp},group_{k}_enable", obj="FxAssign", size="22f,22f", policy="f,f")]
    first = [icon_button("[Skin],sirotto_fx", ["collapse_w", "collapse_w"], obj="FxCollapse", size="38f,30f")] if u == 1 else []
    head = group(first + [spacer(policy="me,f", size="1me,1f"), label("CHANNEL", "FxLabel", size="64f,22f", align="right")] + assign,
                 obj="VOver", policy="me,f", size="0me,30f")
    slots = []
    for e in (1, 2, 3):
        eg = f"[EffectRack1_EffectUnit{u}_Effect{e}]"
        sel = ("<EffectSelector>" + tag("ObjectName", "FxSelect") + tag("Size", "0me,30f") + tag("SizePolicy", "me,f") +
               tag("EffectRack", "1") + tag("EffectUnit", str(u)) + tag("Effect", str(e)) + "</EffectSelector>")
        on = button("ON", f"{eg},enabled", obj="FxOn", size="0me,30f", policy="me,f")
        knob = ("<EffectMetaKnob>" + tag("ObjectName", "FxKnob") + arc_knob(tag("EffectUnit", str(u)) + tag("Effect", str(e)) +
                conn(f"{eg},meta")) + "</EffectMetaKnob>")
        row = group([on, gap(20), knob], obj="VOver", policy="me,f", size="0me,38f")
        slots += [group([sel, gap(1, 5), row], layout="vertical", obj="VOver", policy="me,f"), gap(30)]
    stack = (f'<WidgetStack currentpage="[Skin],sirotto_fx{u}_beats" persist="true">' + tag("ObjectName", "FxBeatsStack") +
             tag("Size", "0me,30f") + tag("SizePolicy", "me,f") + "<Children>" +
             "".join(label(t, "FxBeats", align="center", policy="me,me") for t in FX_BEATS) + "</Children></WidgetStack>")
    down = icon_button(f"[Skin],sirotto_fx{u}_beats_down", ["fxchev_l"], obj="FxArrow", momentary=True, size="20f,30f")
    up = icon_button(f"[Skin],sirotto_fx{u}_beats_up", ["fxchev_r"], obj="FxArrow", momentary=True, size="20f,30f")
    beats = group([down, stack, up], obj="VOver", policy="me,f", size="0me,30f")
    mix = "<KnobComposed>" + tag("ObjectName", "FxKnob") + tag("TooltipId", "EffectUnit_mix") + arc_knob(conn(f"{grp},mix")) + "</KnobComposed>"
    wet = group([label("WET", "FxWet", size="0me,30f", align="center", policy="me,f"), gap(4), mix],
                obj="VOver", policy="me,f", size="0me,38f")
    side = group([beats, gap(1, 5), wet], layout="vertical", obj="VOver", policy="f,f", size="100f,73f")
    body = group(slots + [side], obj="VOver", policy="me,f")
    return group([head, gap(1, 7), body], layout="vertical", obj=f"FxUnit{u}", policy="me,f")

def fx_panel():
    return group([fx_unit(1), fx_unit(2)], obj="FxPanel", policy="me,f", size="0me,124f",
                 extra=conn("[Skin],sirotto_fx", prop="visible"))

def mode_switch():
    # hidden radio: the stack keeps exactly one of the trigger controls at 1
    stack = ('<WidgetStack currentpage="[Skin],sirotto_mode" persist="true">' + tag("ObjectName", "ModeStack") +
             tag("Size", "0f,0f") + "<Children>" +
             "".join(f'<WidgetGroup trigger="[Skin],sirotto_mode_{m}">' + tag("Size", "0f,0f") + "<Children/></WidgetGroup>"
                     for m, _ in MODES) + "</Children></WidgetStack>")
    btns = [button(txt.capitalize(), f"[Skin],sirotto_mode_{m}", obj="ModeBtn", size=f"{len(txt)*7+20}f,25f", policy="f,f")
            for m, txt in MODES]
    return group([stack] + btns, obj="ModeSwitch", policy="min,min")

def topbar():
    rec = button("REC", "[Recording],toggle_recording", obj="TopBtn", size="40f,25f", policy="f,f",
                 display="[Recording],status")
    quant = ("<PushButton>" + tag("ObjectName", "TopBtn") + tag("TooltipId", "quantize") + tag("Size", "40f,25f") + tag("NumberStates", "2") +
             "<State><Number>0</Number><Text>Q</Text></State><State><Number>1</Number><Text>Q</Text></State>" +
             conn("[Channel1],quantize", button="LeftButton") + conn("[Channel2],quantize", button="LeftButton") +
             "</PushButton>")
    # where Serato shows its logo: the graffiti pieces (art/tag-*.svg, drawn by tools/gen_tag.py). "SIR-OTTO" over the
    # middle of the window, "by SOUL REBEL" at the right. The left side of the bar is TAG_SHIFT wider than the right
    # side, so the signature and the gap after it take up exactly that much.
    def piece(name, th):
        w = round(th * tag_aspect(name))
        return w, group([], obj="TagArt", policy="f,f", size=f"{w}f,{th}f",
                        extra=f'<BackPath scalemode="STRETCH_ASPECT">{P}img/{name}.svg</BackPath>')
    _, art = piece("tag-title", V_TOP - 2)
    sw, sig = piece("tag-signature", SIGNATURE_H)
    # Four equal springs: two left of the name, one each side of the signature. With the fixed gaps that makes the
    # space right of the name TAG_SHIFT wider than the space left of it (name in the middle of the window), and
    # puts the signature half way between the name and the controls at the right.
    spring = spacer(policy="me,f", size="1me,1f")
    g = max(TAG_SHIFT - sw, 2)
    # (+7 / -7: the "Master" label at the right starts with that much empty space of its own)
    logo = group([spring, spring, art, gap(g // 2 + 7, 1), spring, sig, spring, gap(g - g // 2 - 7, 1)],
                 obj="VOver", policy="me,min")
    master_lbl = label("Master", "TopLabel", size="46f,25f", align="right")
    clock = "<Time>" + tag("ObjectName", "Clock") + tag("Size", "62f,18f") + "</Time>"
    cpu = ("<VuMeter>" + tag("ObjectName", "CpuMeter") + tag("Size", "62f,4f") +
           f"<PathBack scalemode=\"STRETCH\">{P}img/cpu_back.png</PathBack><PathVu scalemode=\"STRETCH\">{P}img/cpu_front.png</PathVu>" +
           tag("Horizontal", "true") + conn("[App],audio_latency_usage") + "</VuMeter>")
    mvu = ("<VuMeter>" + tag("ObjectName", "MasterVu") + tag("Size", "100f,14f") +
           f"<PathBack scalemode=\"STRETCH\">{P}img/mvu_back.png</PathBack><PathVu scalemode=\"STRETCH\">{P}img/mvu_front.png</PathVu>" +
           tag("Horizontal", "true") + tag("PeakHoldSize", "3") + tag("PeakHoldTime", "500") +
           tag("PeakFallTime", "50") + tag("PeakFallStep", "2") + conn("[Main],vu_meter") + "</VuMeter>")
    # Serato's settings gear: Mixxx has no control for Preferences, so the gear sets [Skin],sirotto_prefs;
    # the controller mapping logs it and the sir-otto launcher presses Ctrl+P (tools/../README)
    gear = icon_button("[Skin],sirotto_prefs", ["gear_w"], obj="GearBtn", momentary=True, size="28f,25f")
    right = group([master_lbl, gap(8), mvu, gap(26), ring_knob("[Master],gain", 28, tip="main_gain"), gap(30), gear, gap(6)],
                  obj="TopRight", policy="min,min")
    left = group([group([clock, cpu], layout="vertical", obj="ClockBox", policy="f,min"), gap(14),
                  mode_switch(), gap(20), quant, gap(20), rec, gap(3),
                  button("FX", "[Skin],sirotto_fx", obj="TopBtn", size="40f,25f", policy="f,f")], obj="TopLeft", policy="min,min")
    return group([left, logo, right], obj="TopBar", policy="me,f", size=f"0me,{V_TOP}f")

def library():
    fs_minus = button("A−", "[Library],font_size_decrement", obj="TopBtn", states=1, momentary=True, size="28f,22f", policy="f,f")
    fs_plus = button("A+", "[Library],font_size_increment", obj="TopBtn", states=1, momentary=True, size="28f,22f", policy="f,f")
    search = group([fs_minus, fs_plus, spacer(policy="me,f", size="1me,1f"), "<SearchBox>" + tag("ObjectName", "Search") +
                    tag("Size", "300f,24f") + "</SearchBox>"], obj="LibToolbar", policy="me,f", size="0me,32f")
    table = group([search, "<Library>" + tag("ShowButtonText", "true") +
                   tag("TrackTableBackgroundColorOpacity", "0.25") + "</Library>"],
                  layout="vertical", obj="LibRight", policy="me,me")
    side = group(["<LibrarySidebar></LibrarySidebar>"], layout="vertical", obj="LibSide", policy="min,me", minsize="160,0")
    split = ("<Splitter>" + tag("ObjectName", "LibSplitter") + tag("SizePolicy", "me,me") +
             tag("SplitSizes", "1,6") + tag("SplitSizesConfigKey", "[Skin],sirotto_lib_split") +
             tag("Collapsible", "0,0") + "<Children>" + side + table + "</Children></Splitter>")
    return group([split], obj="LibraryBox", policy="me,me")

def skin_xml():
    body = group([topbar(), layout_vertical(), layout_horizontal(), layout_extended(), layout_library(), fx_panel(), library()],
                 layout="vertical", obj="Root", policy="me,me")
    attrs = "".join(f'<attribute config_key="{k}">{v}</attribute>' for k, v in [
        ("[App],num_decks", "2"), ("[Controls],ShowDurationRemaining", "2"),
        ("[Skin],show_maximized_library", "0")])
    attrs += '<attribute config_key="[Skin],sirotto_fx" persist="true">0</attribute>'
    attrs += '<attribute config_key="[Skin],sirotto_prefs">0</attribute>'
    attrs += '<attribute config_key="[Skin],sirotto_owner">0</attribute>'
    demo = os.environ.get("SIROTTO_DEMO")   # render check without a controller: what the script would have set
    for n in (1, 2):   # platter needle + split BPM (set by sir-otto-skin.js); which pad page each deck shows
        attrs += f'<attribute config_key="[Skin],sirotto_d{n}_angle">{0.07 * n if demo else 0}</attribute>'
        attrs += f'<attribute config_key="[Skin],sirotto_d{n}_bpm_int">{66 if demo else 0}</attribute>'
        attrs += f'<attribute config_key="[Skin],sirotto_d{n}_bpm_dec">{3 if demo else 0}</attribute>'
    if demo:
        attrs = attrs.replace('<attribute config_key="[Skin],sirotto_owner">0<', '<attribute config_key="[Skin],sirotto_owner">9<')
    for u in (1, 2):   # FX beats per unit: index into FX_BEATS, default 2 beats; arrows stepped by sir-otto-skin.js
        attrs += f'<attribute config_key="[Skin],sirotto_fx{u}_beats" persist="true">6</attribute>'
        attrs += f'<attribute config_key="[Skin],sirotto_fx{u}_beats_up">0</attribute>'
        attrs += f'<attribute config_key="[Skin],sirotto_fx{u}_beats_down">0</attribute>'
    return ('<!DOCTYPE skin>\n<skin>\n<manifest>' + tag("title", "sir-otto (Serato style)") +
            tag("author", "sir-otto project; tested by DJ Soul Rebel") + tag("version", "0.8") +
            tag("description", "Serato DJ Pro look for Mixxx 2.5 with Serato's display modes: Vertical, Horizontal, Extended, Library.") +
            tag("language", "en") + tag("license", "GPL-2.0-or-later") + "<attributes>" + attrs + "</attributes></manifest>\n" +
            tag("ObjectName", "Mixxx") + f"<Style src=\"{P}style.qss\"/>" +
            tag("MinimumSize", "1280,720") + tag("SizePolicy", "me,me") + tag("Layout", "vertical") +
            "<Children>" + body + "</Children>\n</skin>\n")

# ---------------------------------------------------------------- images
def svgs():
    red = T["red"]
    return {
        "vdeck_bg.svg": f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">
  <rect width="200" height="200" fill="{T['panel']}"/>
  <circle cx="100" cy="100" r="99" fill="#000000"/>
  <circle cx="100" cy="100" r="90" fill="#3a3a3a"/>
  <circle cx="100" cy="100" r="84" fill="#ffffff"/>
</svg>''',
        "vdisc.svg": f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {PW} {PH}">
  <circle cx="{DX + DISC / 2}" cy="{DY + DISC / 2}" r="{DISC / 2}" fill="#000000"/>
  <circle cx="{DX + DISC / 2}" cy="{DY + DISC / 2}" r="{DISC / 2 - 11.5}" fill="#ffffff"/>
</svg>""",
        "vdisc_needle.svg": f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {DISC} {DISC}">
  <rect x="{DISC / 2 - 6.25}" y="0" width="12.5" height="{DISC / 2}" fill="#c02626"/>
  <circle cx="{DISC / 2}" cy="{DISC / 2}" r="11" fill="#a9a9a9"/>
</svg>""",
        "fxknob_bg.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 38 38"><circle cx="19" cy="19" r="12.5" fill="#666666"/></svg>""",
        "fxknob_indicator.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 38 38"><rect x="18" y="7" width="2" height="9" fill="#ffffff"/></svg>""",
        "drop.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 6"><path d="M0 0.5 h9 l-4.5 5 z" fill="#ffffff"/></svg>""",
        "vdeck_marker.svg": f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">
  <rect x="94" y="10" width="12" height="90" fill="{red}"/>
  <circle cx="100" cy="100" r="9" fill="#9a9a9a"/>
</svg>''',
        "vdeck_ghost.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">
  <rect x="94" y="10" width="12" height="90" fill="#888888" fill-opacity="0.45"/>
</svg>''',
        "knob_bg.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">
  <circle cx="20" cy="20" r="18" fill="#1c1c1c" stroke="#3a3a3a" stroke-width="2"/>
</svg>''',
        "knob_indicator.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">
  <rect x="18.5" y="3" width="3" height="13" rx="1.5" fill="#ffffff"/>
</svg>''',
        "pitch_track.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 22 120" preserveAspectRatio="none">
  <rect x="0" y="0" width="22" height="120" fill="#0a0a0a" stroke="#2c2c2c"/>
  <rect x="10" y="4" width="2" height="112" fill="#3a3a3a"/>
  <rect x="4" y="59.5" width="14" height="1" fill="#6a6a6a"/>
</svg>''',
        "pitch_handle.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 22 12">
  <rect x="1" y="1" width="20" height="10" rx="1" fill="#101010" stroke="#555555"/>
  <rect x="2" y="5" width="18" height="2" fill="#ffffff"/>
</svg>''',
        "vu_back.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 11 204" preserveAspectRatio="none"><rect width="11" height="204" fill="#262626"/>' +
            "".join(f'<rect x="0" y="{y}" width="11" height="3" fill="#323232"/>' for y in range(0, 204, 4)) + "</svg>",
        "vu_front.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 11 204" preserveAspectRatio="none"><rect width="11" height="204" fill="#262626"/>' +
            "".join(f'<rect x="0" y="{y}" width="11" height="3" fill="{"#e8322a" if y < 16 else "#e8c62a" if y < 44 else "#2fbf3a"}"/>'
                    for y in range(0, 204, 4)) + "</svg>",
        "mvu_back.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 10" preserveAspectRatio="none"><rect width="80" height="10" fill="#333333"/>' +
            "".join(f'<rect x="{x}" y="0" width="1" height="10" fill="#222222"/>' for x in range(2, 80, 3)) + "</svg>",
        "mvu_front.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 10" preserveAspectRatio="none"><defs><linearGradient id="g">' +
            '<stop offset="0" stop-color="#8a8a8a"/><stop offset="0.8" stop-color="#d0d0d0"/><stop offset="1" stop-color="#e8322a"/></linearGradient></defs>' +
            '<rect width="80" height="10" fill="url(#g)"/>' +
            "".join(f'<rect x="{x}" y="0" width="1" height="10" fill="#222222"/>' for x in range(2, 80, 3)) + "</svg>",
        "crate.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">
  <path d="M8 1.5 L14 4.5 L8 7.5 L2 4.5 Z" fill="#f2a33a"/><path d="M2 4.5 L8 7.5 L8 14.5 L2 11.5 Z" fill="#d9822b"/>
  <path d="M14 4.5 L8 7.5 L8 14.5 L14 11.5 Z" fill="#b86a1e"/></svg>''',
        "cpu_back.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 4" preserveAspectRatio="none"><rect width="40" height="4" fill="#1a1a1a"/></svg>',
        "cpu_front.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 4" preserveAspectRatio="none"><rect width="40" height="4" fill="#2fbf3a"/></svg>',
    }

ART = os.path.join(HERE, "..", "art")
LOCAL_ART = os.path.join(HERE, "..", "..", "..", "local", "art")
TAG_SHIFT = 292
SIGNATURE_H = 32                         # the signature is smaller than the name

def art_files():
    """Finished artwork, name -> path. In a local build, a file in local/art/ wins over the one in art/."""
    files = {n: os.path.join(ART, n) for n in sorted(os.listdir(ART)) if n.endswith(".svg")}
    if LOCAL and os.path.isdir(LOCAL_ART):
        files.update({n: os.path.join(LOCAL_ART, n) for n in sorted(os.listdir(LOCAL_ART)) if n.endswith(".svg")})
    return files

def tag_aspect(name):
    vb = re.search(r'viewBox="0 0 ([0-9.]+) ([0-9.]+)"', open(art_files()[name + ".svg"]).read(600))
    return float(vb.group(1)) / float(vb.group(2))

def icons():
    """Button icons, drawn here (no Serato artwork): name -> (width, height, body with {c} for the colour)."""
    shapes = {
        "cueplay": (CUE_ICON_W, 16, '<path d="M8 2.5 l9.5 5.5 l-9.5 5.5 z" fill="{c}"/>'),
        "addloop": (38, 26, '<g transform="translate(0,-1)"><path d="M9 14 h7 M12.5 10.5 v7" stroke="{c}" stroke-width="1.8" fill="none"/>'
                            '<path d="M20 14 a5.5 5.5 0 0 1 9.4 -3.9 M31 14 a5.5 5.5 0 0 1 -9.4 3.9" stroke="{c}" stroke-width="1.8" fill="none"/>'
                            '<path d="M30.9 6.6 v4.2 h-4.2 z M20.1 21.4 v-4.2 h4.2 z" fill="{c}"/></g>'),
        "chev_l": (25, 57, '<path d="M15.5 22 l-7 6.5 l7 6.5" stroke="{c}" stroke-width="3" fill="none"/>'),
        "chev_r": (25, 57, '<path d="M9.5 22 l7 6.5 l-7 6.5" stroke="{c}" stroke-width="3" fill="none"/>'),
        "fxchev_l": (20, 30, '<path d="M12.5 9.5 l-6 5.5 l6 5.5" stroke="{c}" stroke-width="3" fill="none"/>'),
        "fxchev_r": (20, 30, '<path d="M7.5 9.5 l6 5.5 l-6 5.5" stroke="{c}" stroke-width="3" fill="none"/>'),
        "collapse": (38, 30, '<path d="M9.5 19.5 l9.5 -8.5 l9.5 8.5" stroke="{c}" stroke-width="4.5" fill="none"/>'),
        "pencil": (27, 28, '<path d="M7.5 21 l1.3 -4.9 l8.6 -8.6 l3.6 3.6 l-8.6 8.6 z" fill="{c}"/>'),
        "piano": (27, 28, '<rect x="6" y="8" width="15" height="13" rx="1" fill="{c}"/><path d="M9.6 8 h2.6 v7.5 h-2.6 z M14.8 8 h2.6 v7.5 '
                          'h-2.6 z" fill="#000000"/><path d="M10.9 15.5 v5.5 M16.1 15.5 v5.5" stroke="#000000" stroke-width="0.9"/>'),
        "note": (28, 28, '<circle cx="10.5" cy="19.5" r="4.3" fill="{c}"/><path d="M12.3 5.5 h9.2 v3 h-6.4 v11 h-2.8 z" fill="{c}"/>'),
        "slip": (28, 28, '<path d="M4 9 h12.5 l-6.25 10.5 z" fill="{c}"/><path d="M12 9 h12.5 l-6.25 10.5 z" fill="{c}" fill-opacity="0.55"/>'),
        "censor": (28, 28, '<circle cx="14" cy="14" r="7.2" stroke="{c}" stroke-width="2" fill="none" stroke-dasharray="15 3 2 3 2 3 2 3"/>'
                           '<path d="M10.5 17.5 l7 -7 M17.8 14.6 v-4.4 h-4.4" stroke="{c}" stroke-width="2" fill="none"/>'),
        "eject": (28, 28, '<path d="M14 6.5 l7.5 9.5 h-15 z" fill="{c}"/><rect x="6.5" y="18.5" width="15" height="3" fill="{c}"/>'),
        "prev": (30, 24, '<rect x="9.5" y="7" width="2.8" height="10" fill="{c}"/><path d="M21 7 v10 l-8 -5 z" fill="{c}"/>'),
        "play": (69, 24, '<path d="M30.5 6.5 l9.5 5.5 l-9.5 5.5 z" fill="{c}"/>'),
        "tabcue": (27, 59, '<path d="M7 21 q0 -1.5 1.5 -1.5 h10 q1.5 0 1.5 1.5 v9.5 l-6.5 4.5 l-6.5 -4.5 z" fill="{c}"/>'),
        "tabloop": (27, 60, '<path d="M7.3 30 a6.2 6.2 0 0 1 10.6 -4.4 M19.7 30 a6.2 6.2 0 0 1 -10.6 4.4" stroke="{c}" stroke-width="2.3" fill="none"/>'
                            '<path d="M20.3 21.6 v5.2 h-5.2 z M6.7 38.4 v-5.2 h5.2 z" fill="{c}"/>'),
        "quant": (40, 25, '<circle cx="19.5" cy="12" r="5.6" stroke="{c}" stroke-width="2.3" fill="none"/>'
                          '<path d="M22.3 14.8 l4.2 4.2" stroke="{c}" stroke-width="2.3"/>'),
        "plus": (22, 22, '<path d="M4 11 h14 M11 4 v14" stroke="{c}" stroke-width="1.6" fill="none"/>'),
        "gear": (28, 25, '<circle cx="14" cy="12.5" r="7" stroke="{c}" stroke-width="4" fill="none" stroke-dasharray="2.75 2.75"/>'
                         '<circle cx="14" cy="12.5" r="6" fill="{c}"/><circle cx="14" cy="12.5" r="2.6" fill="#222222"/>'),
    }
    colours = {"w": "#ffffff", "g": "#a9a9a9", "b": "#3d9fe6"}
    plain = {"cueplay": "#ffffff", "addloop": "#454545", "chev_l": "#ffffff", "chev_r": "#ffffff", "fxchev_l": "#ffffff",
             "fxchev_r": "#ffffff", "plus": "#6a6a6a", "pencil": "#d0d0d0", "piano": "#d0d0d0"}
    out = {}
    for name, (w, h, body) in shapes.items():
        for suffix, c in ([("", plain[name])] if name in plain else [("_" + k, v) for k, v in colours.items()]):
            out[f"ic_{name}{suffix}.svg"] = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">' +
                                              body.replace("{c}", c) + "</svg>")
    return out

# ---------------------------------------------------------------- stylesheet
def qss():
    t = T
    return f"""
/* sir-otto: Serato DJ Pro look. Generated by tools/gen_skin.py, do not edit here. */
* {{ font-family: {t['font']}; color: {t['text']}; }}
#Mixxx, #Root {{ background-color: {t['win']}; }}
#Spacer {{ background: transparent; }}
#VirtualDeck {{ background-color: {t['panel']}; }}

/* top bar */
#TopBar {{ background-color: {t['top']}; padding: 0 9px; qproperty-layoutSpacing: 0; }}
#ClockBox {{ background-color: transparent; qproperty-layoutSpacing: 2; padding: 0; }}
#TopLeft, #TopRight {{ qproperty-layoutSpacing: 0; }}
#Logo {{ font-size: 15px; font-weight: bold; color: #ffffff; letter-spacing: 1px; }}
#TopLabel {{ font-size: 11px; color: {t['dim']}; }}
#Clock {{ font-size: 14px; color: #9a9a9a; qproperty-alignment: 'AlignHCenter | AlignVCenter'; }}
#TopBtn {{ font-size: 12px; background-color: #000000; border: none; border-radius: 3px; color: #cfcfcf; }}
#ModeSwitch {{ qproperty-layoutSpacing: 3; }}
#ModeBtn {{ font-size: 12px; background-color: #000000; border: none; border-radius: 3px; color: #cfcfcf; }}
#ModeBtn[displayValue="1"] {{ background-color: {t['blue']}; color: #ffffff; }}
#TopBtn[displayValue="1"] {{ background-color: {t['blue']}; color: #ffffff; }}

/* decks */
#DeckRow {{ background-color: {t['bg']}; qproperty-layoutSpacing: 4; padding: 4px 4px 2px 4px; }}
#Deck1, #Deck2 {{ background-color: {t['panel']}; border: 1px solid {t['deckline']}; qproperty-layoutSpacing: 4; padding: 3px; }}
#BadgeCol, #PitchCol, #NudgeCol, #DeckMain, #DeckLower, #DeckControls, #VDeckCol, #GainCol, #TabCol, #DeckInfo {{ qproperty-layoutSpacing: 3; }}
#DeckBadge {{ background-color: {t['blue']}; color: #ffffff; font-size: 16px; font-weight: bold; }}
#DeckMode {{ background-color: {t['blue']}; color: #ffffff; font-size: 9px; font-weight: bold; border: none; }}
#DeckMode:hover {{ background-color: {t['blue']}; }}
#DeckModeOff {{ background-color: #000000; color: #9a9a9a; font-size: 9px; font-weight: bold; border: none; }}
#VcWrap {{ background-color: transparent; qproperty-layoutSpacing: 3; padding: 0; margin: 0; border: none; }}
#VcBtn {{ background-color: #000000; color: #9a9a9a; font-size: 11px; font-weight: bold; border: none; border-radius: 2px; }}
#VcLit {{ background-color: {t['blue']}; color: #ffffff; font-size: 11px; font-weight: bold; border-radius: 2px;
  qproperty-alignment: 'AlignHCenter | AlignVCenter'; }}
#DeckHeader {{ background-color: #000000; padding: 2px 6px; qproperty-layoutSpacing: 8; }}
#TrackTitle {{ font-size: 17px; color: #ffffff; }}
#TrackArtist {{ font-size: 12px; color: #cfcfcf; }}
#OrigBpm {{ font-size: 15px; color: #ffffff; }}
#TrackDuration {{ font-size: 13px; color: #ffffff; qproperty-alignment: 'AlignRight | AlignVCenter'; }}
#KeyBox {{ font-size: 14px; font-weight: bold; color: {t['pink']}; background-color: #000000; border: 1px solid #3a3a3a; }}
#KeylockBtn {{ font-size: 13px; background-color: {t['btn']}; border: 1px solid {t['btnline']}; color: {t['dim']}; }}
#KeylockBtn[displayValue="1"] {{ color: {t['bluetext']}; border-color: {t['blue']}; }}
#TrackOverview {{ border: none; }}

/* hot cue pads */
#CueGrid {{ qproperty-layoutSpacing: 3; }}
#CueRow {{ qproperty-layoutSpacing: 4; }}
#CuePadBox {{ background-color: #000000; border: none; }}
#CuePadBox[highlight="0"] {{ background-color: #111111; background-image: url(skin:img/ic_plus.svg); background-position: center; background-repeat: no-repeat; }}
#CuePad, #CuePadFill {{ background-color: transparent; border: none; color: #c8c8c8; font-size: 14px; }}
#CuePad:hover, #CuePadFill:hover {{ background-color: transparent; color: #ffffff; }}
#CueStrip {{ background-color: transparent; border: none; }}
#CueStripRow {{ background-color: transparent; }}
#TabIcon {{ background-color: {t['blue']}; color: #ffffff; font-size: 10px; }}

/* transport / sync / loops */
#TransportRow, #LoopBox, #LoopRow, #LoopGrid {{ qproperty-layoutSpacing: 3; }}
#SyncOff {{ background-color: {t['btn']}; border: 1px solid {t['btnline']}; font-size: 10px; color: {t['dim']}; }}
#SyncBtn {{ background-color: {t['btn']}; border: 1px solid {t['btnline']}; font-size: 11px; font-weight: bold; color: #d0d0d0; }}
#SyncBtn[displayValue="1"] {{ background-color: {t['blue']}; border-color: {t['blue']}; color: #ffffff; }}
#TransportBtn, #PlayBtn {{ background-color: #000000; border: none; border-radius: 2px; font-size: 12px; color: #ffffff; }}
#PlayBtn[displayValue="1"] {{ color: {t['bluetext']}; }}
#LoopBtn {{ background-color: #000000; border: none; font-size: 15px; color: #cfcfcf; }}
#LoopBtn[displayValue="1"] {{ color: {t['bluetext']}; }}
#LoopArrow {{ background-color: #000000; border: none; border-radius: 2px; }}

/* vertical mode (matches Serato DJ Pro Vertical) */
#LayoutVer {{ background-color: {t['panel']}; qproperty-layoutSpacing: 8; padding: 6px 9px 0 9px; }}
#VDeck1, #VDeck2 {{ background-color: transparent; padding: 0; qproperty-layoutSpacing: 0; }}
#VHeadRow, #VKeyCol, #TrackNames {{ qproperty-layoutSpacing: 0; }}
#DeckNum {{ background-color: #000000; color: #ffffff; font-size: 21px; border-radius: 2px; }}
#SyncCol {{ qproperty-layoutSpacing: 2; }}
#SlotRows, #SlotRow {{ qproperty-layoutSpacing: 2; }}
#VPadStack {{ background-color: transparent; }}
#VTab {{ background-color: #000000; border: none; border-radius: 3px; }}
#VTab[displayValue="1"] {{ background-color: {t['blue']}; }}
#SlotBtn {{ background-color: {t['btn']}; border: none; font-size: 10px; color: #6a6a6a; }}
#SlotBtn:pressed {{ color: #ffffff; }}
#VDeckBlock {{ qproperty-layoutSpacing: 4; }}
#VTrans {{ qproperty-layoutSpacing: 2; }}
#VIcons, #VBottom {{ qproperty-layoutSpacing: 4; }}
#VTime {{ font-size: 14px; color: #ffffff; }}
#VInfo {{ qproperty-layoutSpacing: 0; }}
#VCenter {{ background-color: #000000; }}
#ProgressStrip {{ border: none; }}
#VHeader {{ background-color: #000000; padding: 1px 9px 3px 14px; qproperty-layoutSpacing: 10; }}
#VTitle {{ font-size: 22px; color: #ffffff; }}
#VArtist {{ font-size: 18px; color: #ffffff; }}
#VKey0 {{ font-size: 23px; color: #ffffff; background-color: transparent; }}
#VKey1 {{ font-size: 23px; color: KEYCOL1; background-color: transparent; }}
#VKey2 {{ font-size: 23px; color: KEYCOL2; background-color: transparent; }}
#VKey3 {{ font-size: 23px; color: KEYCOL3; background-color: transparent; }}
#VKey4 {{ font-size: 23px; color: KEYCOL4; background-color: transparent; }}
#VKey5 {{ font-size: 23px; color: KEYCOL5; background-color: transparent; }}
#VKey6 {{ font-size: 23px; color: KEYCOL6; background-color: transparent; }}
#VKey7 {{ font-size: 23px; color: KEYCOL7; background-color: transparent; }}
#VKey8 {{ font-size: 23px; color: KEYCOL8; background-color: transparent; }}
#VKey9 {{ font-size: 23px; color: KEYCOL9; background-color: transparent; }}
#VKey10 {{ font-size: 23px; color: KEYCOL10; background-color: transparent; }}
#VKey11 {{ font-size: 23px; color: KEYCOL11; background-color: transparent; }}
#VKey12 {{ font-size: 23px; color: KEYCOL12; background-color: transparent; }}
#VHeadBpm {{ font-size: 23px; color: #ffffff; }}
#VLength {{ font-size: 17px; color: #ffffff; qproperty-alignment: 'AlignRight | AlignVCenter'; }}
#VRepeat {{ background-color: transparent; border: none; font-size: 11px; color: #5c5c5c; }}
#VRepeat[displayValue="1"] {{ color: #ffffff; }}
#VTools {{ qproperty-layoutSpacing: 3; }}
#HeadTool, #IconBtn {{ background-color: #000000; border: none; border-radius: 3px; }}
#VStats, #VKeyCol {{ qproperty-layoutSpacing: 0; }}
#SavedLoopBox {{ background-color: #111111; border: 2px solid #111111; }}
#SavedLoopBox[highlight="2"] {{ border: 2px solid {t['blue']}; }}
#SavedLoop, #SavedLoopIc {{ background-color: transparent; border: none; color: #4a4a4a; font-size: 13px; }}
#SavedLoop[displayValue="1"] {{ color: #d0d0d0; }}
#SavedLoop[displayValue="2"] {{ color: #ffffff; }}
#LoopCell {{ background-color: #000000; padding: 2px; }}
#LoopCell[highlight="1"] {{ background-color: {t['blue']}; }}
#VDiscStack, #VOver {{ background-color: transparent; qproperty-layoutSpacing: 0; }}
#VBpm {{ font-size: 27px; font-weight: bold; color: #0c0c0c; background-color: transparent; }}
#VBpmInt {{ font-size: 27px; font-weight: bold; color: #0c0c0c; background-color: transparent; }}
#VBpmDec {{ font-size: 18px; font-weight: bold; color: #0c0c0c; background-color: transparent; padding-top: 6px; margin-left: -2px; }}
#VBpmUnit {{ font-size: 7px; font-weight: bold; color: #6a6a6a; background-color: transparent; }}
#VNeedle, #VDisc, #RingKnob, #TagArt {{ background-color: transparent; }}
#VTimes {{ font-size: 23px; font-weight: bold; color: #0c0c0c; qproperty-indent: 0; background-color: transparent; qproperty-wordWrap: true; }}
#VRate, #VRange {{ font-size: 14px; font-weight: bold; color: #4a4a4a; background-color: transparent; }}
#GearBtn {{ background-color: transparent; border: none; }}
#NudgeBtn {{ background-color: {t['btn']}; border: none; font-size: 12px; color: #dddddd; }}
#SmallIcon {{ background-color: #000000; border: none; font-size: 13px; color: #ffffff; }}
QPushButton:hover, WPushButton:hover {{ background-color: {t['btnhover']}; }}

/* virtual deck info */
#BigBpm {{ font-size: 30px; color: {t['bluetext']}; }}
#RateRow {{ qproperty-layoutSpacing: 12; }}
#RateText {{ font-size: 12px; color: #ffffff; qproperty-alignment: 'AlignRight | AlignVCenter'; }}
#RangeText {{ font-size: 11px; color: #ffffff; }}
#DeckTime {{ font-size: 15px; color: #ffffff; qproperty-wordWrap: true; }}
#DeckVu {{ border: none; }}

/* horizontal + library modes */
#HorHeads, #HorMiddle, #HorLowers, #MiniRow {{ qproperty-layoutSpacing: 4; padding: 2px 4px; background-color: {t['bg']}; }}
#HorHead1, #HorHead2, #HorLower1, #HorLower2, #MiniDeck1, #MiniDeck2 {{ background-color: {t['panel']}; border: 1px solid {t['deckline']}; padding: 3px; qproperty-layoutSpacing: 3; }}
#HorSide1, #HorSide2 {{ background-color: {t['panel']}; border: 1px solid {t['deckline']}; padding: 3px; qproperty-layoutSpacing: 4; }}
#HorVDeck {{ qproperty-layoutSpacing: 2; }}
#HorWaves {{ background-color: #000000; }}
#MiniTop {{ qproperty-layoutSpacing: 8; }}
#MiniTitle {{ font-size: 15px; color: #ffffff; }}
#MiniBpm {{ font-size: 16px; color: {t['bluetext']}; }}
#MiniTime {{ font-size: 12px; color: #ffffff; }}

/* DJ-FX panel */
#FxPanel {{ background-color: {t['win']}; padding: 3px 4px 0 4px; qproperty-layoutSpacing: 8; }}
#FxUnit1, #FxUnit2 {{ background-color: {t['fx']}; padding: 8px 5px 3px 5px; qproperty-layoutSpacing: 0; }}
#FxLabel {{ font-size: 11px; color: #bdbdbd; padding-right: 4px; }}
#FxCollapse, #FxArrow {{ background-color: #000000; border: none; border-radius: 3px; }}
#FxAssign {{ background-color: #000000; border: none; border-radius: 2px; font-size: 13px; color: #9a9a9a; }}
#FxAssign[displayValue="1"] {{ background-color: {t['blue']}; color: #ffffff; }}
#FxOn {{ background-color: #000000; border: none; border-radius: 2px; font-size: 13px; color: #9a9a9a; }}
#FxOn[displayValue="1"] {{ background-color: {t['blue']}; color: #ffffff; }}
#FxWet {{ background-color: #000000; border-radius: 2px; font-size: 12px; color: #9a9a9a; }}
#FxKnob {{ background-color: transparent; }}
#FxBeatsStack {{ background-color: transparent; }}
#FxBeats {{ font-size: 22px; color: #ffffff; background-color: transparent; }}
#VOverview {{ border: none; }}
WEffectSelector, #FxSelect {{ background-color: #000000; color: #ffffff; border: none; border-radius: 2px; font-size: 13px; padding-left: 9px; }}
WEffectSelector::drop-down {{ border: none; width: 26px; }}
WEffectSelector::down-arrow {{ image: url(skin:img/drop.svg); width: 9px; height: 6px; }}
WEffectSelector QAbstractItemView {{ background-color: #1c1c1c; color: #ffffff; selection-background-color: {t['blue']}; }}

/* waveforms */
#Waveforms {{ background-color: #000000; border-top: 1px solid {t['line']}; border-bottom: 1px solid {t['line']}; }}
#BeatMatchStrip {{ background-color: #000000; border-left: 3px solid {t['panel']}; border-right: 3px solid {t['panel']}; }}

/* library (Serato: #111 / #1d1d1d rows, white lower-case headers, blue selection) */
#LibraryBox {{ background-color: {t['bg']}; }}
#LibToolbar {{ background-color: {t['bg']}; padding: 4px 8px; }}
WSearchLineEdit, #Search {{ background-color: #2a2a2a; border: 1px solid #3a3a3a; color: #ffffff; padding: 2px 6px; }}
/* no font-size on the sidebar, track list, headers or search box: Mixxx's library font (A- / A+, Preferences) sets it */
WLibrarySidebar, QTreeView {{ background-color: {t['bg']}; border: none; color: #ffffff; outline: none; }}
QTreeView::item {{ padding: 3px 0; }}

QTreeView::item:selected {{ background-color: #2a2a2a; color: #ffffff; }}
WTrackTableView, QTableView {{ background-color: #1d1d1d; alternate-background-color: #111111; color: #ffffff;
  gridline-color: #1d1d1d; border: none; selection-background-color: #004c7b; selection-color: #ffffff; }}
QHeaderView {{ background-color: {t['bg']}; }}
QHeaderView::section {{ background-color: #333333; color: #ffffff; border: none; border-right: 1px solid #262626;
  padding: 4px 4px; font-size: 16px; }}
QScrollBar:vertical {{ background: #0b0b0b; width: 10px; }}
QScrollBar::handle:vertical {{ background: #333333; min-height: 20px; }}
QScrollBar:horizontal {{ background: #0b0b0b; height: 10px; }}
QScrollBar::handle:horizontal {{ background: #333333; min-width: 20px; }}
QSplitter::handle {{ background-color: #1a1a1a; }}
QToolTip {{ background-color: #1a1a1a; color: #ffffff; border: 1px solid #444444; }}

/* menu bar, menus and pop-ups. The skin's text is light everywhere, so everything that opens from it needs the skin's
   own dark background too: left to the desktop theme, a light theme gives white text on white. */
#MainMenu, QMenuBar {{ background-color: {t['top']}; color: #d6d6d6; border: none; }}
#MainMenu::item, QMenuBar::item {{ background-color: transparent; color: #d6d6d6; padding: 3px 8px 2px 8px; }}
#MainMenu::item:selected, #MainMenu::item:pressed, QMenuBar::item:selected, QMenuBar::item:pressed {{
  background-color: {t['blue']}; color: #ffffff; }}
QMenu, WTrackMenu, WCueMenuPopup, WCoverArtMenu {{ background-color: #1c1c1c; color: #e6e6e6; border: 1px solid #444444; }}
QMenu::item:selected {{ background-color: {t['blue']}; color: #ffffff; }}
QMenu::item:disabled {{ color: #6f6f6f; }}
QMenu::separator {{ height: 1px; background-color: #3a3a3a; margin: 4px 6px; }}
QMenu QCheckBox, QMenu QLabel, WCueMenuPopup QLabel {{ color: #e6e6e6; background-color: transparent; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextBrowser, QPlainTextEdit {{ background-color: #1c1c1c; color: #ffffff;
  border: 1px solid #3a3a3a; selection-background-color: {t['blue']}; selection-color: #ffffff; }}
QComboBox QAbstractItemView {{ background-color: #1c1c1c; color: #ffffff; selection-background-color: {t['blue']}; }}
QPushButton {{ background-color: #2a2a2a; color: #e6e6e6; border: 1px solid #3a3a3a; padding: 2px 8px; }}
QPushButton:disabled {{ color: #6f6f6f; }}
/* the small buttons inside the track list (preview, BPM lock) keep Mixxx's own look */
#LibraryPreviewButton, #LibraryBPMButton {{ background-color: transparent; border: none; padding: 0; }}
QCheckBox, QRadioButton {{ color: #e6e6e6; background-color: transparent; }}
"""

def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "img"))
    with open(os.path.join(OUT, "skin.xml"), "w") as f:
        f.write(skin_xml())
    with open(os.path.join(OUT, "style.qss"), "w") as f:
        css = qss()
        for c in range(12, 0, -1):
            css = css.replace("KEYCOL%d" % c, key_colour(c))
        f.write(css)
    for name, data in {**svgs(), **icons()}.items():
        vb = re.search(r'viewBox="0 0 ([0-9.]+) ([0-9.]+)"', data)
        data = data.replace("<svg ", f'<svg width="{vb.group(1)}" height="{vb.group(2)}" ', 1)
        with open(os.path.join(OUT, "img", name), "w") as f:
            f.write(data)
        # level meters are drawn with OpenGL, which cannot use SVG: ship them as PNG (4x for HiDPI)
        if name.split("_")[0] in ("vu", "mvu", "cpu"):
            png = os.path.join(OUT, "img", name[:-4] + ".png")
            subprocess.run(["magick", "-background", "none", "-density", "384", os.path.join(OUT, "img", name), png], check=True)
            os.remove(os.path.join(OUT, "img", name))
    for name, src in art_files().items():   # finished artwork, copied as it is
        shutil.copy(src, os.path.join(OUT, "img", name))
    print("wrote", os.path.normpath(OUT))

if __name__ == "__main__":
    main()
