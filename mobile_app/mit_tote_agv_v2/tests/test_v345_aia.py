"""V345 archive refs/assets and unchanged native safety Blocks (not MIT compile)."""
from pathlib import Path
import zipfile
from test_v344_aia import check_archive
OUT=Path(__file__).resolve().parents[1]/'releases/v3_4_5'
def test_archive():
    check_archive(OUT,'TOTET_AGV_MIT_V3_4_5','3.4.5')
def test_native_blocks_unchanged():
    def bky(p):
        with zipfile.ZipFile(p) as z:return z.read(next(n for n in z.namelist() if n.endswith('.bky')))
    assert bky(OUT/'TOTET_AGV_MIT_V3_4_5.aia')==bky(OUT.parent/'v3_4_4/TOTET_AGV_MIT_V3_4_4.aia')
