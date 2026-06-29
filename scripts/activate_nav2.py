#!/usr/bin/env python3.10
"""
PC 端激活 Nav2 生命周期节点（Zenoh 跨机）。

Zenoh 下 `ros2 lifecycle set` CLI 会因 gossip 超时而失败。
用这个持久化的 rclpy 节点等待每个服务出现后再激活。

用法:
    source /opt/ros/humble/setup.bash
    export RMW_IMPLEMENTATION=rmw_zenoh_cpp
    export ZENOH_SESSION_CONFIG_URI=/tmp/zenoh_pc.json
    export ROS_DOMAIN_ID=66
    /usr/bin/python3.10 activate_nav2.py
"""

import os
import sys
import time

import rclpy
from lifecycle_msgs.srv import ChangeState

os.environ.setdefault("RMW_IMPLEMENTATION", "rmw_zenoh_cpp")
os.environ.setdefault("ROS_DOMAIN_ID", "66")

if "ZENOH_SESSION_CONFIG_URI" not in os.environ:
    print("ERROR: $ZENOH_SESSION_CONFIG_URI not set", file=sys.stderr)
    sys.exit(1)

rclpy.init()
node = rclpy.create_node("nav2_activator")

targets = [
    "/controller_server",
    "/planner_server",
    "/behavior_server",
    "/bt_navigator",
]

for target in targets:
    client = node.create_client(ChangeState, target + "/change_state")

    # Wait for service (up to 30s)
    for attempt in range(30):
        if client.wait_for_service(timeout_sec=1.0):
            print(f"{target}: ready ({attempt}s)")
            break
        time.sleep(1)
    else:
        print(f"{target}: TIMEOUT — service not found after 30s")
        node.destroy_client(client)
        continue

    # configure → activate
    for transition_name, transition_id in [
        ("configure", 1),
        ("activate", 3),
    ]:
        req = ChangeState.Request()
        req.transition.id = transition_id
        future = client.call_async(req)
        rclpy.spin_until_future_complete(node, future, timeout_sec=5.0)
        ok = future.result() and future.result().success
        print(f"  {transition_name}: {'OK' if ok else 'FAIL'}")

    node.destroy_client(client)

node.destroy_node()
rclpy.shutdown()
