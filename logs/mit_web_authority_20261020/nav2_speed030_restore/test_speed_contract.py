"""CPU-only production protocol checks. No ROS, real keys, or motion transport."""
import sys,json
from pathlib import Path
root=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(root/'src/totet_command_arbiter'),str(root/'src/pi_esp32_bridge')]
from totet_command_arbiter.protocol import input_message,decode_input
from pi_esp32_bridge.commissioning_authorization import NAV_PROFILES
lease='a'*32
for speed in (0,.10,.20,.25,.30):
 frame=input_message('NAV2',lease,1,speed,0,100)
 assert (decode_input(frame,100) is not None)==(speed<=.20)
 assert decode_input(frame,100.251) is None
assert max(v['linear_m_s'] for v in NAV_PROFILES.values())==.20
assert NAV_PROFILES['NAV2_EXISTING_V1']['linear_m_s']==.10
print('PASS: production NAV2 input bounds, stale command rejection, registered profile bounds; no live ARM/Goal')
