# Skyvortex PX4 ROS 2 Workspace

这是一个面向 PX4 1.15 `gz_skyvortex` 机型的 ROS 2 工作区，包含：

- `src/px4_msgs`: 与 PX4 1.15 匹配的 ROS 2 消息定义。
- `src/skyvortex_test`: Skyvortex 的 ROS 2 Offboard 悬停控制节点、位置绘图桥接节点，以及一个 MAVLink 直连悬停示例。
- `start_skyvortex_*.sh`: 常用启动脚本。

本文假设 PX4 1.15 固件已经正确安装并能运行 `make px4_sitl gz_skyvortex`。

## 环境要求

- Ubuntu 24.04 + ROS 2 Jazzy，或你本机已经适配好的 ROS 2 环境。
- PX4 1.15 源码已经编译并能启动 `gz_skyvortex`。
- Gazebo Sim 可用，例如 `gz-harmonic`。
- Micro XRCE-DDS Agent 已安装到 `PATH`，或已经在本机编译。

如果使用其他 ROS 2 版本，请把下面命令中的 `/opt/ros/jazzy/setup.bash` 改成你的发行版路径。

## 获取仓库

```bash
git clone --recurse-submodules https://github.com/0Z17/skyvortex_ros2_ws.git
cd skyvortex_ros2_ws
```

如果已经普通 clone 了仓库，请补拉子模块：

```bash
git submodule update --init --recursive
```

## 配置 PX4 路径

脚本默认会尝试使用相邻目录中的 `../PX4-fully-actuated-v1.15.2`。如果你的 PX4 在其他位置，请设置：

```bash
export PX4_ROOT=/path/to/PX4-1.15
```

如果 Micro XRCE-DDS Agent 不在 `PATH`，也可以指定：

```bash
export MICRO_XRCE_AGENT=/path/to/Micro-XRCE-DDS-Agent/build/MicroXRCEAgent
```

## 构建 ROS 2 工作区

如果当前 shell 激活了 conda，建议先退出，避免 ROS 2 消息生成使用到错误的 Python 环境。

```bash
conda deactivate 2>/dev/null || true
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/local_setup.bash
```

## 一键部署流程

打开三个终端，均进入本仓库根目录。

### 终端 1：启动 PX4 Skyvortex SITL

```bash
export PX4_ROOT=/path/to/PX4-1.15
./start_skyvortex_sim.sh
```

看到 PX4 和 Gazebo 正常启动后，继续下一步。

### 终端 2：启动 DDS Agent

如果 PX4 启动过程已经自动启动 Agent，可以跳过这一步。否则运行：

```bash
./start_skyvortex_dds_agent.sh
```

默认 UDP 端口为 `8888`，与 PX4 ROS 2 bridge 默认设置匹配。

### 终端 3：启动 ROS 2 Offboard 悬停

```bash
./start_skyvortex_hover.sh --ros-args -p height:=3.0
```

常用参数：

```bash
./start_skyvortex_hover.sh --ros-args -p height:=3.0 -p hover_duration:=30.0 -p land_after_hover:=true
./start_skyvortex_hover.sh --ros-args -p target_x:=1.0 -p target_y:=0.0 -p height:=3.0 -p yaw:=0.0
```

节点会先持续发送 Offboard setpoint，然后切换 PX4 到 `OFFBOARD`，解锁飞机，并保持 NED 坐标系下的位置 setpoint `[target_x, target_y, -height]`。PX4 NED 坐标中，向上飞行对应负 `z`。

## 位置曲线绘图

PX4 原始 topic 使用自定义消息和 PX4 QoS，直接在 `rqt_plot` 中使用不太方便。可以启动桥接节点，把本地位置转成标准 `std_msgs/Float32` topic：

```bash
./start_skyvortex_plot_bridge.sh
```

然后在 `rqt_plot` 中查看：

```text
/skyvortex/local_position/x/data
/skyvortex/local_position/y/data
/skyvortex/local_position/z_ned/data
/skyvortex/local_position/altitude/data
```

其中 `z_ned` 是 PX4 本地 NED 坐标，向上为负；`altitude` 发布为 `-z_ned`，向上为正。

## MAVLink 直连悬停示例

如果只想绕过 ROS 2，用 MAVLink 直接测试：

```bash
python3 src/skyvortex_test/takeoff_hover.py --height 3 --duration 30
python3 src/skyvortex_test/takeoff_hover.py --height 5 --duration 60 --land
```

默认连接字符串为 `udpin:0.0.0.0:14540`。如需修改：

```bash
python3 src/skyvortex_test/takeoff_hover.py --connect udpin:0.0.0.0:14540 --height 3 --duration 30
```

## 常见问题

### `gz command not found`

Gazebo Sim 没有安装或不在 `PATH`。Ubuntu 24.04 + ROS 2 Jazzy 常用：

```bash
sudo apt install gz-harmonic
```

### `MicroXRCEAgent not found`

安装 Micro XRCE-DDS Agent，或设置：

```bash
export MICRO_XRCE_AGENT=/path/to/Micro-XRCE-DDS-Agent/build/MicroXRCEAgent
```

### ROS 2 找不到 `px4_msgs`

重新构建并 source 工作区：

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/local_setup.bash
```

### Offboard 无法切入或自动退出

确认：

- `start_skyvortex_dds_agent.sh` 正常连接 PX4。
- `ros2 topic echo /fmu/out/vehicle_status` 能收到数据。
- Offboard 节点持续运行，没有被 Ctrl+C 停止。
- PX4 中 `gz_skyvortex` 已正常起飞前准备，仿真没有暂停。
