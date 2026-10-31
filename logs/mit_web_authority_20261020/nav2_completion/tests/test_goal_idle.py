import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4];sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src/totet_command_arbiter')]
from command_topology import assess
from totet_command_arbiter.protocol import INPUTS,CONTROL,OUTPUT,OWNERS

def test_only_authorized_nav_at_zero_can_pass_goal_idle():
 pubs={OUTPUT:['totet_command_arbiter'],CONTROL:['agv_mobile_api'],**{t:[] for t in INPUTS.values()}}
 subs={OUTPUT:['cmd_vel_usb'],**{t:['totet_command_arbiter'] for t in INPUTS.values()}}
 s={'armed':True,'phase':'SELECTED','active_source':'NAV2','healthy':True,'motion_authorized':True,'command_profile':'NAV2_EXISTING_V1','last_output':[0.,0.]}
 d={'command_boundary':{'require_arbiter':True,'owner_fault':False},'manual_approval':{'scope':'NAVIGATION_SUPERVISED','authorized':True,'allowed_sources':['NAV2'],'odometry_trusted':True},'core_telemetry_fresh':True,'motion_permitted':True,'uart':{'stop_confirmation_pending':False},'stop_transaction':{'stationary_verified':True}}
 assert not assess(pubs,subs,s,.01,d,.01,False,allow_armed_nav_idle=True)
 assert assess(pubs,subs,s,.01,d,.01,False)
 assert assess(pubs,subs,s,.01,d,.01,True,allow_armed_nav_idle=True)
 d['manual_approval']['scope']='MAPPING_MANUAL';assert assess(pubs,subs,s,.01,d,.01,False,allow_armed_nav_idle=True)
