from pathlib import Path
from catkin_pkg.package import parse_package


def test_manifest_is_valid_ros_ament_python_package():
    manifest=Path(__file__).resolve().parents[1]/'package.xml'
    package=parse_package(str(manifest))
    assert package.name=='totet_command_arbiter'
    assert package.get_build_type()=='ament_python'
