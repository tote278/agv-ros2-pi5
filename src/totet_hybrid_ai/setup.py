from setuptools import setup
from glob import glob

setup(name='totet_hybrid_ai',version='0.1.0',packages=['totet_hybrid_ai'],
    data_files=[('share/ament_index/resource_index/packages',['resource/totet_hybrid_ai']),
                ('share/totet_hybrid_ai',['package.xml']),
                ('share/totet_hybrid_ai/launch',glob('launch/*.py')),
                ('share/totet_hybrid_ai/config',glob('config/*.yaml')),
                ('share/totet_hybrid_ai/deploy',glob('deploy/*'))],
    package_data={'totet_hybrid_ai':['web/*']},install_requires=['setuptools'],zip_safe=False,
    maintainer='totet',maintainer_email='totet@example.invalid',description='Observer-only Nav2 DL RL diagnostics',
    license='Apache-2.0',entry_points={'console_scripts':[
        'hybrid_observer=totet_hybrid_ai.node:main','hybrid_tools=totet_hybrid_ai.tools:main']})
