"""Private local rendering; no system install, ROS imports or robot requests."""
import os,subprocess,sys
from pathlib import Path
r=Path(__file__).resolve().parent;t=r/'.tools';lo=t/'lo';program=lo/'usr/lib/libreoffice/program'
env=os.environ.copy();env['LD_LIBRARY_PATH']=str(program)+':'+str(lo/'usr/lib/aarch64-linux-gnu');env['PYTHONPATH']=str(lo/'usr/lib/python3/dist-packages')+':'+str(program);env['FONTCONFIG_FILE']=str(t/'fonts.conf');env['SAL_USE_VCLPLUGIN']='svp';env['LANGTAG_DATA_DIR']=str(lo/'usr/share/liblangtag')
for key in ['URE_BOOTSTRAP','UNO_PATH']:env.pop(key,None)
profile=(t/'uno-profile').as_uri()
log=(r/'render_revision/uno_server.log').open('w')
server=subprocess.Popen(['nice','-n','15',str(program/'soffice.bin'),'--headless','--norestore','--nodefault','--nofirststartwizard','--accept=pipe,name=totet_document_review;urp;StarOffice.ServiceManager','-env:UserInstallation='+profile],env=env,stdout=log,stderr=subprocess.STDOUT)
try:
 result=subprocess.run(['/usr/bin/python3',str(r/'update_fields_uno.py')]+sys.argv[1:],env=env,capture_output=True,text=True,timeout=150)
 (r/'render_revision/uno_client.log').write_text(result.stdout+result.stderr);print(result.stdout+result.stderr)
 if result.returncode:raise RuntimeError('UNO update/export failed')
finally:
 if server.poll() is None:
  server.terminate()
  try:server.wait(timeout=10)
  except subprocess.TimeoutExpired:server.kill();server.wait()
 log.close()
