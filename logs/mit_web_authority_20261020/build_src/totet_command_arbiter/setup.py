from glob import glob
from setuptools import setup
setup(name='totet_command_arbiter',version='0.1.0',packages=['totet_command_arbiter'],
      data_files=[('share/ament_index/resource_index/packages',['resource/totet_command_arbiter']),
                  ('share/totet_command_arbiter',['package.xml']),
                  ('share/totet_command_arbiter/launch',glob('launch/*.launch.py'))],
      install_requires=['setuptools'],zip_safe=True,maintainer='nhomtote',maintainer_email='nhomtote@example.com',
      description='Fail-closed offline-staged command lease arbiter',license='MIT',
      entry_points={'console_scripts':['command_arbiter=totet_command_arbiter.node:main',
                                      'nav2_command_input=totet_command_arbiter.nav2_input:main']})
