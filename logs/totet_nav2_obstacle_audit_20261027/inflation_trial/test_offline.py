import json,math,unittest,subprocess,os
from pathlib import Path
import numpy as np
from geometry import overlap_grid
P=Path(__file__).parent
class GeometryTests(unittest.TestCase):
 def setUp(self):self.m=np.zeros((41,41),dtype=np.uint8)
 def test_empty(self):self.assertEqual(overlap_grid(self.m,.05,1.025,1.025,0,.09,.15),(False,False))
 def test_filled_interior(self):
  self.m[20,20]=254;self.assertEqual(overlap_grid(self.m,.05,1.025,1.025,0,.09,.15),(True,False))
 def test_rotation_side(self):
  self.m[23,20]=254
  self.assertTrue(overlap_grid(self.m,.05,1.025,1.025,0,.09,.15)[0])
  self.assertFalse(overlap_grid(self.m,.05,1.025,1.025,math.pi/2,.09,.15)[0])
 def test_unknown_is_not_clear(self):
  self.m[20,20]=255;self.assertEqual(overlap_grid(self.m,.05,1.025,1.025,0,.09,.15),(False,True))
 def test_map_edge(self):self.assertEqual(overlap_grid(self.m,.05,.01,.01,0,.09,.15),(True,True))
class NativeTests(unittest.TestCase):
 def test_native_quantization_and_whole_footprint(self):
  # Known single obstacle; actual installed inflation/critic libraries, no ROS init.
  m=np.zeros((41,41),dtype=np.uint8);m[23,20]=254;m.tofile(P/'single_obstacle.raw')
  (P/'empty_pairs.txt').write_text('');(P/'single_pose.txt').write_text('1.025 1.025 0\n')
  runs=[]
  for r in [.15,.135]:
   target=P/f'single_{r}.raw'
   cmd=[str(P/'native_probe/build/inflation_probe'),'41','41','.05',str(r),'4','.09',str(P/'single_obstacle.raw'),str(target),str(P/'empty_pairs.txt'),str(P/'single_pose.txt')]
   result=subprocess.run(cmd,capture_output=True,text=True,timeout=5,check=True)
   d=json.loads(result.stdout);runs.append(target.read_bytes());self.assertEqual(d['radius_cells'],3)
   self.assertFalse(d['critic_poses'][0]['base_rejected']);self.assertTrue(d['critic_poses'][0]['footprint_rejected'])
  self.assertEqual(runs[0],runs[1])
 def test_map10_paths_and_safety_preserved(self):
  d=json.loads((P/'results.json').read_text());self.assertTrue(d['bit_identical']);self.assertEqual(d['changed_cells'],0)
  self.assertEqual(len(d['paths']),16);self.assertTrue(all(x['same_path'] for x in d['paths']))
  self.assertGreater(sum(x['baseline_found'] for x in d['paths']),0)
  self.assertTrue(d['critic_comparison']['identical'])
 def test_candidate_only_changes_two_radius_values(self):
  import yaml
  base=yaml.safe_load((P/'backup/src/pi_esp32_bridge/config/nav2_conservative.yaml').read_text());c=yaml.safe_load((P/'nav2_conservative.CANDIDATE_NOT_APPROVED.yaml').read_text())
  for name in ['global_costmap','local_costmap']:
   q=c[name][name]['ros__parameters']['inflation_layer'];self.assertAlmostEqual(q['inflation_radius'],.135);q['inflation_radius']=.15
  self.assertEqual(base,c)
if __name__=='__main__':unittest.main(verbosity=2)
