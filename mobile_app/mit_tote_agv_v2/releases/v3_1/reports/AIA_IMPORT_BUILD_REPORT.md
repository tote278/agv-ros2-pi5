# AIA / APK evidence

Artifacts:
- `../coursework/TOTET_AGV_MIT_V3_1_COURSEWORK.aia`
- `../public/TOTET_AGV_MIT_V3_1_PUBLIC.aia`

Native .scm/.bky + project.properties; ZIP/XML/reference validation PASS. Deterministic ZIP timestamps. Manifest SHA nằm `../evidence/manifest.json`.

AIA_IMPORT_PASS = NOT_TESTED. Chưa import qua MIT App Inventor chính thức, chưa mở Designer/Blocks tại server MIT. Kiểm tra ZIP/XML không thay thế import.
APK_BUILD_PASS = NOT_BUILT. Môi trường không có java/ant/adb/sdkmanager hoặc phiên builder MIT; không tạo APK giả. Android UI/touch/background/disconnect lifecycle chưa xác minh.

Cách kiểm chứng: mở https://ai2.appinventor.mit.edu → Projects → Import project (.aia) → chọn Coursework → mở Designer và Blocks. Connect → AI Companion để xem Android. Build → Android App (.apk) nếu MIT import/build thành công. Không bấm điều khiển robot để kiểm tra import.

Chạy lại offline chỉ khi sửa app:
```bash
PYTHONDONTWRITEBYTECODE=1 python3 mobile_app/mit_tote_agv_v2/build_native_v31.py
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 mobile_app/.venv/bin/python -m pytest -q -p no:cacheprovider mobile_app/mit_tote_agv_v2/tests/test_native_v31.py
```
