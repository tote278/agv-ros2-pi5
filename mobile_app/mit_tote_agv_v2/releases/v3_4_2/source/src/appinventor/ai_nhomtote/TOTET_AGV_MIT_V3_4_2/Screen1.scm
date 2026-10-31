#|
$JSON
{
  "authURL": [
    "ai2.appinventor.mit.edu"
  ],
  "YaVersion": "233",
  "Source": "Form",
  "Properties": {
    "$Name": "Screen1",
    "$Type": "Form",
    "$Version": "31",
    "Uuid": "0",
    "AppName": "TOTET AGV",
    "Title": "TOTET AGV · V3.4.2",
    "TitleVisible": "False",
    "ShowStatusBar": "False",
    "ActionBar": "False",
    "Sizing": "Responsive",
    "ScreenOrientation": "portrait",
    "Scrollable": "False",
    "BackgroundColor": "&HFF0B1220",
    "Theme": "AppTheme",
    "PrimaryColor": "&HFF2563DB",
    "PrimaryColorDark": "&HFF0B1220",
    "AccentColor": "&HFF2563DB",
    "$Components": [
      {
        "$Name": "AppRoot",
        "$Type": "VerticalArrangement",
        "$Version": "4",
        "Uuid": "34001",
        "Width": "-2",
        "Height": "-2",
        "BackgroundColor": "&HFF0B1220",
        "$Components": [
          {
            "$Name": "OperatorUI",
            "$Type": "WebViewer",
            "$Version": "10",
            "Uuid": "34002",
            "HomeUrl": "http://localhost/index.html",
            "Width": "-2",
            "Height": "-2",
            "FollowLinks": "False",
            "UsesLocation": "False",
            "PromptforPermission": "False",
            "IgnoreSslErrors": "False"
          },
          {
            "$Name": "NativeEmergency",
            "$Type": "Button",
            "$Version": "7",
            "Uuid": "34003",
            "Text": "■  DỪNG KHẨN CẤP",
            "BackgroundColor": "&HFFCB3047",
            "TextColor": "&HFFFFFFFF",
            "Width": "-2",
            "Height": "54",
            "FontSize": "15",
            "FontBold": "True",
            "Shape": "1",
            "Enabled": "True",
            "Visible": "True"
          }
        ]
      },
      {
        "$Name": "WebStatus",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34100",
        "Timeout": "1200"
      },
      {
        "$Name": "WebState",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34101",
        "Timeout": "1200"
      },
      {
        "$Name": "WebCaps",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34102",
        "Timeout": "4000"
      },
      {
        "$Name": "WebAuth",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34103",
        "Timeout": "4000"
      },
      {
        "$Name": "WebLogout",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34104",
        "Timeout": "4000"
      },
      {
        "$Name": "WebLink",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34105",
        "Timeout": "350"
      },
      {
        "$Name": "WebClose",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34106",
        "Timeout": "4000"
      },
      {
        "$Name": "WebAuthority",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34107",
        "Timeout": "4000"
      },
      {
        "$Name": "WebRelease",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34108",
        "Timeout": "4000"
      },
      {
        "$Name": "WebArm",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34109",
        "Timeout": "4000"
      },
      {
        "$Name": "WebMotion",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34110",
        "Timeout": "350"
      },
      {
        "$Name": "WebZero",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34111",
        "Timeout": "4000"
      },
      {
        "$Name": "WebStop",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34112",
        "Timeout": "4000"
      },
      {
        "$Name": "WebMeta",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34113",
        "Timeout": "4000"
      },
      {
        "$Name": "WebHeartbeat",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34204",
        "Timeout": "350"
      },
      {
        "$Name": "WebEmergency",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "34201",
        "Timeout": "4000"
      },
      {
        "$Name": "TinyDB1",
        "$Type": "TinyDB",
        "$Version": "2",
        "Uuid": "34202",
        "Namespace": "TOTET_AGV_MIT_V3_4"
      },
      {
        "$Name": "ForegroundClock",
        "$Type": "Clock",
        "$Version": "4",
        "Uuid": "34203",
        "TimerInterval": "100",
        "TimerEnabled": "True",
        "TimerAlwaysFires": "False"
      }
    ]
  }
}
|#
