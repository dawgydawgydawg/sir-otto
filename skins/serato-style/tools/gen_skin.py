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
OUT = os.path.join(HERE, "..", "build", NAME)
P = "skin:"  # resolved relative to the skin folder

T = dict(
    bg="#111111", top="#222222", panel="#262626", panel2="#1c1c1c", disc="#181818", line="#303030", deckline="#262626",
    text="#ffffff", dim="#9a9a9a", dim2="#5c5c5c",
    btn="#1c1c1c", btnline="#1c1c1c", btnhover="#303030",
    blue="#2f6db3", bluetext="#3d8fe6", pink="#ff4fd8", red="#c8102e", orange="#e8822a",
    wave_low="#ff2a00", wave_mid="#2dff00", wave_high="#2f5bff",
    font='"Helvetica Neue", "Helvetica", "Arial", "Liberation Sans", sans-serif',
)

# ---------------------------------------------------------------- helpers
def tag(name, inner="", **attrs):
    a = "".join(f' {k}="{v}"' for k, v in attrs.items())
    return f"<{name}{a}>{inner}</{name}>"

def group(children, layout="horizontal", obj=None, size=None, policy=None, minsize=None, maxsize=None, extra=""):
    s = "<WidgetGroup>"
    if obj: s += tag("ObjectName", obj)
    s += tag("Layout", layout)
    if policy: s += tag("SizePolicy", policy)
    if size: s += tag("Size", size)
    if minsize: s += tag("MinimumSize", minsize)
    if maxsize: s += tag("MaximumSize", maxsize)
    s += extra + "<Children>" + "".join(children) + "</Children></WidgetGroup>"
    return s

def spacer(policy="me,min", size=None):
    return group([], obj="Spacer", policy=policy, size=size)

def conn(key, button=None, from_widget=None, to_widget=None, prop=None, transform=None):
    s = "<Connection>" + tag("ConfigKey", key)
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
def hotcue_pad(g, n, bar=16):
    # Serato pad: dark area with name/"+", coloured strip along the bottom
    top = button("+", f"{g},hotcue_{n}_activate", obj="CuePad", states=2, texts=["+", f"Cue {n}"],
                 display=f"{g},hotcue_{n}_status", policy="me,me", tip="hotcue")
    # Serato: the name sits on the left; "+" stays centred on an empty pad
    top = top.replace(escape(f"Cue {n}") + "</Text>", escape(f"  Cue {n}") + "</Text><Alignment>left</Alignment>")
    strip = ("<HotcueButton>" + tag("ObjectName", "CueStrip") + tag("SizePolicy", "me,f") +
             tag("Size", f"0me,{bar}f") + tag("Group", g) + tag("Hotcue", str(n)) + tag("NumberStates", "3") +
             "".join("<State>" + tag("Number", str(i)) + tag("Text", "" if i == 0 else "▶") +
                     tag("Alignment", "left") + "</State>" for i in range(3)) +
             "</HotcueButton>")
    return group([top, strip], layout="vertical", obj="CuePadBox", policy="me,me")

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
    left = button("‹", f"{g},loop_halve", obj="LoopArrow", states=1, momentary=True, size="14f,0me", policy="f,me")
    right = button("›", f"{g},loop_double", obj="LoopArrow", states=1, momentary=True, size="14f,0me", policy="f,me")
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

def badge(n):
    num = label(str(n), "DeckBadge", size="24f,24f", align="center")
    mode = label("INT", "DeckMode", size="28f,16f", align="center")
    return group([num, mode, spacer(policy="f,me")], layout="vertical", obj="BadgeCol", policy="f,me")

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
            tag("BeatColor", "#55ffffff") + tag("AxesColor", "#00000000") + tag("PlayPosColor", "#ffffff") +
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
    return ("<Overview>" + tag("ObjectName", "VOverview") + tag("Orientation", "vertical") + tag("Size", "20f,0me") +
            tag("SizePolicy", "f,me") + tag("Group", g) + conn(f"{g},playposition") +
            tag("BgColor", "#0c0c0c") + tag("SignalColor", "#888888") +
            tag("SignalRGBLowColor", T["wave_low"]) + tag("SignalRGBMidColor", T["wave_mid"]) +
            tag("SignalRGBHighColor", T["wave_high"]) +
            tag("PlayedOverlayColor", "#aa000000") + tag("PlayPosColor", "#ff2020") + tag("EndOfTrackColor", T["red"]) +
            "<DefaultMark><Align>left</Align><Color>#ff0000</Color><TextColor>#ffffff</TextColor><Text></Text></DefaultMark>"
            "<Mark><Control>cue_point</Control><Text></Text><Align>left</Align><Color>#e8822a</Color><TextColor>#ffffff</TextColor></Mark>"
            "</Overview>")

