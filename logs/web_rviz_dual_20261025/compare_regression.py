import re,json,subprocess,os
from pathlib import Path
out=Path('logs/web_rviz_dual_20261025')
a=set(re.findall(r'^FAILED (\S+)',(out/'backend_baseline_tests.txt').read_text(),re.M));b=set(re.findall(r'^FAILED (\S+)',(out/'backend_regression.txt').read_text(),re.M))
new=sorted(b-a)
(out/'regression_initial_comparison.json').write_text(json.dumps({'baseline_failed':sorted(a),'candidate_initial_failed':sorted(b),'new_initial_failures':new},indent=2))
r=subprocess.run(['mobile_app/.venv/bin/python','-m','pytest','-q','logs/web_rviz_dual_20261025/test_dual.py',*new],capture_output=True,text=True,env={**os.environ,'ROS_DOMAIN_ID':'181','ROS_AUTOMATIC_DISCOVERY_RANGE':'LOCALHOST'})
(out/'new_regressions_retest.txt').write_text(r.stdout+r.stderr);print('\n'.join(r.stdout.splitlines()[-18:]));raise SystemExit(r.returncode)
