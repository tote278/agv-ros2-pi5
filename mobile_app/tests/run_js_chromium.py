"""Run unchanged CommonJS math tests in offline Chromium when Node is absent.

Only three assert methods and the one read-only app.js fixture used by these
tests are adapted. No server, HTTP request, ROS runtime or command publisher.
"""
import html
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CHROME = Path.home() / '.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell'
TESTS = ('test_coordinates.cjs', 'test_screen_coordinates.cjs', 'test_chassis_geometry.cjs',
         'test_lidar_costmap_display.cjs', 'test_yaw_gestures.cjs')


def main():
    bundle = {'math': (ROOT / 'mobile_app/web_map/coordinates.js').read_text(),
              'app': (ROOT / 'mobile_app/web_control/app.js').read_text(),
              'tests': {name: (Path(__file__).parent / name).read_text() for name in TESTS}}
    # Escape HTML script terminators even inside JSON string literals.
    encoded = json.dumps(bundle).replace('<', '\\u003c')
    code = """
const b=BUNDLE, output=[];
const assert={
 ok(v,m){if(!v)throw new Error(m||'assert.ok failed')},
 equal(a,b){if(!Object.is(a,b))throw new Error(`assert.equal ${a} != ${b}`)},
 throws(fn){let threw=false;try{fn()}catch(e){threw=true}if(!threw)throw new Error('Expected exception')}
};
const module={exports:{}};new Function('module',b.math)(module);
const require=(name)=>{
 if(name==='node:assert/strict')return assert;
 if(name==='../web_map/coordinates.js')return module.exports;
 if(name==='node:path')return {join:(...s)=>s.join('/')};
 if(name==='node:fs')return {readFileSync:(p)=>{
   if(!p.endsWith('/../web_control/app.js'))throw new Error('Unexpected fixture read');
   return b.app;
 }};
 throw new Error('Unsupported dependency '+name);
};
for(const [name,source] of Object.entries(b.tests)){
 const logs=[];try{
  new Function('require','console','__dirname',source)(require,{log:(s)=>logs.push(s)},'tests');
  output.push({name,result:'PASS',logs});
 }catch(error){output.push({name,result:'FAIL',error:String(error)})}
}
document.getElementById('result').textContent=JSON.stringify(output);
""".replace('BUNDLE', encoded)
    with tempfile.TemporaryDirectory(prefix='totet-js-offline-') as directory:
        page = Path(directory) / 'tests.html'
        page.write_text('<pre id="result">PENDING</pre><script>' + code + '</script>')
        result = subprocess.run([str(CHROME), '--no-sandbox', '--headless',
                                 '--disable-background-networking', '--dump-dom', page.as_uri()],
                                text=True, capture_output=True, timeout=30)
        match = re.search(r'<pre id="result">(.*?)</pre>', result.stdout, re.S)
        if result.returncode or not match:
            raise RuntimeError(result.stderr[-1500:])
        values = json.loads(html.unescape(match.group(1)))
    print(json.dumps({'engine': 'Chromium, explicit CommonJS assertion/fixture adapter',
                      'tests': values, 'robot_commands': 'NONE'}, indent=2))
    if any(v['result'] != 'PASS' for v in values):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
