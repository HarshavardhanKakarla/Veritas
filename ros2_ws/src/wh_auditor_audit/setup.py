from setuptools import setup

package_name = 'wh_auditor_audit'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Veritas Robotics',
    maintainer_email='robotics@veritas.local',
    description='Audit engine, database sync, and dashboard bridge nodes.',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'audit_engine_node = wh_auditor_audit.audit_engine_node:main',
            'db_sync_node = wh_auditor_audit.db_sync_node:main',
            'dashboard_bridge_node = wh_auditor_audit.dashboard_bridge_node:main',
        ],
    },
)