def vwaves_with_overviews():
    return group([overview_v("[Channel1]", 1), waveform(1, True), group([], obj="BeatMatchStrip", policy="f,me", size="4f,0me"),
                  waveform(2, True), overview_v("[Channel2]", 2)], obj="HorWaves", policy="me,me")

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
    txt = ["  ⟲", f"  ⟲   Loop {slot}", f"  ⟲   Loop {slot}"]
    return ("<PushButton>" + tag("ObjectName", "SavedLoop") + tag("SizePolicy", "me,me") + tag("NumberStates", "3") +
            "".join("<State>" + tag("Number", str(i)) + tag("Text", escape(t)) + tag("Alignment", "left") + "</State>"
                    for i, t in enumerate(txt)) +
            tag("LeftClickIsPushButton", "true") + tag("RightClickIsPushButton", "true") +
            conn(f"{g},hotcue_{h}_activateloop", button="LeftButton", to_widget=False) +
            conn(f"{g},hotcue_{h}_clear", button="RightButton", to_widget=False) +
            conn(f"{g},hotcue_{h}_status", from_widget=False) + "</PushButton>")

def saved_loops(g):
    return group([saved_loop(g, 1), saved_loop(g, 2)], layout="vertical", obj="SlotRows", policy="me,f", size="0me,58f")

def deck_bar():
    return label("", "DeckBar", size="4f,0me", policy="f,me")

def tab_column():
    tabs = [label("◆", "TabOn", size="26f,58f", align="center"), label("≡", "TabOff", size="26f,58f", align="center"),
            label("⟳", "TabOff", size="26f,58f", align="center"), spacer(policy="f,me")]
    return group(tabs, layout="vertical", obj="TabCol", policy="f,me")

DISC, SQUARE = 232, 104   # the needle's square is a native GL window: text must stay in the white bands above/below it   # platter box; the spinning (OpenGL) square inside it, clear of the text

def vdisc(g, n):
    # Serato's platter: white disc, black ring, BPM / pitch / times written on it. Mixxx can't draw over the
    # spinning part (OpenGL), so it is a square in the middle and the text sits in the white around it.
    sp = ("<Spinny>" + tag("ObjectName", "VirtualDeck") + tag("TooltipId", "spinny") + tag("Group", g) +
          tag("Size", f"{SQUARE}f,{SQUARE}f") + tag("SizePolicy", "f,f") +
          f'<PathBackground scalemode="STRETCH_ASPECT">{P}img/vdisc_square.svg</PathBackground>' +
          f'<PathForeground scalemode="STRETCH_ASPECT">{P}img/vdisc_needle.svg</PathForeground>' +
          f'<PathGhost scalemode="STRETCH_ASPECT">{P}img/vdisc_ghost.svg</PathGhost>' + "</Spinny>")
    row = group([spacer(policy="me,f", size="1me,1f"), sp, spacer(policy="me,f", size="1me,1f")], obj="VOver", policy="me,f")
    disc = group([spacer(policy="me,me"), row, spacer(policy="me,me")], layout="vertical", obj="VDisc", policy="me,me",
                 extra=f'<BackPath scalemode="STRETCH">{P}img/vdisc.svg</BackPath>')
    bpm = ("<NumberBpm>" + tag("ObjectName", "VBpm") + tag("Channel", str(n)) + tag("NumberOfDigits", "1") +
           tag("Alignment", "center") + tag("Size", "0me,42f") + tag("SizePolicy", "me,f") + conn(f"{g},visual_bpm") + "</NumberBpm>")
    pos = ("<NumberPos>" + tag("ObjectName", "VTimes") + tag("Channel", str(n)) + tag("Alignment", "center") +
           tag("Size", "150f,50f") + tag("SizePolicy", "f,f") + "</NumberPos>")
    posrow = group([spacer(policy="me,f", size="1me,1f"), pos, spacer(policy="me,f", size="1me,1f")], obj="VOver", policy="me,f")
    texts = group([spacer(policy="f,f", size="1f,19f"), bpm, spacer(policy="me,me"), posrow, spacer(policy="f,f", size="1f,17f")],
                  layout="vertical", obj="VOver", policy="me,me")
    rate = ("<NumberRate>" + tag("ObjectName", "VRate") + tag("Channel", str(n)) + tag("NumberOfDigits", "1") +
            tag("Alignment", "center") + tag("Size", "48f,20f") + "</NumberRate>")
    rng = ("<RateRange>" + tag("ObjectName", "VRange") + tag("Group", g) + tag("Alignment", "center") +
           tag("Size", "48f,20f") + conn(f"{g},rateRange") + "</RateRange>")
    side = (DISC - SQUARE) // 2
    prow = group([spacer(policy="f,f", size="9f,1f"), rate, spacer(policy="me,f", size="1me,1f"), rng,
                  spacer(policy="f,f", size="9f,1f")], obj="VOver", policy="me,f")
    pitch = group([spacer(policy="me,me"), prow, spacer(policy="me,me")], layout="vertical", obj="VOver", policy="me,me")
    keylock = button("♩", f"{g},keylock", obj="DiscIcon", size="24f,24f", policy="f,f")
    slip = button("⧩", f"{g},slip_enabled", obj="DiscIcon", size="24f,24f", policy="f,f")
    censor = button("⟲", f"{g},reverseroll", obj="DiscIcon", states=1, momentary=True, size="24f,24f", policy="f,f")
    eject = button("⏏", f"{g},eject", obj="DiscIcon", states=1, momentary=True, size="24f,24f", policy="f,f")
    top = group([keylock, spacer(policy="me,f", size="1me,1f"), slip], obj="VOver", policy="me,f")
    bot = group([censor, spacer(policy="me,f", size="1me,1f"), eject], obj="VOver", policy="me,f")
    icons = group([top, spacer(policy="me,me"), bot], layout="vertical", obj="VOver", policy="me,me")
    # Mixxx stacks the first child on top: text and icons first, the disc underneath
    return group([icons, pitch, texts, disc], layout="stacked", obj="VDiscStack", policy="f,f", size=f"{DISC}f,{DISC}f")

