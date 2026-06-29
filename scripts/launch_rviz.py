#!/usr/bin/env python3.10
"""
PC 端一键启动：Zenoh TF 桥接 + 等待 odometry + RViz。

启动后自动：
1. 创建 TF 桥接（订阅机器人 odometry，发布 odom→base_link + odom→rslidar_head）
2. 等待 odometry 数据到达（最多 30s）
3. 启动 RViz2 加载预配置的 m1_lio_sam_nav2.rviz

用法:
    source /opt/ros/humble/setup.bash
    export RMW_IMPLEMENTATION=rmw_zenoh_cpp
    export ZENOH_SESSION_CONFIG_URI=/tmp/zenoh_pc.json
    export ROS_DOMAIN_ID=66
    export DISPLAY=:0
    /usr/bin/python3.10 launch_rviz.py
"""

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import rclpy
from nav_msgs.msg import Odometry
from geometry_msgs.msg import TransformStamped
from tf2_ros import TransformBroadcaster

# ── Environment setup ──────────────────────────────────────────────
os.environ.setdefault("RMW_IMPLEMENTATION", "rmw_zenoh_cpp")
os.environ.setdefault("ROS_DOMAIN_ID", "66")
os.environ.setdefault("DISPLAY", ":0")

ZENOH_CFG = os.environ.get("ZENOH_SESSION_CONFIG_URI")
if not ZENOH_CFG:
    print("ERROR: $ZENOH_SESSION_CONFIG_URI not set", file=sys.stderr)
    sys.exit(1)

# RViz config path — relative to this script's skill directory
SKILL_DIR = Path(__file__).resolve().parent.parent
RVIZ_CONFIG = os.environ.get(
    "RVIZ_CONFIG",
    str(SKILL_DIR / "templates" / "m1_lio_sam_nav2.rviz"),
)

# ── TF Bridge ──────────────────────────────────────────────────────
rclpy.init()
node = rclpy.create_node("pc_rviz_bridge")
br = TransformBroadcaster(node)

HEAD_X: float = 0.4043  # rslidar_head x offset from base_link
HEAD_Z: float = -0.0377  # rslidar_head z offset from base_link

odom_count: int = 0
odom_lock = threading.Lock()


def tf_callback(msg: Odometry) -> None:
    global odom_count
    with odom_lock:
        odom_count += 1
    stamp = msg.header.stamp
    p = msg.pose.pose.position
    o = msg.pose.pose.orientation

    # odom → base_link
    t = TransformStamped()
    t.header.stamp = stamp
    t.header.frame_id = "odom"
    t.child_frame_id = "base_link"
    t.transform.translation.x = p.x
    t.transform.translation.y = p.y
    t.transform.translation.z = p.z
    t.transform.rotation = o
    br.sendTransform(t)

    # odom → rslidar_head (for point cloud rendering)
    th = TransformStamped()
    th.header.stamp = stamp
    th.header.frame_id = "odom"
    th.child_frame_id = "rslidar_head"
    th.transform.translation.x = p.x + HEAD_X
    th.transform.translation.y = p.y
    th.transform.translation.z = p.z + HEAD_Z
    th.transform.rotation = o
    br.sendTransform(th)


node.create_subscription(Odometry, "/lio_sam/mapping/odometry", tf_callback, 10)
print("TF bridge: odom → base_link + rslidar_head")

# ── Spin bridge in daemon thread ───────────────────────────────────
def spin_bridge() -> None:
    while True:
        rclpy.spin_once(node, timeout_sec=0.05)


threading.Thread(target=spin_bridge, daemon=True).start()

# ── Wait for odometry ──────────────────────────────────────────────
print("Waiting for odometry from robot...")
for i in range(60):  # max 30 s
    time.sleep(0.5)
    if odom_count > 3:
        print(f"  Odometry OK ({odom_count} msgs in {i / 2:.0f}s)")
        break
    if i % 10 == 0:
        print(f"  waiting... ({i / 2:.0f}s)")
else:
    print("WARNING: No odometry after 30s — starting RViz anyway")

# Extra settle time for TF propagation
time.sleep(3)

# ── Launch RViz ────────────────────────────────────────────────────
print(f"Launching RViz with config: {RVIZ_CONFIG}")
rviz_proc = subprocess.Popen(
    ["rviz2", "-d", RVIZ_CONFIG],
    env=os.environ,
)

print(f"RViz PID={rviz_proc.pid} — Press Ctrl+C to stop")
try:
    rviz_proc.wait()
except KeyboardInterrupt:
    print("\nShutting down...")
    rviz_proc.terminate()
    rviz_proc.wait(timeout=5)

node.destroy_node()
rclpy.shutdown()
