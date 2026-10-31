import time
from types import SimpleNamespace
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from test_mapping_transport_safety import bridge
from pi_esp32_bridge.protocol import encode_frame


def test_stop_ack_metadata_only_advances_for_matching_actual_zero_frame(monkeypatch):
    node=bridge()
    assert node.send_command(0.,0.)
    seq=node._stop_ack_sequence
    before=time.monotonic()
    node.handle_serial_line(encode_frame('ACK',seq+1,('OK',)).decode().strip())
    assert getattr(node,'_last_stop_ack_mono',None) is None
    node.handle_serial_line(encode_frame('ACK',seq,('OK',)).decode().strip())
    assert node._last_stop_ack_mono>=before


def test_migration_boundary_blocks_wrong_or_duplicate_cmd_owner(monkeypatch):
    node=bridge()
    node.require_command_arbiter=True
    node.get_publishers_info_by_topic=lambda topic:[SimpleNamespace(node_name='agv_mobile_api',node_namespace='/')]
    node.latest_command=(.1,0.)
    assert not node.command_owner_valid()
    assert node.latest_command==(0.,0.)


def test_only_single_root_arbiter_is_valid_owner(monkeypatch):
    node=bridge();node.require_command_arbiter=True
    arbiter=SimpleNamespace(node_name='totet_command_arbiter',node_namespace='/')
    node.get_publishers_info_by_topic=lambda topic:[arbiter]
    assert node.command_owner_valid()
    node.get_publishers_info_by_topic=lambda topic:[arbiter,arbiter]
    assert not node.command_owner_valid()
