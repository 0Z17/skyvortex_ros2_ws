from setuptools import find_packages, setup


package_name = "skyvortex_test"


setup(
    name=package_name,
    version="0.0.1",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml", "README.md"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="skyvortex_test",
    maintainer_email="user@example.com",
    description="ROS 2 offboard hover tests for PX4 skyvortex SITL.",
    license="BSD-3-Clause",
    entry_points={
        "console_scripts": [
            "ros2_offboard_hover = skyvortex_test.ros2_offboard_hover:main",
            "px4_position_plot_bridge = skyvortex_test.px4_position_plot_bridge:main",
        ],
    },
)
