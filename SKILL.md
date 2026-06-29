---
name: pc-rviz-robot
description: PC 端通过 RViz 跨机可视化调试机器人。Zenoh peer 连接、TF 桥接、一键启动 RViz（含 TF 桥）、Nav2 生命周期激活。
tags: [ros2, zenoh, rviz, m1, robot, pc, cross-machine, tf, nav2]
---

# PC 端 RViz 跨机调试机器人

## 网络要求
- PC 通过 WiFi 连接机器人 AP（如 M1-64F059），获得 192.168.234.x 地址
- 添加路由访问机器人内网：`sudo ip route add 192.168.168.0/24 via 192.168.234.1`
- 路由已持久化到 `/etc/NetworkManager/dispatcher.d/99-robot-route`
- PC 可以同时接有线网上网（双网卡），只要加了上述路由就不会冲突

## 环境要求
- **Python 版本**：必须用 Python 3.10（`/usr/bin/python3.10`）。ROS2 Humble 的 rclpy 不兼容 3.11+
- **ROS2 Humble**：`source /opt/ros/humble/setup.bash`
- **Zenoh RMW**：`ros-humble-rmw-zenoh-cpp` 已安装
- **RViz2**：`ros-humble-rviz2` 已安装

## 核心原理

Zenoh 跨机通信的关键问题：
1. **Topic 声明**可以通过 Zenoh gossip + 路由器在 mesh 间传播（PC 能 `ros2 topic list` 看到机器人话题）
2. **数据消息**（如 `/lio_sam/mapping/odometry`）可以跨机传递
3. **`/tf` 变换**在 Zenoh peer 群组间**不可靠**——PC 收不到机器人端的 TF 广播
4. **解决方案**：在 PC 本地运行 TF 桥接，从 odometry 计算出 `odom→base_link` 和 `odom→rslidar_head` 变换

## 快速启动（一键）

```bash
source /opt/ros/humble/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ZENOH_SESSION_CONFIG_URI=~/.hermes/skills/robotics/pc-rviz-robot/templates/zenoh_pc_config.json
export ROS_DOMAIN_ID=66
export DISPLAY=:0

# 确保机器人可达
ping -c1 192.168.168.100

# 启动（含 TF 桥接 + 等待 odometry + RViz）
/usr/bin/python3.10 ~/.hermes/skills/robotics/pc-rviz-robot/scripts/launch_rviz.py
```

脚本会自动：
1. 创建 Zenoh peer 节点
2. 启动 TF 桥接（订阅 `/lio_sam/mapping/odometry`，发布 `odom→base_link` 和 `odom→rslidar_head`）
3. 等待 odometry 数据到达（最多 30s）
4. 启动 RViz2 并加载预配置的 `m1_lio_sam_nav2.rviz`

## 分步操作

### 1. 仅配置 Zenoh 连接

复制并修改 Zenoh peer 配置：
```bash
cp ~/.hermes/skills/robotics/pc-rviz-robot/templates/zenoh_pc_config.json /tmp/zenoh_pc.json
# 如果需要修改机器人 IP，编辑 /tmp/zenoh_pc.json 中的 tcp/<IP>:7447
```

### 2. 仅运行 TF 桥接（不启动 RViz）

当你想在终端中手动启动 RViz，只运行 TF 桥接：
```bash
source /opt/ros/humble/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ZENOH_SESSION_CONFIG_URI=/tmp/zenoh_pc.json
export ROS_DOMAIN_ID=66
/usr/bin/python3.10 ~/.hermes/skills/robotics/pc-rviz-robot/scripts/tf_bridge.py
```

### 3. 仅启动 RViz（假设 TF 桥接已在后台运行）

```bash
source /opt/ros/humble/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ZENOH_SESSION_CONFIG_URI=/tmp/zenoh_pc.json
rviz2 -d ~/.hermes/skills/robotics/pc-rviz-robot/templates/m1_lio_sam_nav2.rviz
```

### 4. 激活 Nav2 生命周期

当 Nav2 节点已在机器人端运行但处于 unconfigured 状态时：
```bash
source /opt/ros/humble/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ZENOH_SESSION_CONFIG_URI=/tmp/zenoh_pc.json
export ROS_DOMAIN_ID=66
/usr/bin/python3.10 ~/.hermes/skills/robotics/pc-rviz-robot/scripts/activate_nav2.py
```

## 故障排查

### RViz 看不到话题
```bash
# 等待 15s 后检查
source /opt/ros/humble/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ZENOH_SESSION_CONFIG_URI=/tmp/zenoh_pc.json
export ROS_DOMAIN_ID=66
timeout 20 ros2 topic list 2>/dev/null | head -20
```

### "127.0.0.1" 连接警告
`[WARN] Unable to connect to scouted peer tcp/127.0.0.1:XXXXX` — 正常现象，是机器人本地的 peer（PC 不可达）。忽略。

### RViz 报 "Message Filter dropping message: frame 'rslidar_head'"
说明 TF 桥接没在运行，或 odometry 还没到达。检查：
```bash
ros2 topic echo /lio_sam/mapping/odometry --once
ros2 topic echo /tf --once | grep rslidar_head
```

### RViz topic dropdown 为空
RViz 自身的 ROS2 节点也需要 Zenoh gossip — 启动后等 15-20s 话题才会出现在下拉框里。

### Python 3.11 import 报错
```bash
/usr/bin/python3.10 -c "import rclpy; print('OK')"  # 确认用 3.10
```

### 机器人 IP 不通
```bash
ip route get 192.168.168.100  # 确认走 WiFi 而非有线网
# 如果走有线网 → 加路由
sudo ip route add 192.168.168.0/24 via 192.168.234.1 dev <WiFi接口>
```

## 机器人外参

M1 机器人 Airy96 激光雷达相对于 base_link 的位移：
- `base_link → rslidar_head`: x=+0.4043, y=0, z=-0.0377
- `base_link → rslidar_tail`: x=-0.4043, y=0, z=-0.0377

这些值已硬编码在 TF 桥接脚本中。

## 模板和脚本

- `templates/zenoh_pc_config.json` — PC 端 Zenoh peer 配置
- `templates/m1_lio_sam_nav2.rviz` — RViz 显示配置（点云、路径、odometry、TF、2D Goal Pose 工具）
- `scripts/launch_rviz.py` — **一键启动**：TF 桥接 + 等待 odometry + RViz
- `scripts/tf_bridge.py` — 独立 TF 桥接（odom→base_link + odom→rslidar_head）
- `scripts/activate_nav2.py` — Nav2 生命周期激活（PC 端，纯 rclpy）

## 相关技能
- `ros2-zenoh-cross-machine` — Zenoh 跨机通信通用原理
- `m1-liosam-nav2` — M1 机器人端 LIO-SAM + Nav2 部署
- `ros2-operations` — ROS2 操作参考