def vdeck_block(g, n):
    start = button("⏮", f"{g},start", obj="TransportBtn", states=1, momentary=True, size="32f,22f", policy="f,f")
    play = button("▶", f"{g},play", obj="PlayBtn", size="70f,22f", policy="f,f", texts=["▶", "❚❚"], display=f"{g},play_indicator")
    trans = group([spacer(policy="me,f", size="1me,1f"), start, play], obj="VTrans", policy="me,f")
    prog = ("<Overview>" + tag("ObjectName", "ProgressStrip") + tag("Size", "0me,4f") + tag("SizePolicy", "me,f") +
            tag("Group", g) + conn(f"{g},playposition") + tag("BgColor", "#000000") + tag("SignalColor", "#000000") +
            tag("SignalRGBLowColor", "#000000") + tag("SignalRGBMidColor", "#000000") + tag("SignalRGBHighColor", "#000000") +
            tag("PlayedOverlayColor", "#ffffff") + tag("PlayPosColor", "#ffffff") + "</Overview>")
    disc = group([spacer(policy="me,f", size="1me,1f"), vdisc(g, n), spacer(policy="me,f", size="1me,1f")], obj="VOver", policy="me,f")
    return group([trans, prog, spacer(policy="me,me"), disc, spacer(policy="me,me")], layout="vertical", obj="VDeckBlock",
                 policy="f,me", size="240f,0me")

def vheader(g, n):
    names = group([track_prop(g, "title", "VTitle"), track_prop(g, "artist", "VArtist")], layout="vertical",
                  obj="TrackNames", policy="me,min")
    key = ("<Key>" + tag("ObjectName", "VKey") + tag("Group", g) + tag("Size", "56f,30f") + tag("SizePolicy", "f,f") +
           tag("Alignment", "right") + conn(f"{g},visual_key") + "</Key>")
    keycol = group([key, spacer(policy="f,me", size="1f,1me")], layout="vertical", obj="VKeyCol", policy="f,me")
    bpm = ("<NumberBpm>" + tag("ObjectName", "VHeadBpm") + tag("Channel", str(n)) + tag("NumberOfDigits", "0") +
           tag("Alignment", "right") + tag("Size", "0min,30f") + conn(f"{g},file_bpm") + "</NumberBpm>")
    dur = track_prop(g, "durationTextCentiseconds", "VLength", policy="min,min")
    right = group([bpm, dur], layout="vertical", obj="VStats", policy="min,me")
    return group([names, keycol, right], obj="VHeader", policy="me,f", size="0me,62f")

def vert_header(g, n, mirror):
    return vheader(g, n)

def old_vert_header(g, n, mirror):
    num = label(str(n), "DeckNum", size="30f,0me", align="center", policy="f,me")
    sync_off = ("<PushButton>" + tag("ObjectName", "SyncOff") + tag("Size", "40f,24f") + tag("NumberStates", "1") +
                "<State><Number>0</Number><Text>OFF</Text></State>" + tag("LeftClickIsPushButton", "true") +
                "<Connection><ConfigKey>" + g + ",sync_enabled</ConfigKey><ButtonState>LeftButton</ButtonState>"
                "<Transform><Not/></Transform><ConnectValueToWidget>false</ConnectValueToWidget></Connection></PushButton>")
    sync = button("SYNC", f"{g},sync_enabled", obj="SyncBtn", size="56f,24f", policy="f,f")
    syncs = group([sync_off, sync], layout="vertical", obj="SyncCol", policy="f,me")
    parts = [num, header(g, n), syncs]
    return group(parts if not mirror else list(reversed(parts)), obj="VHeadRow", policy="me,f", size="0me,58f")

def vert_deck(n, mirror):
    g = f"[Channel{n}]"
    left = group([hotcue_grid(g, bar=24), saved_loops(g), loop_grid(g, size="0me,60f")], layout="vertical", obj="VPads", policy="me,me")
    body = [deck_bar(), left, vdeck_block(g, n), meter_gain(g)]
    body = group(body if not mirror else list(reversed(body)), obj="VBody", policy="me,me")
    return group([vert_header(g, n, mirror), body], layout="vertical", obj=f"VDeck{n}", policy="me,me")

