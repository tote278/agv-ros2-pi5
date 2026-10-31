"""SYNTHETIC_TEST_ONLY: no runtime, serial, ROS publishers or motor authority."""
import time
from types import SimpleNamespace
from agv_mobile_api import create_app


def rig():
    app=create_app(mock=False,start_runtime=False);r=app.state.runtime
    r.auth.valid=lambda token:token=='SYNTHETIC_TEST_ONLY'
    r.source_owner='SYNTHETIC_TEST_ONLY';r.source_connection='owner'
    r.control_connections={'owner':{'token':r.source_owner,'ping':time.monotonic()},
                           'monitor':{'token':None,'ping':time.monotonic()}}
    stops=[];r.bridge.command_mux=SimpleNamespace(stop=lambda:stops.append('STOP'))
    return r,stops


def test_source_owner_disconnect_revokes_disarmed_source_without_arming():
    r,stops=rig();assert r.source_selection_live()
    r.connection_lost('owner')
    assert stops==['STOP'] and not r.source_selection_live()
    assert r.source_owner is None and r.source_connection is None and r.arm_owner is None


def test_unrelated_monitor_disconnect_preserves_authenticated_source_lease():
    r,stops=rig();r.connection_lost('monitor')
    assert stops==[] and r.source_selection_live() and r.arm_owner is None
