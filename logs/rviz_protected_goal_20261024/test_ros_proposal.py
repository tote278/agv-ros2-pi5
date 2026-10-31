import sys,time,math
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
sys.path[:0]=[str(Path.cwd()/'mobile_app/backend'),str(Path.cwd()/'tools'),str(Path.cwd()/'src/pi_esp32_bridge')]
import agv_mobile_api as api
import rviz_goal_proposals as mod

@pytest.mark.parametrize('fault',['none','frame','quaternion','nan','old'])
def test_ros_goal_is_proposal_only_not_navigation(fault,monkeypatch):
 monkeypatch.setattr(mod,'map_sha',lambda:'d'*64)
 b=object.__new__(api.RosBridge);b.rviz_proposals=mod.ProposalBuffer();b.logger=NS(info=lambda *a:None,warning=lambda *a:None)
 stamp=time.time();pose=NS(header=NS(frame_id='map',stamp=NS(sec=int(stamp),nanosec=int(stamp%1*1e9))),pose=NS(position=NS(x=.1,y=.2,z=0.),orientation=NS(x=0.,y=0.,z=0.,w=1.)))
 if fault=='frame':pose.header.frame_id='odom'
 if fault=='quaternion':pose.pose.orientation.w=0
 if fault=='nan':pose.pose.position.x=math.nan
 if fault=='old':pose.header.stamp.sec-=100
 b._rviz_goal_callback(pose)
 assert bool(b.rviz_proposals.view('d'*64))==(fault=='none')
 # No node/actionclient/motor publisher exists in this real callback fixture.


def test_isolation_detects_direct_bt_subscription():
 b=object.__new__(api.RosBridge);eps=[NS(node_name='agv_mobile_api')]
 b.node=NS(get_subscriptions_info_by_topic=lambda _:eps)
 assert b.rviz_goal_isolated()
 eps.append(NS(node_name='bt_navigator'))
 assert not b.rviz_goal_isolated()


def test_proposal_ttl_and_one_shot_never_restore_old_target():
 clock=[100.];b=mod.ProposalBuffer(lambda:clock[0]);p=b.offer(0,0,0,'d'*64)
 clock[0]=161.;assert b.view('d'*64) is None
 p=b.offer(.1,0,0,'d'*64);b.consume(p['proposal_id'],p['generation'],'d'*64)
 assert b.view('d'*64) is None
 with pytest.raises(ValueError):b.consume(p['proposal_id'],p['generation'],'d'*64)

def test_duplicate_or_reordered_rviz_message_cannot_replace_newer_goal(monkeypatch):
 monkeypatch.setattr(mod,'map_sha',lambda:'d'*64)
 b=object.__new__(api.RosBridge);b.rviz_proposals=mod.ProposalBuffer();b.logger=NS(info=lambda *a:None,warning=lambda *a:None)
 def pose(stamp,x):return NS(header=NS(frame_id='map',stamp=NS(sec=int(stamp),nanosec=0)),pose=NS(position=NS(x=x,y=0.,z=0.),orientation=NS(x=0.,y=0.,z=0.,w=1.)))
 now=int(time.time());b._rviz_goal_callback(pose(now,.1));p=b.rviz_proposals.view('d'*64)
 b._rviz_goal_callback(pose(now,.1));assert b.rviz_proposals.view('d'*64)['proposal_id']==p['proposal_id']
 b._rviz_goal_callback(pose(now-1,.2));assert b.rviz_proposals.view('d'*64)['x']==.1

def test_old_source_stamp_does_not_receive_new_60second_lifetime(monkeypatch):
 monkeypatch.setattr(mod,'map_sha',lambda:'d'*64)
 b=object.__new__(api.RosBridge);b.rviz_proposals=mod.ProposalBuffer();b.logger=NS(info=lambda *a:None,warning=lambda *a:None)
 now=time.time();stamp=now-59.
 msg=NS(header=NS(frame_id='map',stamp=NS(sec=int(stamp),nanosec=int(stamp%1*1e9))),pose=NS(position=NS(x=0.,y=0.,z=0.),orientation=NS(x=0.,y=0.,z=0.,w=1.)))
 b._rviz_goal_callback(msg)
 assert 0<b.rviz_proposals.view('d'*64)['expires_in_sec']<=1.1
