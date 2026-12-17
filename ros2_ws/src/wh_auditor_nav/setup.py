from setuptools import setup
import os
from glob import glob

package_name = 'wh_auditor_nav'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Veritas Robotics',
    maintainer_email='robotics@veritas.local',
    description='Nav2 integration and waypoint-based inspection manager.',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'warehouse_nav_manager = wh_auditor_nav.warehouse_nav_manager:main',
        ],
    },
)

