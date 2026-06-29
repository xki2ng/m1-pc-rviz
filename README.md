# M1 PC RViz — 跨机可视化调试 M1 机器人

PC 端通过 RViz 跨机可视化调试 M1 机器人（NVIDIA Jetson Orin NX）。

## 原理

- 机器人端运行 LIO-SAM + Nav2，通过 Zenoh 协议跨机通信
- PC 通过 WiFi 连接机器人 AP，以 Zenoh peer 模式加入 ROS2 网络
- `/tf` 变换在 Zenoh 跨机时不可靠，需在 PC 本地运行 TF 桥接
- 桥接从 `/lio_sam/mapping/odometry` 计算 `odom→base_link` 和 `odom→rslidar_head`

## 一键启动

```bash
source /opt/ros/humble/setup.bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ZENOH_SESSION_CONFIG_URI=$(pwd)/templates/zenoh_pc_config.json
export ROS_DOMAIN_ID=66
export DISPLAY=:0

# 确保机器人可达
ping -c1 192.168.168.100

# 启动（TF 桥接 + 等待 odometry + RViz）
/usr/bin/python3.10 scripts/launch_rviz.py
```

## 文件

- `scripts/launch_rviz.py` — 一键启动（TF桥接 + 等odometry + RViz）
- `scripts/tf_bridge.py` — 独立 TF 桥接（后台运行，手动开RViz）
- `scripts/activate_nav2.py` — PC 端激活 Nav2 生命周期
- `templates/zenoh_pc_config.json` — Zenoh peer 配置（连 192.168.168.100:7447）
- `templates/m1_lio_sam_nav2.rviz` — RViz 显示布局
- `SKILL.md` — 完整文档（原理、分步操作、故障排查）

## 环境要求

- PC: Ubuntu 22.04 + ROS2 Humble
- 机器人: NVIDIA Jetson Orin NX + LIO-SAM + Nav2 + Zenoh router
- 网络: PC WiFi 连接机器人 AP，添加路由 `192.168.168.0/24 via 192.168.234.1`

## 机器人端配套

详见 [m1-liosam-nav2](https://github.com/xki2ng/m1-liosam-nav2)（即将上传）
