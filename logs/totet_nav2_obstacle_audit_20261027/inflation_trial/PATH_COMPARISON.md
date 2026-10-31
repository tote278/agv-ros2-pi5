# So sánh đường Navfn trên map 10/10

Nguồn: core NavFn/Dijkstra từ thư viện Jazzy cài trên Pi. Không gọi action server production. 16 cặp start/goal được lưu cố định trong `pairs.txt`, seed 271027; đây là phép so sánh paired nhỏ, không phải success rate Nav2 trên robot.

Map trinary được chuyển từ chính YAML/PGM backup: 104 × 105 ô, 0,05 m/ô. Bản thử chỉ gồm map tĩnh, không giả lập lịch sử ObstacleLayer hoặc localization. Core dùng `allow_unknown=true` như live và clear ô tâm start như wrapper hiện có. Không thực hiện fallback tìm goal trong tolerance0,10m của wrapper; vì vậy NO PATH trong bảng chỉ là kết quả core/harness, không chứng nhận production sẽ từ chối cùng Goal.

| Cặp | 0,150 m | 0,135 m | Chiều dài đường (m) | Trước/sau |
|---|---|---|---|---|
| 1 | FOUND | FOUND | 1.3162922307737768 | IDENTICAL |
| 2 | NO PATH | NO PATH | — | IDENTICAL |
| 3 | NO PATH | NO PATH | — | IDENTICAL |
| 4 | NO PATH | NO PATH | — | IDENTICAL |
| 5 | FOUND | FOUND | 1.6578435320304972 | IDENTICAL |
| 6 | FOUND | FOUND | 1.5577922911451418 | IDENTICAL |
| 7 | NO PATH | NO PATH | — | IDENTICAL |
| 8 | NO PATH | NO PATH | — | IDENTICAL |
| 9 | NO PATH | NO PATH | — | IDENTICAL |
| 10 | FOUND | FOUND | 1.9433237154248306 | IDENTICAL |
| 11 | FOUND | FOUND | 1.2788345013701132 | IDENTICAL |
| 12 | NO PATH | NO PATH | — | IDENTICAL |
| 13 | NO PATH | NO PATH | — | IDENTICAL |
| 14 | FOUND | FOUND | 1.5633547680948099 | IDENTICAL |
| 15 | FOUND | FOUND | 1.35 | IDENTICAL |
| 16 | FOUND | FOUND | 1.5164711841833594 | IDENTICAL |

Tất cả 8 đường tìm được giống hệt tọa độ và độ dài. Kiểm tra filled rectangle dọc các mẫu đường chưa thấy giao lethal/unknown cho footprint cấu hình, footprint có padding và kịch bản giả định tăng đều 20 mm. Đây là kiểm tra hình học tại các mẫu, không phải swept-volume liên tục, DWB rollout hoặc chứng nhận gá lắp thực.

## Đi vòng khi đường bị chặn — SYNTHETIC OFFLINE

Ca số10: thêm hình vuông4×4 ô (0,20 ×0,20m) tại giữa đường trên **bản sao** map; không phải vật cản mới được quan sát ngoài thực tế. Cả hai cấu hình cùng tìm đường vòng: chiều dài từ1,9433m thành2,3896m, tọa độ đường giống nhau. Xem `detour_results.json`. Không sửa map production.

## Giới hạn ban đầu của harness

Lượt chạy đầu của harness quên gọi `calcPath` sau khi tính potential nên trả 0 đường; đã sửa theo đúng cách wrapper Navfn trích đường, rồi mới dùng kết quả cuối. Log đầu giữ ở `run_initial_harness.log`, không dùng làm kết quả planner. Source reference và native probe được lưu để kiểm tra lại.
