#!/usr/bin/env python3.10
"""
PC 端独立 TF 桥接：从机器人 odometry 生成 TF 变换。

订阅 /lio_sam/mapping/odometry，发布：
  - odom → base_link
  - odom → rslidar_head

用法:
    source /opt/ros/humble/setup.bash
    export RMW_IMPLEMENTATION=rmw_zenoh_cpp
    export ZENOH_SESSION_CONFIG_URI=/tmp/zenoh_pc.json
    export ROS_DOMAIN_ID=66
    /usr/bin/python3.10 tf_bridge.py
"""

import os
import sys

import rclpy
from nav_msgs.msg import Odometry
from geometry_msgs.msg import TransformStamped
from tf2_ros import TransformBroadcaster

os.environ.setdefault("RMW_IMPLEMENTATION", "rmw_zenoh_cpp")
os.environ.setdefault("ROS_DOMAIN_ID", "66")

if "ZENOH_SESSION_CONFIG_URI" not in os.environ:
    print("ERROR: $ZENOH_SESSION_CONFIG_URI not set", file=sys.stderr)
    sys.exit(1)

rclpy.init()
node = rclpy.create_node("pc_tf_bridge")
br = TransformBroadcaster(node)

HEAD_X: float = 0.4043
HEAD_Z: float = -0.0377


def callback(msg: Odometry) -> None:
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

    # odom → rslidar_head
    th = TransformStamped()
    th.header.stamp = stamp
    th.header.frame_id = "odom"
    th.child_frame_id = "rslidar_head"
    th.transform.translation.x = p.x + HEAD_X
    th.transform.translation.y = p.y
    th.transform.translation.z = p.z + HEAD_Z
    th.transform.rotation = o
    br.sendTransform(th)


node.create_subscription(Odometry, "/lio_sam/mapping/odometry", callback, 10)
print("TF bridge: odom → base_link + rslidar_head")
rclpy.spin(node)
