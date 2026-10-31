"""Offline Chromium checks at two viewports. file:// only; DNS blocked; no Pi session."""
import html,json,re,runpy,subprocess,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent;report=here.parents[1]
runpy.run_path(str(here/'build_browser_review.py'),run_name='__main__')
chrome=Path('/home/nhomtote/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell')
results={}
for label,size in [('MOBILE','412,1600'),('DESKTOP','1280,1450')]:
    with tempfile.TemporaryDirectory(prefix='totet-mission-file-only-') as profile:
        cmd=[str(chrome),'--no-sandbox','--disable-gpu','--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run',
             '--host-resolver-rules=MAP * ~NOTFOUND','--user-data-dir='+profile,'--window-size='+size,'--virtual-time-budget=2500','--dump-dom',
             '--screenshot='+str(report/('FINAL_REVIEW_'+label+'.png')),(here/'browser_review.html').as_uri()]
        result=subprocess.run(cmd,text=True,capture_output=True,timeout=20)
        (report/('FINAL_REVIEW_'+label+'.html')).write_text(result.stdout)
        (report/('FINAL_REVIEW_'+label+'.stderr')).write_text(result.stderr)
        assert result.returncode==0,result.stderr
        value=json.loads(html.unescape(re.search('<pre id="result">(.*?)</pre>',result.stdout,re.S)[1]))
        results[label]={'viewport':size,**value};assert value['pass'],value
(report/'BROWSER_REVIEW_RESULT.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps({k:{'pass':v['pass'],'checks':len(v['checks']),'viewport':v['viewport']} for k,v in results.items()}))
