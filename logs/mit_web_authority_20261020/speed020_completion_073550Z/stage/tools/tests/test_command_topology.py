import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from command_topology import assess


def fixture():
    pubs={'/cmd_vel':['totet_command_arbiter'],'/command/control':['agv_mobile_api'],
          '/command/input/web':['agv_mobile_api'],'/command/input/keyboard':[],
          '/command/input/nav2':['totet_nav2_command_input']}
    subs={'/cmd_vel':['cmd_vel_usb'],**{f'/command/input/{s}':['totet_command_arbiter'] for s in ('web','keyboard','nav2')}}
    return pubs,subs,{'phase':'IDLE','armed':False},{'command_boundary':{'require_arbiter':True,'owner_fault':False}}


def test_single_output_is_not_enough_without_enforced_driver_boundary():
    p,s,status,driver=fixture()
    assert assess(p,s,status,.1,driver,.1,False)==[]
    driver['command_boundary']['require_arbiter']=False
    assert assess(p,s,status,.1,driver,.1,False)


def test_wrong_or_duplicate_output_inputs_and_old_status_fail_closed():
    p,s,status,driver=fixture();p['/cmd_vel'].append('agv_mobile_api')
    assert assess(p,s,status,.1,driver,.1,False)
    p,s,status,driver=fixture();p['/command/input/keyboard']=['untrusted']
    assert assess(p,s,status,.1,driver,.1,False)
    p,s,status,driver=fixture()
    assert assess(p,s,status,.31,driver,.1,False)
    assert assess(p,s,status,.1,driver,.51,False)
    assert assess(p,s,status,.1,driver,.1,True)
