# RViz2 → Terminal SSH → Nav2 có bảo vệ

Đã triển khai. Không cần Web Control. Không phải làm lại nghiệm thu.

## 1. Mở terminal SSH trên Pi

```bash
cd /home/nhomtote/robot_ws
./mobile_app/.venv/bin/python tools/rviz_nav2_supervisor.py --operator totet --review-ttl 300
```

Dùng đúng Python trongvenv (Python hệ thống thiếu websockets). NhậpPIN khi được hỏi;
không nhậpPIN vào commandline hoặc file.300s là TTL operatorchọn trong policy
đã có (max300s); không tựrenew/sign. Mặc định bỏ option là120s.
Giữterminalkết nối; không mở client Web khác giữquyền cùnglúc.

## 2. Operator ký và nhận quyền

Gõ từnglệnh:

```text
status
review
```

Terminal tự lấy6evidenceVALID/path/SHA từregistry. Đọc thôngtin, khi đồng ý gõ
`REVIEW` tại lời nhắc. Đây là kýreceipt mới cho phiên hiện tại, không đo/thử lại.
Sauđó:

```text
select
status
```

Chờ `authority.phase=READY`, `ready=true`, `source=NAV2`. SourcePOST200/WAIT_STOP
chưa làSELECTED. Nếuđangpending, dùngstatusđểxem; không ký/select lặp.

## 3. Chọn Goal trongRViz2 trênWSL

GiữFixedFrame `map`, mapđúng `totet_20261010_102243`. Dùng2DGoalPose/GoalTool
đểclick vịtrí và kéo hướng. Click này CHỈ tạo proposal, không chạyrobot.

Đểxem đường đềxuất, RViz Add → By topic:
- `/navigation/rviz_preview_path` → Path (màu magenta trongconfigmới).
- `/navigation/rviz_preview_goal` → Pose.

Có thể nạp `config/agv_nav.rviz` mới bằngFile→OpenConfig; không cần restartROS.
NếuconfigtrênWSLchưacậpnhật, AddBytopic nhưtrên đủdùng; không cần mởWeb.
GlobalPlan/LocalPlan/feedbackcostmapNav2 đangcó vẫn hiểnthị khiGoalđãchạy.

## 4. Kiểm tra và xác nhận Goal bằngterminal

```text
target
preview
```

Kiểmtra X/Y/yaw/mapSHA, đườngpreviewvàvùngtrống. Preview gọi planner/costmap,
không gửiNavigateToPose. Pathpreviewkhông chứngnhận vật cản sẽ không thayđổi.
Proposal60s, ràngbuộcmap/phiên/epoch; nếuđổiGoal hoặc hết hạn, chọnlạiRViz.

```text
arm
```

Terminal hỏi readiness STOP/cutoff; chỉkhioperatorđồngý mới gõ `ARM`.
Saureadiness, backendtạo/kiểmtra STOPACKmới theo owner hiện tại rồi trảARMaccepted.
Robot vẫn chưa chạy. Operator gõ ngay lệnh riêng:

```text
go
```

`go` là xácnhận chạy đúngGoal đangpreview; gửi đúngmộtlần, khôngtựretry.
FreshSTOPACK/preflight vẫn chỉ5s. Nếuchờquálâu vàbịreject, khôngnới timeout:
operatorcóthể `prepare`, chọn/previewGoal rồi `arm`/`go` lại chủđộng.
Nếuauthorityhếthạn/mất, đợireleasehoàntất rồireview/selectmới; evidence vẫn tựđiền.
Không gõGOAL/ARM bằngtooltựđộng hoặc paste scriptchạyliênhoàn.

## 5. Giám sát và dừng

`status` hiển thị feedback/result, authority/ARM/epoch. RViz xem `/plan`,
`/local_plan`, pose vàcostmaps hiện hữu.

```text
stop
```

Đây là STOPchínhthứcAPI, cancels/dừng/khóa theo policy cũ. Cutoffvật lý luôn trong
tầm tay theo xácnhậnoperator. `quit`/Ctrl+C đóng đúngsocketowner ngay; existing
backendconnection_lost thực hiệnSTOP/cancel/revoke, không dừngnhầmowner khác.
Mấtkếtnối không tự reconnect/nhậnquyền/ARM/GO. Mở phiên mới chủđộng.

## Giới hạn và bằng chứng

67targetedtestsPASS + buildisolatedpi_esp32_bridgePASS; livegraph đã táchRViz→BT,
8ACTIVE/LOCALIZED/IDLE/noowner/disarmedZERO và6VALID đãxácminh.
Chưa chạyGoal/motorbằngagent; nghiệmthuGoal thật qua workflow này chờoperator.
Không tuyênbố bảo mật trước ROSclientđộc hại gửi trực tiếpAction; remap côlập
đườngRViz trong miềnROS tin cậy, MUX/authority/STOP vẫn là bảo vệ motor.
