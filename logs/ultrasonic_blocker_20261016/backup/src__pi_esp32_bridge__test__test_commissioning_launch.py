"""Launch-description metadata only: no launch service or ROS node execution."""
import importlib.util
from importlib.machinery import SourceFileLoader
import os
from pathlib import Path


def test_operator_paths_are_optional_launch_arguments_default_disabled():
    path=Path(__file__).resolve().parents[1]/'launch/usb_serial_bridge.launch.py'
    path=Path(os.environ.get('TOTET_LAUNCH_TEST_SOURCE',str(path)))
    loader=SourceFileLoader('commissioning_launch_metadata',str(path))
    spec=importlib.util.spec_from_loader(loader.name,loader)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    args={a.name:a for a in module.generate_launch_description().get_launch_arguments()}
    for name in ('commissioning_key_path','commissioning_certificate_path','motion_certificate_path'):
        assert name in args,'optionaloperatorpath missing: '+name
        assert ''.join(x.text for x in args[name].default_value)==''
    assert ''.join(x.text for x in args['publish_odom_tf'].default_value)=='true'
    assert ''.join(x.text for x in args['esp32_port'].default_value)=='/dev/ttyUSB0'
