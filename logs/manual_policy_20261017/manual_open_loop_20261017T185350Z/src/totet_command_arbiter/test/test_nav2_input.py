import time
from types import SimpleNamespace
from geometry_msgs.msg import Twist
from totet_command_arbiter.nav2_input import Nav2Input


def test_nav2_requires_expected_owner_publication_timestamp_and_planar_action():
    node=object.__new__(Nav2Input);sent=[]
    node.client=SimpleNamespace(send=lambda *v:sent.append(v))
    endpoints=[SimpleNamespace(node_name='velocity_smoother',node_namespace='/')]
    node.get_publishers_info_by_topic=lambda _:endpoints
    msg=Twist();msg.linear.x=.1;msg.angular.z=.3
    node.velocity(msg,{'source_timestamp':int((time.time()-1.)*1e9)})
    node.velocity(msg,{})
    assert not sent
    node.velocity(msg,{'source_timestamp':int(time.time()*1e9)})
    assert sent[0][:2]==(.1,.3)
    endpoints.append(endpoints[0]);node.velocity(msg,{'source_timestamp':int(time.time()*1e9)})
    assert len(sent)==1
    endpoints.pop();msg.linear.y=.1;node.velocity(msg,{'source_timestamp':int(time.time()*1e9)})
    assert len(sent)==1
