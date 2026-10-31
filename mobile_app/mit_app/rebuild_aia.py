#!/usr/bin/env python3
"""Rebuild the text-only TOTE AGV MIT App Inventor project and AIA archive.

The existing, known-good App Inventor project is retained as the block-format
base.  This script replaces the Designer tree, patches safety-critical blocks,
adds the complete connection/map/confirmation/settings flow, removes all image
dependencies, and writes an archive with the required root layout.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import zipfile


HERE = Path(__file__).resolve().parent
PROJECT = HERE / "project_source"
PACKAGE = PROJECT / "src/appinventor/ai_nhomtote/TOTE_AGV_Controller"
SCM = PACKAGE / "Screen1.scm"
BKY = PACKAGE / "Screen1.bky"
AIA = HERE / "TOTE_AGV_Controller.aia"

BG = "&HFF0B1220"
HEADER = "&HFF111827"
PANEL = "&HFF172033"
PANEL2 = "&HFF1D2A3D"
CYAN = "&HFF22D3EE"
BLUE = "&HFF2563EB"
GREEN = "&HFF22C55E"
AMBER = "&HFFF59E0B"
RED = "&HFFDC2626"
WHITE = "&HFFF8FAFC"
MUTED = "&HFF94A3B8"
GRAY = "&HFF475569"


def component(name: str, kind: str, uuid: int, **props):
    value = {"$Name": name, "$Type": kind, "$Version": str(props.pop("version", 1)),
             "Uuid": str(uuid)}
    children = props.pop("children", None)
    value.update({key: str(val) if not isinstance(val, str) else val
                  for key, val in props.items()})
    if children is not None:
        value["$Components"] = children
    return value


def label(name, uuid, text, *, color=WHITE, size=13, bold=False, width="-2", height=None,
          align=None, bg=None, visible=None):
    props = dict(version=5, Text=text, TextColor=color, FontSize=size,
                 FontBold="True" if bold else "False", Width=width)
    if height is not None: props["Height"] = height
    if align is not None: props["TextAlignment"] = align
    if bg is not None: props["BackgroundColor"] = bg
    if visible is not None: props["Visible"] = "True" if visible else "False"
    return component(name, "Label", uuid, **props)


def button(name, uuid, text, *, bg=PANEL2, color=WHITE, width="-2", height=48,
           size=12, enabled=True, visible=True):
    return component(name, "Button", uuid, version=7, Text=text, BackgroundColor=bg,
                     TextColor=color, Width=width, Height=height, FontSize=size,
                     FontBold="True", Shape="1", Enabled=str(enabled), Visible=str(visible))


def row(name, uuid, children, *, bg=BG, height=None, align="3"):
    props = dict(version=4, Width="-2", AlignHorizontal=align,
                 AlignVertical="2", BackgroundColor=bg, children=children)
    if height is not None: props["Height"] = height
    return component(name, "HorizontalArrangement", uuid, **props)


def column(name, uuid, children, *, bg=BG, height="-2", visible=True, scroll=False,
           align="3"):
    return component(name, "VerticalScrollArrangement" if scroll else "VerticalArrangement",
                     uuid, version=2 if scroll else 4, Width="-2", Height=height,
                     AlignHorizontal=align, BackgroundColor=bg, Visible=str(visible),
                     children=children)


def textbox(name, uuid, hint, text, width="-2", numbers=False):
    return component(name, "TextBox", uuid, version=14, Width=width, Height=48,
                     Hint=hint, Text=text, NumbersOnly=str(numbers),
                     BackgroundColor=PANEL2, TextColor=WHITE, HintColor=MUTED,
                     FontSize=14)


def section(title_name, title_uuid, title, body_name, body_uuid, body):
    return [
        label(title_name, title_uuid, title, color=CYAN, size=12, bold=True, bg=PANEL),
        label(body_name, body_uuid, body, color=WHITE, size=14, bg=PANEL, height=64),
    ]


def designer_components():
    header = row("Header", 1002, [
        column("HeaderBrand", 1003, [
            label("LblTitle", 1004, "TOTE AGV", size=21, bold=True),
            label("LblSubtitle", 1005, "MOBILE CONTROL", color=CYAN, size=10),
        ], height=62, align="1"),
        column("HeaderState", 1006, [
            label("LblConnection", 1007, "OFFLINE", color=RED, size=12, bold=True,
                  align="2"),
            label("LblActiveHost", 1008, "tote-pi.local:8765", color=MUTED, size=9,
                  align="2"),
        ], height=62, align="2"),
    ], bg=HEADER, height=64)

    control = column("ArrControl", 1100, [
        label("LblControlSection", 1101, "ĐIỀU KHIỂN THỦ CÔNG", color=CYAN, size=13,
              bold=True, bg=PANEL, height=32),
        label("LblRobotState", 1102, "ROBOT: CHƯA KẾT NỐI", color=MUTED, size=13,
              bold=True, bg=PANEL, height=38),
        label("LblDriveState", 1103, "GIỮ NÚT ĐỂ DI CHUYỂN", color=MUTED, size=11,
              bg=PANEL, height=30),
        column("DrivePad", 1104, [
            button("BtnForward", 1105, "TIẾN", width="-1060", height=62, size=16),
            row("DriveMiddle", 1106, [
                button("BtnLeft", 1107, "TRÁI", width="-1033", height=62, size=14),
                button("BtnDriveStop", 1108, "DỪNG", bg=GRAY, width="-1033", height=62, size=14),
                button("BtnRight", 1109, "PHẢI", width="-1033", height=62, size=14),
            ], bg=BG),
            button("BtnBackward", 1110, "LÙI", width="-1060", height=62, size=16),
        ], height=196),
        label("LblLinear", 1111, "Tốc độ: 0.10 m/s", size=13, bold=True),
        component("SliderLinear", "Slider", 1112, version=5, Width="-1090",
                  MinValue="0.05", MaxValue="0.30", ThumbPosition="0.10",
                  ColorLeft=CYAN, ColorRight=GRAY),
        label("LblAngular", 1113, "Quay: 0.30 rad/s", size=13, bold=True),
        component("SliderAngular", "Slider", 1114, version=5, Width="-1090",
                  MinValue="0.20", MaxValue="0.80", ThumbPosition="0.30",
                  ColorLeft=CYAN, ColorRight=GRAY),
        label("LblDriveHint", 1115,
              "Nhả nút sẽ dừng ngay. Giới hạn cuối do máy chủ kiểm soát.",
              color=MUTED, size=10),
    ], height="-2")

    yaw_buttons = row("YawQuick", 1220, [
        button("BtnYaw0", 1221, "0°", width="-1025", height=38, size=11),
        button("BtnYaw90", 1222, "90°", width="-1025", height=38, size=11),
        button("BtnYaw180", 1223, "180°", width="-1025", height=38, size=11),
        button("BtnYaw270", 1224, "270°", width="-1025", height=38, size=11),
    ], bg=BG)
    goal_confirm = column("ArrGoalConfirm", 1230, [
        label("LblGoalConfirmTitle", 1231, "ĐÍCH ĐÃ CHỌN", color=AMBER, size=12, bold=True),
        label("LblGoalConfirmValues", 1232, "X: --   Y: --   Yaw: --", size=13),
        row("GoalConfirmButtons", 1233, [
            button("BtnConfirmGoal", 1234, "XÁC NHẬN", bg=GREEN, width="-1050", height=44),
            button("BtnCancelGoalConfirm", 1235, "HỦY", bg=GRAY, width="-1050", height=44),
        ], bg=PANEL),
    ], bg=PANEL, height=116, visible=False)
    initial_confirm = column("ArrInitialConfirm", 1240, [
        label("LblInitialConfirmTitle", 1241, "CHẾ ĐỘ ĐẶT VỊ TRÍ", color=AMBER,
              size=12, bold=True),
        label("LblInitialConfirmValues", 1242, "X: --   Y: --   Yaw: --", size=13),
        row("InitialConfirmButtons", 1243, [
            button("BtnConfirmInitial", 1244, "XÁC NHẬN VỊ TRÍ", bg=BLUE,
                   width="-1065", height=44, size=11),
            button("BtnCancelInitial", 1245, "HỦY", bg=GRAY, width="-1035", height=44),
        ], bg=PANEL),
    ], bg=PANEL, height=116, visible=False)
    map_page = column("ArrMap", 1200, [
        row("MapStatusRow", 1201, [
            label("LblMapNavState", 1202, "NAVIGATION CHƯA SẴN SÀNG", color=AMBER,
                  size=11, bold=True, width="-1070"),
            label("LblMapMode", 1203, "IDLE", color=MUTED, size=11, bold=True,
                  width="-1030", align="2"),
        ], bg=PANEL, height=34),
        component("WebMap", "WebViewer", 1204, version=10, Width="-2", Height="-1042",
                  HomeUrl="about:blank", FollowLinks="True", UsesLocation="False"),
        label("LblSelectionMode", 1205, "CHỌN ĐÍCH — chạm bản đồ chỉ để chọn điểm",
              color=CYAN, size=10, bold=True, bg=PANEL, height=28),
        label("LblMapEvent", 1206, "ĐIỂM ĐÃ CHỌN   X: --   Y: --   Yaw: 0°",
              size=12, bold=True, bg=PANEL, height=34),
        row("PoseInputs", 1207, [
            textbox("TxtX", 1208, "X (m)", "", width="-1033", numbers=True),
            textbox("TxtY", 1209, "Y (m)", "", width="-1033", numbers=True),
            textbox("TxtYaw", 1210, "Yaw (độ)", "0", width="-1033", numbers=True),
        ], bg=BG, height=50),
        label("LblYawConvention", 1211, "YAW ROS: +X = 0°   +Y trái = +90°",
              color=MUTED, size=10),
        component("SliderYaw", "Slider", 1212, version=5, Width="-1090",
                  MinValue="-180", MaxValue="180", ThumbPosition="0",
                  ColorLeft=CYAN, ColorRight=GRAY),
        yaw_buttons,
        row("MapActions1", 1250, [
            button("BtnInitialPose", 1251, "ĐẶT VỊ TRÍ ROBOT", width="-1050", height=46,
                   size=11, enabled=False),
            button("BtnGo", 1252, "ĐI ĐẾN ĐÍCH", bg=GREEN, width="-1050", height=46,
                   size=11, enabled=False),
        ], bg=BG),
        row("MapActions2", 1253, [
            button("BtnCancel", 1254, "HỦY ĐÍCH", bg=AMBER, width="-1050", height=44,
                   size=11, enabled=False),
            button("BtnCenter", 1255, "VỀ VỊ TRÍ ROBOT", width="-1050", height=44,
                   size=11),
        ], bg=BG),
        goal_confirm, initial_confirm,
    ], height="-2", visible=False, scroll=True)

    status_children = []
    status_children += section("SecRobot", 1301, "ROBOT", "LblPose", 1302,
                               "MODE: --\nPOSE: X --  Y --  YAW --\nVẬN TỐC: --")
    status_children += section("SecRos", 1310, "ROS", "LblRates", 1311,
                               "Odom            -- Hz\nLiDAR           -- Hz\nScan Filtered   -- Hz\nIMU             -- Hz\nEKF             -- Hz\nMap             -- Hz")
    status_children += section("SecNavigation", 1320, "NAVIGATION", "LblNavStatus", 1321,
                               "CHƯA CÓ ĐÍCH\nKhoảng cách còn lại: --\nThời gian: --")
    status_children += section("SecSystem", 1330, "HỆ THỐNG", "LblSystem", 1331,
                               "Pi       -- °C\nCPU      -- %\nRAM      -- %")
    status_children += section("SecBattery", 1340, "NGUỒN", "LblBattery", 1341,
                               "Pin          -- %\nĐiện áp      -- V\nDòng         -- A\nCông suất    -- W")
    status_children += [
        row("BatteryBarOuter", 1342, [
            component("BatteryBarInner", "HorizontalArrangement", 1343, version=4,
                      Width="-1096", Height="10", BackgroundColor=GRAY),
        ], bg=PANEL, height=14, align="1"),
        label("SecSafety", 1350, "AN TOÀN", color=CYAN, size=12, bold=True, bg=PANEL),
        label("LblSafety", 1351, "UNKNOWN", color=MUTED, size=18, bold=True, bg=PANEL,
              height=48),
        label("SecLog", 1360, "NHẬT KÝ GẦN ĐÂY", color=CYAN, size=12, bold=True, bg=PANEL),
        label("LblEventLog", 1361, "Chưa có sự kiện.", color=MUTED, size=11, bg=PANEL,
              height=150),
        label("LblMode", 1362, "IDLE", visible=False),
        label("LblRawStatus", 1363, "", visible=False),
    ]
    status_page = column("ArrStatus", 1300, status_children, height="-2", visible=False,
                         scroll=True)

    presets = row("PresetRow", 1420, [
        button("BtnPresetAp", 1421, "TOTE AGV WIFI", width="-1033", height=42, size=9),
        button("BtnPresetLan", 1422, "HOME/LAN", width="-1033", height=42, size=9),
        button("BtnPresetCustom", 1423, "TÙY CHỈNH", width="-1033", height=42, size=9),
    ], bg=BG)
    settings_page = column("ArrSettings", 1400, [
        label("SecConnection", 1401, "KẾT NỐI", color=CYAN, size=12, bold=True, bg=PANEL),
        textbox("TxtHost", 1402, "Host hoặc IP", "tote-pi.local"),
        textbox("TxtPort", 1403, "Port", "8765", numbers=True),
        presets,
        row("ConnectionButtons", 1424, [
            button("BtnConnect", 1425, "KẾT NỐI", bg=GREEN, width="-1033", height=44, size=10),
            button("BtnDisconnect", 1426, "NGẮT KẾT NỐI", bg=GRAY, width="-1033", height=44, size=9),
            button("BtnTest", 1427, "KIỂM TRA", width="-1033", height=44, size=9),
        ], bg=BG),
        component("ChkAutoReconnect", "CheckBox", 1404, version=2, Width="-2", Height="44",
                  Text="Tự động kết nối lại", Checked="True", TextColor=WHITE),
        label("SecRefresh", 1430, "LÀM MỚI DỮ LIỆU", color=CYAN, size=12, bold=True, bg=PANEL),
        row("RefreshInputs", 1431, [
            textbox("TxtStatusInterval", 1432, "Status (ms)", "1000", width="-1050", numbers=True),
            textbox("TxtMapInterval", 1433, "Map (ms)", "1500", width="-1050", numbers=True),
        ], bg=BG),
        label("SecControlDefaults", 1440, "ĐIỀU KHIỂN MẶC ĐỊNH", color=CYAN,
              size=12, bold=True, bg=PANEL),
        row("DefaultSpeedInputs", 1441, [
            textbox("TxtDefaultLinear", 1442, "m/s", "0.10", width="-1050", numbers=True),
            textbox("TxtDefaultAngular", 1443, "rad/s", "0.30", width="-1050", numbers=True),
        ], bg=BG),
        row("SettingsButtons", 1450, [
            button("BtnSaveSettings", 1451, "LƯU CÀI ĐẶT", bg=BLUE, width="-1050", height=46),
            button("BtnResetSettings", 1452, "KHÔI PHỤC MẶC ĐỊNH", bg=AMBER,
                   width="-1050", height=46, size=9),
        ], bg=BG),
        label("SecRobotMode", 1460, "ROBOT MODE", color=CYAN, size=12, bold=True, bg=PANEL),
        label("LblRobotModeSettings", 1461,
              "FINAL MAP CHƯA CÓ — điều khiển mode từ xa đang khóa an toàn.",
              color=AMBER, size=11, bg=PANEL, height=44),
        row("ModeButtons", 1462, [
            button("BtnModeMapping", 1463, "BẮT ĐẦU MAPPING", width="-1033", height=42,
                   size=8, enabled=False),
            button("BtnSaveMap", 1464, "LƯU MAP", width="-1033", height=42,
                   size=8, enabled=False),
            button("BtnModeNavigation", 1465, "CHẾ ĐỘ NAVIGATION", width="-1033",
                   height=42, size=8, enabled=False),
        ], bg=BG),
        label("LblLidarControl", 1470,
              "LiDAR ON/OFF: khóa — backend chưa bật điều khiển an toàn.",
              color=MUTED, size=10),
        row("LidarButtons", 1471, [
            button("BtnLidarOn", 1472, "LIDAR ON", width="-1050", height=38, enabled=False),
            button("BtnLidarOff", 1473, "LIDAR OFF", width="-1050", height=38, enabled=False),
        ], bg=BG),
    ], height="-2", visible=False, scroll=True)

    pages = component("Pages", "VerticalArrangement", 1010, version=4, Width="-2", Height="-2",
                      BackgroundColor=BG,
                      children=[control, map_page, status_page, settings_page])
    stop = button("BtnStop", 1500, "DỪNG KHẨN CẤP", bg=RED, height=58, size=18)
    nav = row("BottomNav", 1510, [
        button("NavControl", 1511, "ĐIỀU KHIỂN", bg=PANEL2, color=CYAN,
               width="-1025", height=56, size=8),
        button("NavMap", 1512, "BẢN ĐỒ", bg=HEADER, color=MUTED,
               width="-1025", height=56, size=9),
        button("NavStatus", 1513, "TRẠNG THÁI", bg=HEADER, color=MUTED,
               width="-1025", height=56, size=8),
        button("NavSettings", 1514, "CÀI ĐẶT", bg=HEADER, color=MUTED,
               width="-1025", height=56, size=9),
    ], bg=HEADER, height=58)
    root = column("Root", 1001, [header, pages, stop, nav], height="-2")

    nonvisible = [
        component("WebHealth", "Web", 2001, version=8, Timeout="2500"),
        component("WebStatus", "Web", 2002, version=8, Timeout="2500"),
        component("WebNav", "Web", 2003, version=8, Timeout="3500"),
        component("WebTeleop", "Web", 2004, version=8, Timeout="1200"),
        component("ClockTeleop", "Clock", 2010, version=4, TimerAlwaysFires="True",
                  TimerEnabled="False", TimerInterval="150"),
        component("ClockStatus", "Clock", 2011, version=4, TimerAlwaysFires="True",
                  TimerEnabled="False", TimerInterval="1000"),
        component("ClockReconnect", "Clock", 2012, version=4, TimerAlwaysFires="True",
                  TimerEnabled="False", TimerInterval="3000"),
        component("ClockWebBridge", "Clock", 2013, version=4, TimerAlwaysFires="True",
                  TimerEnabled="False", TimerInterval="200"),
        component("TinyDB1", "TinyDB", 2020, version=2),
        component("Notifier1", "Notifier", 2021, version=6),
    ]
    return [root, *nonvisible]


def write_scm():
    project = {
        "authURL": ["ai2.appinventor.mit.edu"], "YaVersion": "233", "Source": "Form",
        "Properties": {
            "$Name": "Screen1", "$Type": "Form", "$Version": "31", "Uuid": "0",
            "AppName": "TOTE AGV Controller", "Title": "TOTE AGV", "ActionBar": "False",
            "AlignHorizontal": "3", "BackgroundColor": BG, "PrimaryColor": BG,
            "PrimaryColorDark": "&HFF070B14", "AccentColor": CYAN, "Theme": "AppTheme",
            "Sizing": "Responsive", "ScreenOrientation": "portrait", "ShowStatusBar": "False",
            "Scrollable": "False", "$Components": designer_components(),
        },
    }
    SCM.write_text("#|\n$JSON\n" + json.dumps(project, ensure_ascii=False, indent=2)
                   + "\n|#\n", encoding="utf-8")


# Blockly XML builders.  Generated blocks use the exact schema already present
# in the original, importable project.
counter = 0
def uid(prefix="n"):
    global counter
    counter += 1
    return f"ui_{prefix}_{counter}"

def field(name, value): return f'<field name="{name}">{value}</field>'
def mutation(attrs="", body=""): return f'<mutation xmlns="http://www.w3.org/1999/xhtml" {attrs}>{body}</mutation>'
def block(kind, body="", ident=None, x=None, y=None):
    pos = (f' x="{x}" y="{y}"' if x is not None else "")
    return f'<block type="{kind}" id="{ident or uid()}"{pos}>{body}</block>'
def val(name, child): return f'<value name="{name}">{child}</value>'
def stmt(name, child): return f'<statement name="{name}">{child}</statement>'
def nxt(child): return f'<next>{child}</next>'
def text(value):
    safe = (str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    return block("text", field("TEXT", safe), uid("txt"))
def number(value): return block("math_number", field("NUM", value), uid("num"))
def boolean(value): return block("logic_boolean", field("BOOL", "TRUE" if value else "FALSE"), uid("bool"))
def global_get(name): return block("lexical_variable_get", field("VAR", f"global {name}"), uid("gg"))
def local_get(name, event=False):
    mut = mutation("", f'<eventparam name="{name}"></eventparam>') if event else ""
    return block("lexical_variable_get", mut + field("VAR", name), uid("lg"))
def global_set(name, value, then=None):
    return block("lexical_variable_set", field("VAR", f"global {name}") + val("VALUE", value)
                 + (nxt(then) if then else ""), uid("gs"))
def join(*items):
    return block("text_join", mutation(f'items="{len(items)}"') +
                 "".join(val(f"ADD{i}", item) for i, item in enumerate(items)), uid("join"))
def compare(a, op, b):
    return block("logic_compare", field("OP", op) + val("A", a) + val("B", b), uid("cmp"))
def logic(a, op, b):
    return block("logic_operation", field("OP", op) + val("A", a) + val("B", b), uid("logic"))
def arithmetic(a, op, b):
    if op == "MULTIPLY":
        return block("math_multiply", mutation('items="2"') + val("NUM0", a) + val("NUM1", b), uid("arith"))
    if op == "DIVIDE":
        return block("math_division", val("A", a) + val("B", b), uid("arith"))
    raise ValueError(op)
def math_is_number(value):
    return block("math_is_a_number", field("OP", "NUMBER") + val("NUM", value), uid("isnum"))
def choose(test, yes, no):
    return block("controls_choose", val("TEST", test) + val("THENRETURN", yes)
                 + val("ELSERETURN", no), uid("choose"))
def comp_get(instance, ctype, prop):
    return block("component_set_get", mutation(
        f'component_type="{ctype}" set_or_get="get" property_name="{prop}" '
        f'is_generic="false" instance_name="{instance}"') + field("COMPONENT_SELECTOR", instance)
        + field("PROP", prop), uid("cg"))
def comp_set(instance, ctype, prop, value, then=None):
    return block("component_set_get", mutation(
        f'component_type="{ctype}" set_or_get="set" property_name="{prop}" '
        f'is_generic="false" instance_name="{instance}"') + field("COMPONENT_SELECTOR", instance)
        + field("PROP", prop) + val("VALUE", value) + (nxt(then) if then else ""), uid("cs"))
def method(instance, ctype, name, args=(), then=None):
    return block("component_method", mutation(
        f'component_type="{ctype}" method_name="{name}" is_generic="false" instance_name="{instance}"')
        + field("COMPONENT_SELECTOR", instance)
        + "".join(val(f"ARG{i}", arg) for i, arg in enumerate(args))
        + (nxt(then) if then else ""), uid("meth"))
PROC_ARGS = {
    "StartDrive": ("linear", "angular"), "ShowPage": ("page",),
    "PostPose": ("endpoint",), "DictGet": ("dictionary", "key", "fallback"),
    "ProcessMapEvent": ("payload",), "AddLog": ("message",),
    "NavStateVi": ("state",),
}
def call(name, args=(), returns=False, then=None):
    names = PROC_ARGS.get(name, tuple(f"a{i}" for i in range(len(args))))
    body = mutation(f'name="{name}"', "".join(f'<arg name="{arg}"></arg>' for arg in names))
    body += field("PROCNAME", name) + "".join(val(f"ARG{i}", arg) for i, arg in enumerate(args))
    if then: body += nxt(then)
    return block("procedures_callreturn" if returns else "procedures_callnoreturn", body, uid("call"))
def if_block(condition, do, otherwise=None, then=None):
    mut = mutation('else="1"') if otherwise else ""
    body = mut + val("IF0", condition) + stmt("DO0", do)
    if otherwise: body += stmt("ELSE", otherwise)
    if then: body += nxt(then)
    return block("controls_if", body, uid("if"))
def proc(name, body, args=(), returns=False, x=20, y=20):
    mut = mutation("", "".join(f'<arg name="{arg}"></arg>' for arg in args)) if args else ""
    fields = field("NAME", name) + "".join(field(f"VAR{i}", arg) for i, arg in enumerate(args))
    content = mut + fields + (val("RETURN", body) if returns else stmt("STACK", body))
    return block("procedures_defreturn" if returns else "procedures_defnoreturn",
                 content, uid("proc"), x, y)
def event(instance, ctype, name, body, x, y):
    return block("component_event", mutation(
        f'component_type="{ctype}" is_generic="false" instance_name="{instance}" event_name="{name}"')
        + field("COMPONENT_SELECTOR", instance) + stmt("DO", body), uid("event"), x, y)
def dict_get(dictionary, key, fallback):
    return call("DictGet", (dictionary, text(key), fallback), returns=True)
def chain(items):
    result = items[-1]
    for item in reversed(items[:-1]):
        # Builders return complete blocks. Insert a next before their closing tag.
        result = item[:-8] + nxt(result) + "</block>"
    return result
def color(value): return block("color_make_color", val("COLORLIST", block(
    "lists_create_with", mutation('items="3"') + val("ADD0", number(int(value[1:3], 16)))
    + val("ADD1", number(int(value[3:5], 16))) + val("ADD2", number(int(value[5:7], 16))),
    uid("rgb"))), uid("color"))


def set_text(name, value): return comp_set(name, "Label", "Text", value)
def set_visible(name, ctype, value): return comp_set(name, ctype, "Visible", boolean(value))
def set_enabled(name, value): return comp_set(name, "Button", "Enabled", value)
def textbox_value(name): return comp_get(name, "TextBox", "Text")


def parse_generated(xml_text):
    wrapper = ('<xml xmlns="https://developers.google.com/blockly/xml">' + xml_text + '</xml>')
    return ET.fromstring(wrapper)[0]


def remove_top(root, *, ids=(), events=(), procedures=()):
    ns = "{https://developers.google.com/blockly/xml}"
    html = "{http://www.w3.org/1999/xhtml}"
    for child in list(root):
        if child.tag != ns + "block": continue
        if child.get("id") in ids:
            root.remove(child); continue
        fields = {e.get("name"): e.text for e in child if e.tag == ns + "field"}
        mut = child.find(html + "mutation")
        if child.get("type", "").startswith("procedures_def") and fields.get("NAME") in procedures:
            root.remove(child); continue
        if child.get("type") == "component_event" and mut is not None:
            if (mut.get("instance_name"), mut.get("event_name")) in events:
                root.remove(child)


def generated_blocks():
    blocks = []
    # State is explicit so startup cannot send drive/navigation/localization commands.
    globals_ = [
        ("connected", boolean(False)), ("rosReady", boolean(False)),
        ("navReady", boolean(False)), ("activeGoal", boolean(False)),
        ("goalSelected", boolean(False)), ("selectionMode", text("GOAL")),
        ("pendingCommand", text("")), ("userDisconnected", boolean(False)),
        ("previousNavState", text("")), ("previousRosReady", boolean(False)),
        ("mapEventData", block("dictionaries_create_with", mutation('items="0"'), uid("dict"))),
        ("eventLog", block("lists_create_with", mutation('items="0"'), uid("list"))),
    ]
    for index, (name, value) in enumerate(globals_):
        blocks.append(block("global_declaration", field("NAME", name) + val("VALUE", value),
                            uid("global"), 20, 520 + index * 58))

    base = join(text("http://"), textbox_value("TxtHost"), text(":"), textbox_value("TxtPort"))
    blocks.append(proc("MobileBaseUrl", base, returns=True, x=520, y=20))

    nav_vi = choose(compare(local_get("state"), "EQ", text("NAVIGATING")), text("ĐANG DI CHUYỂN"),
             choose(compare(local_get("state"), "EQ", text("SUCCEEDED")), text("ĐÃ ĐẾN ĐÍCH"),
             choose(compare(local_get("state"), "EQ", text("FAILED")), text("THẤT BẠI"),
             choose(compare(local_get("state"), "EQ", text("CANCELED")), text("ĐÃ HỦY"),
             choose(compare(local_get("state"), "EQ", text("NOT_READY")),
                    text("NAVIGATION CHƯA SẴN SÀNG"), text("CHƯA CÓ ĐÍCH"))))))
    blocks.append(proc("NavStateVi", nav_vi, args=("state",), returns=True, x=520, y=100))

    log_add = method("ClockStatus", "Clock", "FormatTime", (method("ClockStatus", "Clock", "Now"),))
    log_line = join(log_add, text("  "), local_get("message"))
    add_item = block("lists_add_items", mutation('items="1"') + val("LIST", global_get("eventLog"))
                     + val("ITEM0", log_line), uid("listadd"))
    length = block("lists_length", val("LIST", global_get("eventLog")), uid("length"))
    remove_first = block("lists_remove_item", val("LIST", global_get("eventLog"))
                         + val("INDEX", number(1)), uid("remove"))
    trim = if_block(compare(length, "GT", number(20)), remove_first)
    joined = block("lists_join_with_separator", val("SEPARATOR", text("\n"))
                   + val("LIST", global_get("eventLog")), uid("listjoin"))
    blocks.append(proc("AddLog", chain([add_item, trim, set_text("LblEventLog", joined)]),
                       args=("message",), x=520, y=150))

    offline_steps = [
        global_set("connected", boolean(False)), global_set("rosReady", boolean(False)),
        global_set("navReady", boolean(False)), global_set("holding", boolean(False)),
        comp_set("ClockTeleop", "Clock", "TimerEnabled", boolean(False)),
        comp_set("ClockStatus", "Clock", "TimerEnabled", boolean(False)),
        comp_set("ClockWebBridge", "Clock", "TimerEnabled", boolean(False)),
        set_text("LblConnection", text("OFFLINE")),
        comp_set("LblConnection", "Label", "TextColor", color("#dc2626")),
        set_text("LblRobotState", text("ROBOT: CHƯA KẾT NỐI")),
        set_text("LblPose", text("MODE: --\nPOSE: X --  Y --  YAW --\nVẬN TỐC: --")),
        set_text("LblRates", text("Odom            -- Hz\nLiDAR           -- Hz\nScan Filtered   -- Hz\nIMU             -- Hz\nEKF             -- Hz\nMap             -- Hz")),
        set_text("LblSystem", text("Pi       -- °C\nCPU      -- %\nRAM      -- %")),
        set_text("LblBattery", text("Pin          -- %\nĐiện áp      -- V\nDòng         -- A\nCông suất    -- W")),
        set_text("LblSafety", text("UNKNOWN")),
        set_enabled("BtnGo", boolean(False)), set_enabled("BtnInitialPose", boolean(False)),
        set_enabled("BtnCancel", boolean(False)),
        comp_set("ClockReconnect", "Clock", "TimerEnabled",
                 logic(comp_get("ChkAutoReconnect", "CheckBox", "Checked"), "AND",
                       compare(global_get("userDisconnected"), "EQ", boolean(False)))),
    ]
    blocks.append(proc("ApplyOffline", chain(offline_steps), x=520, y=430))

    connect_steps = [
        set_text("LblConnection", text("CONNECTING")),
        comp_set("LblConnection", "Label", "TextColor", color("#f59e0b")),
        set_text("LblActiveHost", join(textbox_value("TxtHost"), text(":"), textbox_value("TxtPort"))),
        comp_set("WebHealth", "Web", "Url", join(call("MobileBaseUrl", returns=True), text("/api/v1/health"))),
        method("WebHealth", "Web", "Get"),
    ]
    blocks.append(proc("ConnectPi", chain(connect_steps), x=520, y=850))

    poll_status = if_block(global_get("connected"), chain([
        comp_set("WebStatus", "Web", "Url", join(call("MobileBaseUrl", returns=True), text("/api/v1/status"))),
        method("WebStatus", "Web", "Get"),
    ]))
    blocks.append(proc("PollStatus", poll_status, x=520, y=1080))

    open_map = if_block(global_get("connected"), chain([
        comp_set("WebMap", "WebViewer", "HomeUrl", join(call("MobileBaseUrl", returns=True),
                 text("/map?map_ms="), textbox_value("TxtMapInterval"))),
        method("WebMap", "WebViewer", "GoHome"),
    ]))
    blocks.append(proc("OpenConnectedMap", open_map, x=520, y=1240))

    # Replace manual motion procedures: commands only while connected and ROS ready.
    start_body = if_block(logic(global_get("connected"), "AND", global_get("rosReady")), chain([
        global_set("driveLinear", local_get("linear")), global_set("driveAngular", local_get("angular")),
        global_set("holding", boolean(True)),
        comp_set("ClockTeleop", "Clock", "TimerEnabled", boolean(True)),
        set_text("LblDriveState", text("ĐANG GIỮ LỆNH — nhả để dừng")),
        call("SendTeleop"),
    ]), method("Notifier1", "Notifier", "ShowAlert", (text("Robot chưa sẵn sàng để điều khiển."),)))
    blocks.append(proc("StartDrive", start_body, args=("linear", "angular"), x=960, y=20))
    stop_body = chain([
        global_set("holding", boolean(False)),
        comp_set("ClockTeleop", "Clock", "TimerEnabled", boolean(False)),
        global_set("driveLinear", number(0)), global_set("driveAngular", number(0)),
        set_text("LblDriveState", text("ĐÃ DỪNG")),
        if_block(global_get("connected"), call("SendTeleop")),
    ])
    blocks.append(proc("StopDrive", stop_body, x=960, y=420))

    # Map selection is decoded as a dictionary and never posts a command.
    valid_event = logic(compare(local_get("payload"), "NEQ", global_get("lastMapEvent")), "AND",
                        block("text_contains", mutation('mode="CONTAINS"') + field("OP", "CONTAINS")
                              + val("TEXT", local_get("payload")) + val("PIECE", text("goal_selected")), uid("contains")))
    selection_summary = join(text("ĐIỂM ĐÃ CHỌN   X: "), textbox_value("TxtX"),
                             text("   Y: "), textbox_value("TxtY"), text("   Yaw: "),
                             textbox_value("TxtYaw"), text("°"))
    decode = method("WebStatus", "Web", "JsonTextDecodeWithDictionaries", (local_get("payload"),))
    selection_steps = [
        global_set("lastMapEvent", local_get("payload")), global_set("mapEventData", decode),
        comp_set("TxtX", "TextBox", "Text", dict_get(global_get("mapEventData"), "x", text(""))),
        comp_set("TxtY", "TextBox", "Text", dict_get(global_get("mapEventData"), "y", text(""))),
        global_set("goalSelected", boolean(True)), set_text("LblMapEvent", selection_summary),
        set_text("LblSelectionMode", text("Điểm đã chọn. Kiểm tra Yaw rồi xác nhận thao tác.")),
    ]
    # Add the appropriate confirmation values/panel based on the explicit selection mode.
    values = join(text("X: "), textbox_value("TxtX"), text("   Y: "), textbox_value("TxtY"),
                  text("   Yaw: "), textbox_value("TxtYaw"), text("°"))
    selection_steps.append(if_block(compare(global_get("selectionMode"), "EQ", text("INITIAL")),
        chain([set_text("LblInitialConfirmValues", values), set_visible("ArrInitialConfirm", "VerticalArrangement", True)]),
        chain([set_text("LblGoalConfirmValues", values), set_visible("ArrGoalConfirm", "VerticalArrangement", False)])))
    blocks.append(proc("ProcessMapEvent", if_block(valid_event, chain(selection_steps)),
                       args=("payload",), x=960, y=760))

    # Initialization loads persistent settings, stays offline, and only performs health GET.
    init_steps = [
        comp_set("ClockTeleop", "Clock", "TimerEnabled", boolean(False)),
        comp_set("ClockStatus", "Clock", "TimerEnabled", boolean(False)),
        comp_set("ClockWebBridge", "Clock", "TimerEnabled", boolean(False)),
        comp_set("ClockReconnect", "Clock", "TimerEnabled", boolean(False)),
        comp_set("TxtHost", "TextBox", "Text", method("TinyDB1", "TinyDB", "GetValue", (text("host"), text("tote-pi.local")))),
        comp_set("TxtPort", "TextBox", "Text", method("TinyDB1", "TinyDB", "GetValue", (text("port"), text("8765")))),
        call("LoadExtraSettings"), call("ShowPage", (text("control"),)),
        comp_set("TxtDefaultLinear", "TextBox", "Text", comp_get("SliderLinear", "Slider", "ThumbPosition")),
        comp_set("TxtDefaultAngular", "TextBox", "Text", comp_get("SliderAngular", "Slider", "ThumbPosition")),
        set_text("LblConnection", text("OFFLINE")),
        if_block(comp_get("ChkAutoReconnect", "CheckBox", "Checked"), call("ConnectPi")),
    ]
    blocks.append(event("Screen1", "Form", "Initialize", chain(init_steps), 1400, 20))

    # Health owns the ONLINE transition and starts polling only after a valid response.
    health_ok = compare(local_get("responseCode", event=True), "EQ", number(200))
    health_success = chain([
        global_set("connected", boolean(True)), global_set("userDisconnected", boolean(False)),
        set_text("LblConnection", text("ONLINE")),
        comp_set("LblConnection", "Label", "TextColor", color("#22c55e")),
        comp_set("ClockReconnect", "Clock", "TimerEnabled", boolean(False)),
        comp_set("ClockStatus", "Clock", "TimerEnabled", boolean(True)),
        comp_set("ClockWebBridge", "Clock", "TimerEnabled", boolean(True)),
        call("OpenConnectedMap"), call("AddLog", (text("Đã kết nối Pi"),)), call("PollStatus"),
    ])
    health_fail = chain([call("ApplyOffline"), method("Notifier1", "Notifier", "ShowAlert",
                                                      (text("Không kết nối được Mobile API."),))])
    blocks.append(event("WebHealth", "Web", "GotText", if_block(health_ok, health_success, health_fail), 1400, 420))
    blocks.append(event("WebHealth", "Web", "TimedOut", chain([call("ApplyOffline"),
        call("AddLog", (text("Kết nối quá thời gian"),))]), 1400, 800))

    blocks.append(event("ClockStatus", "Clock", "Timer", call("PollStatus"), 1400, 980))
    retry_condition = logic(comp_get("ChkAutoReconnect", "CheckBox", "Checked"), "AND",
                            logic(compare(global_get("connected"), "EQ", boolean(False)), "AND",
                                  compare(global_get("userDisconnected"), "EQ", boolean(False))))
    blocks.append(event("ClockReconnect", "Clock", "Timer",
                        if_block(retry_condition, call("ConnectPi")), 1400, 1110))
    teleop_condition = logic(global_get("holding"), "AND", global_get("connected"))
    blocks.append(event("ClockTeleop", "Clock", "Timer",
                        if_block(teleop_condition, call("SendTeleop"),
                                 comp_set("ClockTeleop", "Clock", "TimerEnabled", boolean(False))), 1400, 1260))

    # Connection buttons and presets.
    blocks.append(event("BtnConnect", "Button", "Click", chain([
        global_set("userDisconnected", boolean(False)), call("ConnectPi")]), 1840, 20))
    blocks.append(event("BtnTest", "Button", "Click", chain([
        global_set("userDisconnected", boolean(False)), call("ConnectPi")]), 1840, 150))
    blocks.append(event("BtnDisconnect", "Button", "Click", chain([
        call("StopDrive"), global_set("userDisconnected", boolean(True)), call("ApplyOffline"),
        call("AddLog", (text("Đã ngắt kết nối"),))]), 1840, 280))
    blocks.append(event("BtnPresetAp", "Button", "Click", chain([
        comp_set("TxtHost", "TextBox", "Text", text("192.168.50.1")),
        comp_set("TxtPort", "TextBox", "Text", text("8765"))]), 1840, 440))
    blocks.append(event("BtnPresetLan", "Button", "Click", chain([
        comp_set("TxtHost", "TextBox", "Text", text("tote-pi.local")),
        comp_set("TxtPort", "TextBox", "Text", text("8765"))]), 1840, 580))
    blocks.append(event("BtnPresetCustom", "Button", "Click", chain([
        comp_set("TxtHost", "TextBox", "Text", text("")),
        method("TxtHost", "TextBox", "RequestFocus")]), 1840, 720))

    # Status response: preserve compact real backend summaries and explicit readiness.
    decode_status = global_set("statusData", method("WebStatus", "Web", "JsonTextDecodeWithDictionaries",
                                                    (local_get("responseContent", event=True),)))
    nav_state = dict_get(global_get("statusData"), "nav_state", text("NOT_READY"))
    empty_dict = block("dictionaries_create_with", mutation('items="0"'), uid("dict"))
    nav_feedback = dict_get(global_get("statusData"), "nav_feedback", empty_dict)
    battery = dict_get(global_get("statusData"), "battery",
                       block("dictionaries_create_with", mutation('items="0"'), uid("dict")))
    battery_percent = dict_get(battery, "percent", number(0))
    bar_width = arithmetic(arithmetic(comp_get("Screen1", "Form", "Width"), "MULTIPLY", number(.96)),
                           "MULTIPLY", arithmetic(battery_percent, "DIVIDE", number(100)))
    nav_text = join(text("TRẠNG THÁI: "), call("NavStateVi", (nav_state,), returns=True), text("\n"),
                    dict_get(nav_feedback, "message", text("--")),
                    text("\nKhoảng cách còn lại: "),
                    dict_get(nav_feedback, "distance_remaining", text("--")), text(" m"),
                    text("   Thời gian: "),
                    dict_get(nav_feedback, "navigation_time_sec", text("--")), text(" s"))
    ros_transition = if_block(compare(global_get("rosReady"), "NEQ", global_get("previousRosReady")),
        chain([call("AddLog", (join(text("ROS ready = "), global_get("rosReady")),)),
               global_set("previousRosReady", global_get("rosReady"))]))
    nav_transition = if_block(compare(nav_state, "NEQ", global_get("previousNavState")),
        chain([call("AddLog", (join(text("NAV: "), nav_state),)),
               global_set("previousNavState", nav_state)]))
    battery_color = if_block(compare(battery_percent, "GT", number(30)),
        comp_set("BatteryBarInner", "HorizontalArrangement", "BackgroundColor", color("#22c55e")),
        if_block(compare(battery_percent, "GTE", number(15)),
            comp_set("BatteryBarInner", "HorizontalArrangement", "BackgroundColor", color("#f59e0b")),
            comp_set("BatteryBarInner", "HorizontalArrangement", "BackgroundColor", color("#dc2626"))))
    status_steps = [
        decode_status, global_set("connected", boolean(True)),
        global_set("rosReady", dict_get(global_get("statusData"), "ros_ready", boolean(False))),
        global_set("navReady", compare(dict_get(global_get("statusData"), "nav_state", text("NOT_READY")),
                                       "NEQ", text("NOT_READY"))),
        global_set("activeGoal", compare(dict_get(global_get("statusData"), "nav_state", text("IDLE")),
                                         "EQ", text("NAVIGATING"))),
        set_text("LblMode", dict_get(global_get("statusData"), "mode", text("IDLE"))),
        set_text("LblMapMode", dict_get(global_get("statusData"), "mode", text("IDLE"))),
        set_text("LblPose", dict_get(global_get("statusData"), "pose_text", text("POSE: --"))),
        set_text("LblRates", dict_get(global_get("statusData"), "rates_text", text("ROS: --"))),
        set_text("LblSystem", dict_get(global_get("statusData"), "system_text", text("SYSTEM: --"))),
        set_text("LblBattery", dict_get(global_get("statusData"), "battery_text", text("BATTERY: N/A"))),
        set_text("LblSafety", dict_get(global_get("statusData"), "safety_text", text("SAFETY: UNKNOWN"))),
        set_text("LblNavStatus", nav_text),
        set_text("LblMapNavState", call("NavStateVi", (nav_state,), returns=True)),
        set_text("LblRobotState", join(text("ROBOT: "),
                 dict_get(global_get("statusData"), "mode", text("IDLE")))),
        set_enabled("BtnGo", logic(global_get("rosReady"), "AND", global_get("navReady"))),
        set_enabled("BtnInitialPose", logic(global_get("rosReady"), "AND", global_get("navReady"))),
        set_enabled("BtnCancel", global_get("activeGoal")),
        comp_set("BatteryBarInner", "HorizontalArrangement", "Width", bar_width),
        battery_color, ros_transition, nav_transition,
    ]
    status_body = if_block(compare(local_get("responseCode", event=True), "EQ", number(200)),
                           chain(status_steps), call("ApplyOffline"))
    blocks.append(event("WebStatus", "Web", "GotText", status_body, 2300, 20))
    blocks.append(event("WebStatus", "Web", "TimedOut", chain([call("ApplyOffline"),
        call("AddLog", (text("Mất kết nối Mobile API"),))]), 2300, 800))

    # WebViewer bridge: event callback plus conservative polling, deduplicated in ProcessMapEvent.
    blocks.append(event("WebMap", "WebViewer", "WebViewStringChange",
                        call("ProcessMapEvent", (local_get("value", event=True),)), 2300, 980))
    blocks.append(event("ClockWebBridge", "Clock", "Timer",
                        if_block(global_get("connected"), call("ProcessMapEvent",
                                 (comp_get("WebMap", "WebViewer", "WebViewString"),))), 2300, 1130))

    # Yaw controls are text-only.
    for idx, (name, value_) in enumerate((("BtnYaw0", 0), ("BtnYaw90", 90),
                                          ("BtnYaw180", 180), ("BtnYaw270", 270))):
        blocks.append(event(name, "Button", "Click", chain([
            comp_set("SliderYaw", "Slider", "ThumbPosition", number(value_ if value_ <= 180 else -90)),
            comp_set("TxtYaw", "TextBox", "Text", number(value_)),
        ]), 2700, 20 + idx * 130))

    # Selection modes and two-stage confirmations.
    valid_numbers = logic(math_is_number(textbox_value("TxtX")), "AND",
                    logic(math_is_number(textbox_value("TxtY")), "AND",
                          math_is_number(textbox_value("TxtYaw"))))
    can_goal = logic(global_get("connected"), "AND", logic(global_get("rosReady"), "AND",
               logic(global_get("navReady"), "AND", logic(global_get("goalSelected"), "AND", valid_numbers))))
    show_goal = chain([
        set_text("LblGoalConfirmValues", values), set_visible("ArrGoalConfirm", "VerticalArrangement", True),
        set_visible("ArrInitialConfirm", "VerticalArrangement", False),
    ])
    blocks.append(event("BtnGo", "Button", "Click", if_block(can_goal, show_goal,
        method("Notifier1", "Notifier", "ShowAlert", (text("Chưa đủ điều kiện: kiểm tra kết nối, Nav2 và điểm X/Y/Yaw."),))), 3180, 20))
    blocks.append(event("BtnCancelGoalConfirm", "Button", "Click",
                        set_visible("ArrGoalConfirm", "VerticalArrangement", False), 3180, 270))
    blocks.append(event("BtnConfirmGoal", "Button", "Click", chain([
        set_visible("ArrGoalConfirm", "VerticalArrangement", False),
        global_set("pendingCommand", text("GOAL")),
        call("PostPose", (text("/api/v1/nav/goal"),)),
        call("AddLog", (text("Đang gửi đích đã xác nhận"),)),
    ]), 3180, 400))
    blocks.append(event("BtnInitialPose", "Button", "Click", if_block(
        logic(global_get("connected"), "AND", logic(global_get("rosReady"), "AND", global_get("navReady"))),
        chain([global_set("selectionMode", text("INITIAL")), global_set("goalSelected", boolean(False)),
               set_visible("ArrGoalConfirm", "VerticalArrangement", False),
               set_visible("ArrInitialConfirm", "VerticalArrangement", False),
               set_text("LblSelectionMode", text("CHẾ ĐỘ ĐẶT VỊ TRÍ — chạm map, nhập Yaw, rồi xác nhận"))]),
        method("Notifier1", "Notifier", "ShowAlert", (text("Localization/Nav2 chưa sẵn sàng."),))), 3180, 650))
    blocks.append(event("BtnCancelInitial", "Button", "Click", chain([
        global_set("selectionMode", text("GOAL")), global_set("goalSelected", boolean(False)),
        set_visible("ArrInitialConfirm", "VerticalArrangement", False),
        set_text("LblSelectionMode", text("CHỌN ĐÍCH — chạm bản đồ chỉ để chọn điểm")),
    ]), 3180, 940))
    blocks.append(event("BtnConfirmInitial", "Button", "Click", if_block(can_goal, chain([
        set_visible("ArrInitialConfirm", "VerticalArrangement", False),
        global_set("pendingCommand", text("INITIAL")),
        call("PostPose", (text("/api/v1/localization/initial_pose"),)),
        global_set("selectionMode", text("GOAL")),
        call("AddLog", (text("Đang gửi vị trí ban đầu đã xác nhận"),)),
    ]), method("Notifier1", "Notifier", "ShowAlert", (text("Vị trí X/Y/Yaw chưa hợp lệ hoặc robot chưa sẵn sàng."),))), 3180, 1150))

    # Cancel, center and emergency stop.
    blocks.append(event("BtnCancel", "Button", "Click", if_block(global_get("activeGoal"), chain([
        global_set("pendingCommand", text("CANCEL")),
        comp_set("WebNav", "Web", "Url", join(call("MobileBaseUrl", returns=True), text("/api/v1/nav/cancel"))),
        method("WebNav", "Web", "PostText", (text("{}"),)),
    ]), method("Notifier1", "Notifier", "ShowAlert", (text("Không có đích đang hoạt động."),))), 3660, 20))
    blocks.append(event("BtnCenter", "Button", "Click",
                        method("WebMap", "WebViewer", "RunJavaScript", (text("centerRobotView()"),)), 3660, 240))
    blocks.append(event("BtnStop", "Button", "Click", chain([
        call("StopDrive"), comp_set("BtnStop", "Button", "Text", text("STOPPING...")),
        global_set("pendingCommand", text("STOP")),
        if_block(global_get("connected"), chain([
            comp_set("WebNav", "Web", "Url", join(call("MobileBaseUrl", returns=True), text("/api/v1/stop"))),
            method("WebNav", "Web", "PostText", (text("{}"),)),
        ]), comp_set("BtnStop", "Button", "Text", text("DỪNG KHẨN CẤP"))),
    ]), 3660, 390))

    command_success = chain([
        if_block(compare(global_get("pendingCommand"), "EQ", text("STOP")), chain([
            comp_set("BtnStop", "Button", "Text", text("DỪNG KHẨN CẤP")), set_text("LblDriveState", text("STOPPED")),
            call("AddLog", (text("Dừng khẩn cấp"),)),
        ])),
        if_block(compare(global_get("pendingCommand"), "EQ", text("GOAL")), chain([
            global_set("activeGoal", boolean(True)), set_enabled("BtnCancel", boolean(True)),
            set_text("LblMapNavState", text("ĐANG DI CHUYỂN")), call("AddLog", (text("Nav2 đã nhận đích"),)),
        ])),
        if_block(compare(global_get("pendingCommand"), "EQ", text("CANCEL")), chain([
            global_set("activeGoal", boolean(False)), set_enabled("BtnCancel", boolean(False)),
            set_text("LblMapNavState", text("ĐÃ HỦY")), call("AddLog", (text("Đã hủy đích"),)),
        ])),
        if_block(compare(global_get("pendingCommand"), "EQ", text("INITIAL")),
                 call("AddLog", (text("Đã gửi vị trí ban đầu"),))),
        global_set("pendingCommand", text("")), call("PollStatus"),
    ])
    command_error = chain([
        comp_set("BtnStop", "Button", "Text", text("DỪNG KHẨN CẤP")),
        method("Notifier1", "Notifier", "ShowMessageDialog",
               (local_get("responseContent", event=True), text("Lệnh không thực hiện được"), text("ĐÓNG"))),
        call("AddLog", (text("Lệnh API thất bại"),)), global_set("pendingCommand", text("")),
    ])
    blocks.append(event("WebNav", "Web", "GotText", if_block(
        logic(compare(local_get("responseCode", event=True), "GTE", number(200)), "AND",
              compare(local_get("responseCode", event=True), "LT", number(300))),
        command_success, command_error), 3660, 700))
    blocks.append(event("WebNav", "Web", "TimedOut", chain([
        comp_set("BtnStop", "Button", "Text", text("DỪNG KHẨN CẤP")), call("ApplyOffline"),
        method("Notifier1", "Notifier", "ShowAlert", (text("Lệnh quá thời gian; backend deadman sẽ dừng robot."),)),
    ]), 3660, 1220))

    # Settings save/reset. Reset requires explicit confirmation.
    save_steps = [
        global_set("linearSpeed", textbox_value("TxtDefaultLinear")),
        global_set("angularSpeed", textbox_value("TxtDefaultAngular")),
        comp_set("SliderLinear", "Slider", "ThumbPosition", global_get("linearSpeed")),
        comp_set("SliderAngular", "Slider", "ThumbPosition", global_get("angularSpeed")),
        comp_set("ClockStatus", "Clock", "TimerInterval", textbox_value("TxtStatusInterval")),
        method("TinyDB1", "TinyDB", "StoreValue", (text("host"), textbox_value("TxtHost"))),
        method("TinyDB1", "TinyDB", "StoreValue", (text("port"), textbox_value("TxtPort"))),
        call("SaveExtraSettings"),
        call("AddLog", (text("Đã lưu cài đặt"),)),
        method("Notifier1", "Notifier", "ShowAlert", (text("Đã lưu cài đặt."),)),
    ]
    valid_settings = logic(math_is_number(textbox_value("TxtDefaultLinear")), "AND",
        logic(math_is_number(textbox_value("TxtDefaultAngular")), "AND",
        logic(math_is_number(textbox_value("TxtStatusInterval")), "AND",
        logic(math_is_number(textbox_value("TxtMapInterval")), "AND",
        logic(compare(textbox_value("TxtDefaultLinear"), "GTE", number(.05)), "AND",
        logic(compare(textbox_value("TxtDefaultLinear"), "LTE", number(.30)), "AND",
        logic(compare(textbox_value("TxtDefaultAngular"), "GTE", number(.20)), "AND",
        logic(compare(textbox_value("TxtDefaultAngular"), "LTE", number(.80)), "AND",
              compare(textbox_value("TxtStatusInterval"), "GTE", number(500))))))))))
    blocks.append(event("BtnSaveSettings", "Button", "Click", if_block(
        valid_settings, chain(save_steps),
        method("Notifier1", "Notifier", "ShowAlert", (text("Cài đặt không hợp lệ. Tốc độ 0.05–0.30 m/s, quay 0.20–0.80 rad/s, status ≥ 500 ms."),))),
        4140, 20))
    blocks.append(event("BtnResetSettings", "Button", "Click", method(
        "Notifier1", "Notifier", "ShowChooseDialog",
        (text("Khôi phục host, port, chu kỳ và tốc độ mặc định?"), text("KHÔI PHỤC MẶC ĐỊNH"),
         text("KHÔI PHỤC"), text("HỦY"), boolean(True))), 4140, 320))
    reset = chain([
        method("TinyDB1", "TinyDB", "ClearAll"),
        comp_set("TxtHost", "TextBox", "Text", text("tote-pi.local")),
        comp_set("TxtPort", "TextBox", "Text", text("8765")),
        comp_set("TxtStatusInterval", "TextBox", "Text", text("1000")),
        comp_set("TxtMapInterval", "TextBox", "Text", text("1500")),
        comp_set("ChkAutoReconnect", "CheckBox", "Checked", boolean(True)),
        comp_set("SliderLinear", "Slider", "ThumbPosition", number(.10)),
        comp_set("SliderAngular", "Slider", "ThumbPosition", number(.30)),
        comp_set("TxtDefaultLinear", "TextBox", "Text", text("0.10")),
        comp_set("TxtDefaultAngular", "TextBox", "Text", text("0.30")),
        call("AddLog", (text("Đã khôi phục mặc định"),)),
    ])
    blocks.append(event("Notifier1", "Notifier", "AfterChoosing", if_block(
        compare(local_get("choice", event=True), "EQ", text("KHÔI PHỤC")), reset), 4140, 520))

    # Catch component/network/JSON errors without crashing or leaving stale data live.
    blocks.append(event("Screen1", "Form", "ErrorOccurred", chain([
        call("StopDrive"), call("ApplyOffline"), call("AddLog", (text("Lỗi kết nối hoặc dữ liệu API"),)),
    ]), 4140, 980))
    return blocks


def patch_bky():
    ET.register_namespace("", "https://developers.google.com/blockly/xml")
    ET.register_namespace("html", "http://www.w3.org/1999/xhtml")
    backup = HERE / "TOTE_AGV_Controller_pre_ui_rework.aia"
    if backup.exists():
        with zipfile.ZipFile(backup) as source:
            original = source.read("src/appinventor/ai_nhomtote/TOTE_AGV_Controller/Screen1.bky")
        root = ET.fromstring(original)
    else:
        root = ET.parse(BKY).getroot()

    # Consistent arrangement names requested for maintainability.
    renames = {"PageControl": "ArrControl", "PageMap": "ArrMap",
               "PageStatus": "ArrStatus", "PageSettings": "ArrSettings"}
    for elem in root.iter():
        for key, value in list(elem.attrib.items()):
            if value in renames: elem.set(key, renames[value])
        if elem.text in renames: elem.text = renames[elem.text]
        if elem.tag.endswith("mutation") and elem.get("instance_name") in {
            "ArrMap", "ArrStatus", "ArrSettings"
        }:
            elem.set("component_type", "VerticalScrollArrangement")

    remove_top(root,
        events={
            ("Screen1", "Initialize"), ("ClockTeleop", "Timer"),
            ("ClockStatus", "Timer"), ("WebStatus", "GotText"),
            ("WebStatus", "TimedOut"), ("WebMap", "WebViewStringChange"),
            ("ClockWebBridge", "Timer"), ("BtnStop", "Click"),
            ("BtnGo", "Click"), ("BtnInitialPose", "Click"),
            ("BtnCancel", "Click"), ("BtnCenter", "Click"),
            ("WebNav", "GotText"), ("BtnTest", "Click"),
            ("BtnSaveSettings", "Click"), ("BtnResetSettings", "Click"),
        },
        procedures={"StartDrive", "StopDrive", "ProcessMapEvent", "OpenMap"})

    # Preserve established teleop/PostPose/dictionary/navigation-tab/speed blocks,
    # then append the new safety and UX blocks.
    yacode = None
    for child in list(root):
        if child.tag.endswith("yacodeblocks"):
            yacode = child
            root.remove(child)
    for source in generated_blocks():
        root.append(parse_generated(source))
    if yacode is not None: root.append(yacode)

    # Reused generated value templates are cloned in several sockets. Blockly
    # requires every actual block instance to have a unique id.
    serial = 0
    for elem in root.iter():
        if elem.tag.endswith("block"):
            serial += 1
            elem.set("id", f"tote_{serial:05d}")

    ET.indent(root, space="  ")
    xml = ET.tostring(root, encoding="unicode")
    # Keep the conventional App Inventor mutation namespace style.
    xml = xml.replace("<html:mutation", '<mutation xmlns="http://www.w3.org/1999/xhtml"')
    xml = xml.replace("</html:mutation>", "</mutation>")
    xml = xml.replace("<html:arg", "<arg").replace("</html:arg>", "</arg>")
    xml = xml.replace("<html:eventparam", "<eventparam").replace("</html:eventparam>", "</eventparam>")
    xml = xml.replace("<html:yacodeblocks", '<yacodeblocks xmlns="http://www.w3.org/1999/xhtml"')
    xml = xml.replace("</html:yacodeblocks>", "</yacodeblocks>")
    xml = xml.replace(" xmlns:html=\"http://www.w3.org/1999/xhtml\"", "")
    BKY.write_text(xml + "\n", encoding="utf-8")


def write_properties():
    props = PROJECT / "youngandroidproject/project.properties"
    lines = [line for line in props.read_text(encoding="utf-8").splitlines()
             if not line.startswith("icon=")]
    props.write_text("\n".join(lines) + "\n", encoding="utf-8")


def remove_icons():
    for folder in (PROJECT / "assets", HERE.parent / "assets"):
        if not folder.exists(): continue
        for path in folder.glob("icon_*"):
            path.unlink()


def build_archive():
    if AIA.exists(): AIA.unlink()
    with zipfile.ZipFile(AIA, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr("assets/", "")
        for path in sorted((PROJECT / "youngandroidproject").rglob("*")):
            if path.is_file(): bundle.write(path, path.relative_to(PROJECT).as_posix())
        for path in sorted((PROJECT / "src").rglob("*")):
            if path.is_file(): bundle.write(path, path.relative_to(PROJECT).as_posix())


def main():
    PACKAGE.mkdir(parents=True, exist_ok=True)
    write_scm()
    patch_bky()
    write_properties()
    remove_icons()
    build_archive()
    print(AIA)


if __name__ == "__main__":
    main()