def layout_vertical():
    center = group([vwaves_with_overviews()], obj="VCenter", policy="f,me", size="324f,0me")
    return group([vert_deck(1, False), center, vert_deck(2, True)], obj="LayoutVer", policy="me,f", size="0me,360f",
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
    top = group([label(str(n), "DeckBadge", size="24f,24f", align="center"), names,
                 group([bpm, pos], layout="vertical", obj="MiniStats", policy="min,min"), key, sync, play],
                obj="MiniTop", policy="me,min")
    return group([top, overview(g, n)], layout="vertical", obj=f"MiniDeck{n}", policy="me,f")

def layout_library():
    return group([mini_deck(1, False), mini_deck(2, True)], obj="MiniRow", policy="me,f", extra=visible_in("lib"))

FX_BEATS = ["1/16", "1/8", "1/4", "1/2", "3/4", "1", "2", "4", "8", "16", "32"]   # = SIROTTO.BEATS (sir-otto-skin.js)

def arc_knob(inner, size=30):
    # Serato's FX knob: grey cap, white value arc around it
    return (tag("Size", f"{size}f,{size}f") + tag("SizePolicy", "f,f") +
            f"<Knob>{P}img/fxknob_indicator.svg</Knob><BackPath>{P}img/fxknob_bg.svg</BackPath>" +
            tag("MinAngle", "-135") + tag("MaxAngle", "135") + tag("ArcRadius", str(size / 2 - 2)) +
            tag("ArcThickness", "2") + tag("ArcBgThickness", "2") + tag("ArcColor", "#ffffff") +
            tag("ArcBgColor", "#3c3c3c") + inner)

def fx_unit(u):
    grp = f"[EffectRack1_EffectUnit{u}]"
    assign = [button(t, f"{grp},group_{k}_enable", obj="FxAssign", size="22f,20f", policy="f,f")
              for t, k in (("1", "[Channel1]"), ("2", "[Channel2]"), ("M", "[MasterOutput]"))]
    first = [button("⌃", "[Skin],sirotto_fx", obj="FxCollapse", size="30f,20f", policy="f,f")] if u == 1 else []
    head = group(first + [spacer(policy="me,f", size="1me,1f"), label("CHANNEL", "FxLabel", size="58f,20f", align="right")] + assign,
                 obj="FxHeadRow", policy="me,f", size="0me,20f")
    slots = []
    for e in (1, 2, 3):
        eg = f"[EffectRack1_EffectUnit{u}_Effect{e}]"
        sel = ("<EffectSelector>" + tag("ObjectName", "FxSelect") + tag("Size", "0me,24f") + tag("SizePolicy", "me,f") +
               tag("EffectRack", "1") + tag("EffectUnit", str(u)) + tag("Effect", str(e)) + "</EffectSelector>")
        on = button("ON", f"{eg},enabled", obj="FxOn", size="0me,24f", policy="me,f")
        knob = ("<EffectMetaKnob>" + tag("ObjectName", "FxKnob") + arc_knob(tag("EffectUnit", str(u)) + tag("Effect", str(e)) +
                conn(f"{eg},meta")) + "</EffectMetaKnob>")
        row = group([on, spacer(policy="f,f", size="10f,1f"), knob], obj="FxOnRow", policy="me,f")
        slots.append(group([sel, row], layout="vertical", obj="FxSlot", policy="me,f"))
    stack = (f'<WidgetStack currentpage="[Skin],sirotto_fx{u}_beats" persist="true">' + tag("ObjectName", "FxBeatsStack") +
             tag("Size", "0me,24f") + tag("SizePolicy", "me,f") + "<Children>" +
             "".join(label(t, "FxBeats", align="center", policy="me,me") for t in FX_BEATS) + "</Children></WidgetStack>")
    down = button("‹", f"[Skin],sirotto_fx{u}_beats_down", obj="FxArrow", states=1, momentary=True, size="18f,24f", policy="f,f")
    up = button("›", f"[Skin],sirotto_fx{u}_beats_up", obj="FxArrow", states=1, momentary=True, size="18f,24f", policy="f,f")
    beats = group([down, stack, up], obj="FxBeatsRow", policy="me,f")
    mix = "<KnobComposed>" + tag("ObjectName", "FxKnob") + arc_knob(conn(f"{grp},mix")) + "</KnobComposed>"
    wet = group([label("WET", "FxLabel", size="0me,24f", align="right", policy="me,f"), spacer(policy="f,f", size="6f,1f"), mix],
                obj="FxOnRow", policy="me,f")
    side = group([beats, wet], layout="vertical", obj="FxSide", policy="f,f", size="104f,0min")
    body = group(slots + [side], obj="FxBody", policy="me,f")
    return group([head, body], layout="vertical", obj=f"FxUnit{u}", policy="me,f")

def fx_panel():
    return group([fx_unit(1), fx_unit(2)], obj="FxPanel", policy="me,f", size="0me,92f",
                 extra=conn("[Skin],sirotto_fx", prop="visible"))

def mode_switch():
    # hidden radio: the stack keeps exactly one of the trigger controls at 1
    stack = ('<WidgetStack currentpage="[Skin],sirotto_mode" persist="true">' + tag("ObjectName", "ModeStack") +
             tag("Size", "0f,0f") + "<Children>" +
             "".join(f'<WidgetGroup trigger="[Skin],sirotto_mode_{m}">' + tag("Size", "0f,0f") + "<Children/></WidgetGroup>"
                     for m, _ in MODES) + "</Children></WidgetStack>")
    btns = [button(txt, f"[Skin],sirotto_mode_{m}", obj="ModeBtn", size=f"{len(txt)*7+14}f,20f", policy="f,f")
            for m, txt in MODES]
    return group([stack] + btns, obj="ModeSwitch", policy="min,min")

def topbar():
    rec = button("REC", "[Recording],toggle_recording", obj="TopBtn", size="40f,20f", policy="f,f",
                 display="[Recording],status")
    quant = ("<PushButton>" + tag("ObjectName", "TopBtn") + tag("Size", "24f,20f") + tag("NumberStates", "2") +
             "<State><Number>0</Number><Text>Q</Text></State><State><Number>1</Number><Text>Q</Text></State>" +
             conn("[Channel1],quantize", button="LeftButton") + conn("[Channel2],quantize", button="LeftButton") +
             "</PushButton>")
    logo = label("sir-otto", "Logo", align="center", policy="me,min")
    master_lbl = label("Master", "TopLabel", size="46f,20f", align="right")
    master = ("<KnobComposed>" + tag("ObjectName", "MasterKnob") + tag("Size", "20f,20f") +
              f"<Knob>{P}img/knob_indicator.svg</Knob><BackPath>{P}img/knob_bg.svg</BackPath>" +
              tag("MinAngle", "-135") + tag("MaxAngle", "135") + conn("[Master],gain") + "</KnobComposed>")
    clock = "<Time>" + tag("ObjectName", "Clock") + tag("Size", "48f,18f") + "</Time>"
    cpu = ("<VuMeter>" + tag("ObjectName", "CpuMeter") + tag("Size", "40f,4f") +
           f"<PathBack scalemode=\"STRETCH\">{P}img/cpu_back.png</PathBack><PathVu scalemode=\"STRETCH\">{P}img/cpu_front.png</PathVu>" +
           tag("Horizontal", "true") + conn("[App],audio_latency_usage") + "</VuMeter>")
    mvu = ("<VuMeter>" + tag("ObjectName", "MasterVu") + tag("Size", "80f,10f") +
           f"<PathBack scalemode=\"STRETCH\">{P}img/mvu_back.png</PathBack><PathVu scalemode=\"STRETCH\">{P}img/mvu_front.png</PathVu>" +
           tag("Horizontal", "true") + tag("PeakHoldSize", "3") + tag("PeakHoldTime", "500") +
           tag("PeakFallTime", "50") + tag("PeakFallStep", "2") + conn("[Main],vu_meter") + "</VuMeter>")
    # Serato's settings gear: Mixxx has no control for Preferences, so the gear sets [Skin],sirotto_prefs;
    # the controller mapping logs it and the sir-otto launcher presses Ctrl+P (tools/../README)
    gear = button("⚙", "[Skin],sirotto_prefs", obj="GearBtn", states=1, momentary=True, size="28f,22f", policy="f,f")
    right = group([master_lbl, mvu, spacer(size="6f,1f", policy="f,f"), master, spacer(size="8f,1f", policy="f,f"), gear],
                  obj="TopRight", policy="min,min")
    left = group([group([clock, cpu], layout="vertical", obj="ClockBox", policy="f,min"), spacer(size="10f,1f", policy="f,f"),
                  mode_switch(), spacer(size="12f,1f", policy="f,f"), quant, rec,
                  button("FX", "[Skin],sirotto_fx", obj="TopBtn", size="32f,20f", policy="f,f")], obj="TopLeft", policy="min,min")
    return group([left, logo, right], obj="TopBar", policy="me,f", size="0me,32f")

def library():
    fs_minus = button("A−", "[Library],font_size_decrement", obj="TopBtn", states=1, momentary=True, size="28f,22f", policy="f,f")
    fs_plus = button("A+", "[Library],font_size_increment", obj="TopBtn", states=1, momentary=True, size="28f,22f", policy="f,f")
    search = group([fs_minus, fs_plus, spacer(policy="me,f", size="1me,1f"), "<SearchBox>" + tag("ObjectName", "Search") +
                    tag("Size", "300f,24f") + "</SearchBox>"], obj="LibToolbar", policy="me,f", size="0me,32f")
    table = group([search, "<Library>" + tag("ShowButtonText", "false") +
                   tag("TrackTableBackgroundColorOpacity", "0.25") + "</Library>"],
                  layout="vertical", obj="LibRight", policy="me,me")
    side = group(["<LibrarySidebar></LibrarySidebar>"], layout="vertical", obj="LibSide", policy="min,me", minsize="160,0")
    split = ("<Splitter>" + tag("ObjectName", "LibSplitter") + tag("SizePolicy", "me,me") +
             tag("SplitSizes", "1,6") + tag("SplitSizesConfigKey", "[Skin],sirotto_lib_split") +
             tag("Collapsible", "0,0") + "<Children>" + side + table + "</Children></Splitter>")
    return group([split], obj="LibraryBox", policy="me,me")

def skin_xml():
    body = group([topbar(), fx_panel(), layout_vertical(), layout_horizontal(), layout_extended(), layout_library(), library()],
                 layout="vertical", obj="Root", policy="me,me")
    attrs = "".join(f'<attribute config_key="{k}">{v}</attribute>' for k, v in [
        ("[App],num_decks", "2"), ("[Controls],ShowDurationRemaining", "2"),
        ("[Skin],show_maximized_library", "0")])
    attrs += '<attribute config_key="[Skin],sirotto_fx" persist="true">0</attribute>'
    attrs += '<attribute config_key="[Skin],sirotto_prefs">0</attribute>'
    attrs += '<attribute config_key="[Skin],sirotto_owner">0</attribute>'
    for u in (1, 2):   # FX beats per unit: index into FX_BEATS, default 2 beats; arrows stepped by sir-otto-skin.js
        attrs += f'<attribute config_key="[Skin],sirotto_fx{u}_beats" persist="true">6</attribute>'
        attrs += f'<attribute config_key="[Skin],sirotto_fx{u}_beats_up">0</attribute>'
        attrs += f'<attribute config_key="[Skin],sirotto_fx{u}_beats_down">0</attribute>'
    return ('<!DOCTYPE skin>\n<skin>\n<manifest>' + tag("title", "sir-otto (Serato style)") +
            tag("author", "sir-otto project; tested by DJ Soul Rebel") + tag("version", "0.5") +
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
        "vdisc.svg": f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 232 232">
  <rect width="232" height="232" fill="{T['panel']}"/>
  <circle cx="116" cy="116" r="115" fill="#000000"/>
  <circle cx="116" cy="116" r="101" fill="#ffffff"/>
</svg>''',
        "vdisc_square.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><rect width="200" height="200" fill="#ffffff"/></svg>''',
        "vdisc_needle.svg": f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">
  <rect x="91" y="0" width="18" height="100" fill="{red}"/>
  <circle cx="100" cy="100" r="16" fill="#b4b4b4"/>
</svg>''',
        "vdisc_ghost.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">
  <rect x="91" y="0" width="18" height="100" fill="#888888" fill-opacity="0.4"/>
</svg>''',
        "fxknob_bg.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 30"><circle cx="15" cy="15" r="10" fill="#6a6a6a"/></svg>''',
        "fxknob_indicator.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 30"><rect x="14" y="5" width="2" height="9" fill="#ffffff"/></svg>''',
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
        "vu_back.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 100" preserveAspectRatio="none">
  <rect width="8" height="100" fill="#111111"/>
</svg>''',
        "vu_front.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 100" preserveAspectRatio="none">
  <defs><linearGradient id="g" x1="0" y1="1" x2="0" y2="0">
    <stop offset="0" stop-color="#2fbf3a"/><stop offset="0.7" stop-color="#2fbf3a"/>
    <stop offset="0.85" stop-color="#e8c62a"/><stop offset="1" stop-color="#e8322a"/></linearGradient></defs>
  <rect width="8" height="100" fill="url(#g)"/>
</svg>''',
        "mvu_back.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 10" preserveAspectRatio="none"><rect width="80" height="10" fill="#1a1a1a"/>' +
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

# ---------------------------------------------------------------- stylesheet
def qss():
    t = T
    return f"""
/* sir-otto: Serato DJ Pro look. Generated by tools/gen_skin.py, do not edit here. */
* {{ font-family: {t['font']}; color: {t['text']}; }}
#Mixxx, #Root {{ background-color: {t['bg']}; }}
#Spacer {{ background: transparent; }}
#VirtualDeck {{ background-color: {t['panel']}; }}

/* top bar */
#TopBar {{ background-color: {t['top']}; padding: 0 8px; qproperty-layoutSpacing: 6; }}
#ClockBox {{ background-color: #000000; qproperty-layoutSpacing: 1; padding: 1px 3px; }}
#TopLeft, #TopRight {{ qproperty-layoutSpacing: 6; }}
#Logo {{ font-size: 15px; font-weight: bold; color: #ffffff; letter-spacing: 1px; }}
#TopLabel {{ font-size: 11px; color: {t['dim']}; padding-right: 4px; }}
#Clock {{ font-size: 12px; color: #ffffff; qproperty-alignment: 'AlignLeft | AlignVCenter'; }}
#TopBtn {{ font-size: 10px; font-weight: bold; background-color: {t['btn']}; border: 1px solid {t['btnline']}; border-radius: 2px; color: #dcdcdc; }}
#ModeSwitch {{ qproperty-layoutSpacing: 0; }}
#ModeBtn {{ font-size: 10px; font-weight: bold; background-color: {t['btn']}; border: 1px solid {t['btnline']}; color: #bdbdbd; }}
#ModeBtn[displayValue="1"] {{ background-color: {t['blue']}; border-color: {t['blue']}; color: #ffffff; }}
#TopBtn[displayValue="1"] {{ background-color: {t['blue']}; color: #ffffff; border-color: {t['blue']}; }}

/* decks */
#DeckRow {{ background-color: {t['bg']}; qproperty-layoutSpacing: 4; padding: 4px 4px 2px 4px; }}
#Deck1, #Deck2 {{ background-color: {t['panel']}; border: 1px solid {t['deckline']}; qproperty-layoutSpacing: 4; padding: 3px; }}
#BadgeCol, #PitchCol, #NudgeCol, #DeckMain, #DeckLower, #DeckControls, #VDeckCol, #GainCol, #TabCol, #DeckInfo {{ qproperty-layoutSpacing: 3; }}
#DeckBadge {{ background-color: {t['blue']}; color: #ffffff; font-size: 16px; font-weight: bold; }}
#DeckMode {{ background-color: {t['blue']}; color: #ffffff; font-size: 9px; font-weight: bold; }}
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
#CueGrid, #CueRow {{ qproperty-layoutSpacing: 3; }}
#CuePadBox {{ background-color: {t['panel2']}; border: none; }}
#CuePad {{ background-color: {t['panel2']}; border: none; color: #5a5a5a; font-size: 18px; }}
#CuePad[displayValue="1"], #CuePad[displayValue="2"] {{ color: #b8b8b8; font-size: 11px; text-align: left; padding: 3px 0 0 6px; }}
#CuePad:hover {{ background-color: #242424; }}
#CueStrip {{ background-color: transparent; border: none; color: #ffffff; font-size: 10px; text-align: left; padding-left: 4px; }}
#TabIcon {{ background-color: {t['blue']}; color: #ffffff; font-size: 10px; }}

/* transport / sync / loops */
#TransportRow, #LoopBox, #LoopRow, #LoopGrid {{ qproperty-layoutSpacing: 3; }}
#SyncOff {{ background-color: {t['btn']}; border: 1px solid {t['btnline']}; font-size: 10px; color: {t['dim']}; }}
#SyncBtn {{ background-color: {t['btn']}; border: 1px solid {t['btnline']}; font-size: 11px; font-weight: bold; color: #d0d0d0; }}
#SyncBtn[displayValue="1"] {{ background-color: {t['blue']}; border-color: {t['blue']}; color: #ffffff; }}
#TransportBtn, #PlayBtn {{ background-color: #000000; border: none; font-size: 12px; color: #ffffff; }}
#PlayBtn[displayValue="1"] {{ color: {t['bluetext']}; }}
#LoopBtn {{ background-color: {t['btn']}; border: none; font-size: 12px; color: #8a8a8a; }}
#LoopBtn[displayValue="1"] {{ border: 2px solid {t['blue']}; color: #ffffff; }}
#LoopArrow {{ background-color: {t['btn']}; border: none; font-size: 16px; color: #6a6a6a; }}

/* vertical mode (matches Serato DJ Pro Vertical) */
#LayoutVer {{ background-color: {t['bg']}; qproperty-layoutSpacing: 4; padding: 4px 4px 0 4px; }}
#VDeck1, #VDeck2 {{ background-color: {t['panel']}; padding: 4px; qproperty-layoutSpacing: 8; }}
#VHeadRow {{ qproperty-layoutSpacing: 2; }}
#DeckNum {{ background-color: #000000; color: #ffffff; font-size: 20px; }}
#SyncCol {{ qproperty-layoutSpacing: 2; }}
#VBody, #VPads, #SlotRows, #SlotRow {{ qproperty-layoutSpacing: 2; }}
#VPads {{ qproperty-layoutSpacing: 4; }}
#TabCol {{ qproperty-layoutSpacing: 4; }}
#TabOn {{ background-color: {t['blue']}; color: #ffffff; font-size: 14px; }}
#TabOff {{ background-color: #000000; color: #ffffff; font-size: 16px; }}
#SlotBtn {{ background-color: {t['btn']}; border: none; font-size: 10px; color: #6a6a6a; }}
#SlotBtn:pressed {{ color: #ffffff; }}
#VDeckBlock {{ qproperty-layoutSpacing: 4; }}
#VTrans {{ qproperty-layoutSpacing: 2; }}
#VIcons, #VBottom {{ qproperty-layoutSpacing: 4; }}
#VTime {{ font-size: 14px; color: #ffffff; }}
#VInfo {{ qproperty-layoutSpacing: 0; }}
#VCenter {{ background-color: #000000; }}
#ProgressStrip {{ border: none; }}
#VHeader {{ background-color: #000000; padding: 2px 8px 2px 10px; qproperty-layoutSpacing: 14; }}
#VTitle {{ font-size: 21px; color: #ffffff; }}
#VArtist {{ font-size: 14px; color: #d0d0d0; }}
#VKey {{ font-size: 20px; color: #9b4dff; background-color: transparent; }}
#VHeadBpm {{ font-size: 26px; color: #ffffff; }}
#VLength {{ font-size: 13px; color: #d8d8d8; qproperty-alignment: 'AlignRight | AlignVCenter'; }}
#VStats, #VKeyCol {{ qproperty-layoutSpacing: 0; }}
#DeckBar {{ background-color: {t['blue']}; }}
#SavedLoop {{ background-color: #161616; border: none; color: #4a4a4a; font-size: 14px; text-align: left; padding-left: 8px; }}
#SavedLoop[displayValue="1"] {{ background-color: #1d2733; color: #d0d0d0; font-size: 11px; }}
#SavedLoop[displayValue="2"] {{ background-color: #1d2733; color: #ffffff; font-size: 11px; border: 2px solid {t['blue']}; }}
#SavedLoop:hover {{ background-color: #222222; }}
#LoopCell {{ background-color: transparent; padding: 2px; }}
#LoopCell[highlight="1"] {{ background-color: {t['blue']}; }}
#VDiscStack, #VOver {{ background-color: transparent; qproperty-layoutSpacing: 0; }}
#VBpm {{ font-size: 36px; font-weight: bold; color: #111111; background-color: transparent; }}
#VTimes {{ font-size: 20px; font-weight: bold; color: #111111; qproperty-indent: 0; background-color: transparent; qproperty-wordWrap: true; }}
#VRate, #VRange {{ font-size: 14px; font-weight: normal; color: #6b6b6b; background-color: transparent; }}
#DiscIcon {{ background-color: transparent; border: none; font-size: 15px; color: #ffffff; }}
#DiscIcon[displayValue="1"] {{ color: {t['bluetext']}; }}
#GearBtn {{ background-color: transparent; border: none; font-size: 17px; color: #cfcfcf; }}
#GearBtn:hover {{ color: #ffffff; }}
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
#FxPanel {{ background-color: {t['top']}; padding: 4px 6px; qproperty-layoutSpacing: 8; }}
#FxUnit1, #FxUnit2 {{ background-color: {t['panel']}; padding: 4px 6px; qproperty-layoutSpacing: 4; }}
#FxHeadRow, #FxAssignRow {{ qproperty-layoutSpacing: 2; }}
#FxBody {{ qproperty-layoutSpacing: 14; }}
#FxSlot, #FxSide {{ qproperty-layoutSpacing: 4; }}
#FxOnRow, #FxBeatsRow {{ qproperty-layoutSpacing: 2; }}
#FxLabel {{ font-size: 10px; color: {t['dim']}; padding-right: 6px; }}
#FxCollapse {{ background-color: #000000; border: none; font-size: 14px; color: #ffffff; }}
#FxAssign {{ background-color: #000000; border: none; font-size: 11px; color: #9a9a9a; }}
#FxAssign[displayValue="1"] {{ background-color: {t['blue']}; color: #ffffff; }}
#FxOn {{ background-color: #000000; border: none; font-size: 11px; color: #9a9a9a; }}
#FxOn[displayValue="1"] {{ background-color: {t['blue']}; color: #ffffff; }}
#FxArrow {{ background-color: #000000; border: none; font-size: 16px; color: #ffffff; }}
#FxBeatsStack {{ background-color: transparent; }}
#FxBeats {{ font-size: 18px; color: #ffffff; background-color: transparent; }}
#VOverview {{ border: none; }}
WEffectSelector, #FxSelect {{ background-color: #000000; color: #ffffff; border: 1px solid #333333; font-size: 11px; padding-left: 4px; }}
WEffectSelector QAbstractItemView {{ background-color: #1c1c1c; color: #ffffff; selection-background-color: {t['blue']}; }}

/* waveforms */
#Waveforms {{ background-color: #000000; border-top: 1px solid {t['line']}; border-bottom: 1px solid {t['line']}; }}
#BeatMatchStrip {{ background-color: #0d0d0d; }}

/* library (Serato: #111 / #1d1d1d rows, white lower-case headers, blue selection) */
#LibraryBox {{ background-color: {t['bg']}; }}
#LibToolbar {{ background-color: {t['bg']}; padding: 4px 8px; }}
WSearchLineEdit, #Search {{ background-color: #2a2a2a; border: 1px solid #3a3a3a; color: #ffffff; padding: 2px 6px; font-size: 13px; }}
WLibrarySidebar, QTreeView {{ background-color: {t['bg']}; border: none; color: #ffffff; font-size: 13px; outline: none; }}
QTreeView::item {{ padding: 3px 0; }}

QTreeView::item:selected {{ background-color: #2a2a2a; color: #ffffff; }}
WTrackTableView, QTableView {{ background-color: {t['bg']}; alternate-background-color: #1d1d1d; color: #ffffff;
  gridline-color: #1d1d1d; border: none; font-size: 13px; selection-background-color: #1e5b9a; selection-color: #ffffff; }}
QHeaderView {{ background-color: {t['bg']}; }}
QHeaderView::section {{ background-color: {t['bg']}; color: #ffffff; border: none; border-right: 1px solid #262626;
  font-size: 13px; padding: 3px 4px; }}
QScrollBar:vertical {{ background: #0b0b0b; width: 10px; }}
QScrollBar::handle:vertical {{ background: #333333; min-height: 20px; }}
QScrollBar:horizontal {{ background: #0b0b0b; height: 10px; }}
QScrollBar::handle:horizontal {{ background: #333333; min-width: 20px; }}
QSplitter::handle {{ background-color: #1a1a1a; }}
QToolTip {{ background-color: #1a1a1a; color: #ffffff; border: 1px solid #444444; }}
"""

def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "img"))
    with open(os.path.join(OUT, "skin.xml"), "w") as f:
        f.write(skin_xml())
    with open(os.path.join(OUT, "style.qss"), "w") as f:
        f.write(qss())
    for name, data in svgs().items():
        vb = re.search(r'viewBox="0 0 ([0-9.]+) ([0-9.]+)"', data)
        data = data.replace("<svg ", f'<svg width="{vb.group(1)}" height="{vb.group(2)}" ', 1)
        with open(os.path.join(OUT, "img", name), "w") as f:
            f.write(data)
        # level meters are drawn with OpenGL, which cannot use SVG: ship them as PNG (4x for HiDPI)
        if name.split("_")[0] in ("vu", "mvu", "cpu"):
            png = os.path.join(OUT, "img", name[:-4] + ".png")
            subprocess.run(["magick", "-background", "none", "-density", "384", os.path.join(OUT, "img", name), png], check=True)
            os.remove(os.path.join(OUT, "img", name))
    print("wrote", os.path.normpath(OUT))

if __name__ == "__main__":
    main()
