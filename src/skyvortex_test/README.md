# Skyvortex SITL hover test

This directory contains two hover-control examples for the PX4 `gz_skyvortex`
SITL target:

- `skyvortex_test.ros2_offboard_hover`: ROS 2/DDS offboard control, following the
  official PX4 ROS 2 offboard example pattern.
- `takeoff_hover.py`: a small legacy MAVLink/pymavlink helper kept for direct
  MAVLink experiments.

## ROS 2 offboard control

The ROS 2 node publishes:

- `/fmu/in/offboard_control_mode`
- `/fmu/in/trajectory_setpoint`
- `/fmu/in/vehicle_command`

It also subscribes to:

- `/fmu/out/vehicle_local_position`
- `/fmu/out/vehicle_status`

Start PX4 SITL:

```bash
cd /home/z017/proj/PX4-fully-actuated-v1.15.2
make px4_sitl gz_skyvortex
```

In another terminal, start the XRCE-DDS Agent if your PX4 launch does not start
one automatically:

```bash
MicroXRCEAgent udp4 -p 8888
```

Build this package in a ROS 2 workspace that also contains a PX4-version-matched
`px4_msgs` package:

```bash
cd /home/z017/proj
source /opt/ros/humble/setup.bash
colcon build --packages-select px4_msgs skyvortex_test
source install/local_setup.bash
```

Run the hover node:

```bash
ros2 run skyvortex_test ros2_offboard_hover
```

Useful parameter overrides:

```bash
ros2 run skyvortex_test ros2_offboard_hover --ros-args -p height:=3.0
ros2 run skyvortex_test ros2_offboard_hover --ros-args -p height:=3.0 -p hover_duration:=30.0 -p land_after_hover:=true
ros2 run skyvortex_test ros2_offboard_hover --ros-args -p target_x:=1.0 -p target_y:=0.0 -p yaw:=0.0
```

The node sends 10 warmup setpoints at 10 Hz, switches PX4 to `OFFBOARD`, arms,
and keeps streaming a NED `TrajectorySetpoint` of `[target_x, target_y,
-height]`. In NED, negative `z` is above the takeoff point.

## Direct MAVLink helper

Start the simulator as above, then run:

```bash
cd /home/z017/proj/skyvortex_test
python3 takeoff_hover.py --height 3 --duration 30
python3 takeoff_hover.py --height 5 --duration 60 --land
```

The MAVLink script streams local NED position setpoints, switches PX4 to
`OFFBOARD`, arms the vehicle, climbs to the requested height above the takeoff
point, then keeps publishing the same setpoint for the hover duration. If
`pymavlink` is not installed globally, it first tries the adjacent PX4
`.venv-px4` environment and then the copy bundled inside the PX4 source tree.
Set `PX4_ROOT=/path/to/PX4` if the PX4 directory is somewhere else.
