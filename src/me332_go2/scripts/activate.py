#!/usr/bin/env python3
"""Queue an atomic controller switch before resuming Gazebo."""
import rclpy
from controller_manager_msgs.srv import SwitchController
from std_srvs.srv import Empty


def main():
    rclpy.init()
    node = rclpy.create_node('activate_go2')
    switch = node.create_client(SwitchController, '/controller_manager/switch_controller')
    resume = node.create_client(Empty, '/unpause_physics')
    if not switch.wait_for_service(timeout_sec=15) or not resume.wait_for_service(timeout_sec=15):
        raise RuntimeError('Missing controller manager or Gazebo unpause service')
    request = SwitchController.Request()
    request.activate_controllers = node.declare_parameter(
        'controllers', rclpy.Parameter.Type.STRING_ARRAY).value
    request.strictness = request.STRICT
    request.timeout.sec = 20
    result = switch.call_async(request)
    # Controller manager completes the pending switch on the next physics tick.
    rclpy.spin_until_future_complete(node, result, timeout_sec=0.3)
    unpause = resume.call_async(Empty.Request())
    rclpy.spin_until_future_complete(node, unpause, timeout_sec=5)
    rclpy.spin_until_future_complete(node, result, timeout_sec=20)
    if not unpause.done() or not result.done() or not result.result().ok:
        raise RuntimeError('Failed to start physics with active Go2 controllers')
    node.get_logger().info('Go2 controllers active')
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
