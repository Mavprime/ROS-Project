#!/usr/bin/env python3
"""Queue an atomic controller switch before resuming Gazebo."""
import time
import rclpy
from rclpy.executors import ExternalShutdownException
from std_msgs.msg import String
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
    mode = node.declare_parameter('mode', 'course').value
    # A small continuous stance drift consumes the mission reach margin
    # while the operator is preparing audio or recording the GUI.
    if mode in ('mission', 'seven_mission', 'red', 'green', 'blue', 'scara') and node.declare_parameter('hold', False).value:
        pause = node.create_client(Empty, '/pause_physics')
        if not pause.wait_for_service(timeout_sec=3):
            raise RuntimeError('Missing Gazebo pause service')
        time.sleep(2.5)
        future = pause.call_async(Empty.Request())
        rclpy.spin_until_future_complete(node, future, timeout_sec=4)
        if not future.done() or future.exception():
            raise RuntimeError('Could not hold starting pose')
        mode += '/hold'
        node.get_logger().info('Holding starting pose. A matching arm command resumes physics.')
    ready = node.create_publisher(String, '/me332/ready', 1)
    node.create_timer(.3, lambda: ready.publish(String(data=mode)))
    node.get_logger().info(f'Go2 controllers active. Ready for {mode}')
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
