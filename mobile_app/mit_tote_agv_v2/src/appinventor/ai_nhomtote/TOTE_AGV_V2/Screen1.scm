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
    "AppName": "TOTE AGV V2",
    "Title": "TOTE AGV V2",
    "TitleVisible": "False",
    "ShowStatusBar": "True",
    "ActionBar": "False",
    "Sizing": "Responsive",
    "ScreenOrientation": "portrait",
    "Scrollable": "False",
    "BackgroundColor": "&HFFEDF2F7",
    "PrimaryColor": "&HFF1457B5",
    "PrimaryColorDark": "&HFF123E7D",
    "AccentColor": "&HFF1457B5",
    "Theme": "AppTheme",
    "$Components": [
      {
        "$Name": "OperatorUI",
        "$Type": "WebViewer",
        "$Version": "10",
        "Uuid": "101",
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
        "Uuid": "102",
        "Text": "DỪNG KHẨN CẤP",
        "Height": "52",
        "Width": "-2",
        "BackgroundColor": "&HFFB72330",
        "TextColor": "&HFFFFFFFF",
        "FontBold": "True",
        "FontSize": "16",
        "Shape": "1"
      },
      {
        "$Name": "WebRead",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "201",
        "Timeout": "2200"
      },
      {
        "$Name": "WebNav",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "202",
        "Timeout": "2200"
      },
      {
        "$Name": "WebMotion",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "203",
        "Timeout": "600"
      },
      {
        "$Name": "WebStop",
        "$Type": "Web",
        "$Version": "8",
        "Uuid": "204",
        "Timeout": "2200"
      },
      {
        "$Name": "TinyDB1",
        "$Type": "TinyDB",
        "$Version": "2",
        "Uuid": "210",
        "Namespace": "TOTE_AGV_V2"
      },
      {
        "$Name": "ForegroundClock",
        "$Type": "Clock",
        "$Version": "4",
        "Uuid": "211",
        "TimerInterval": "100",
        "TimerEnabled": "True",
        "TimerAlwaysFires": "False"
      },
      {
        "$Name": "Notifier1",
        "$Type": "Notifier",
        "$Version": "6",
        "Uuid": "212"
      }
    ]
  }
}
|#
