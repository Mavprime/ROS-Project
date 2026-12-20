"""Check the running course before moving or resuming an armed recording."""
from time import monotonic

import rclpy
from std_msgs.msg import String
from std_srvs.srv import Empty


def cross_stairs():
    """Run the installed stair gait while the arm controller holds its last goal."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(sys.argv[0]).absolute().parent))
    from crawl import Crawl
    walker = Crawl()
    try:
        walker.run()
    finally:
        walker.node.destroy_node()


def require_mode(node, expected):
    modes = []
    sub = node.create_subscription(String, '/me332/ready', lambda msg: modes.append(msg.data), 1)
    deadline = monotonic()+5
    try:
        while not modes and monotonic()<deadline:
            rclpy.spin_once(node, timeout_sec=.1)
    finally:
        node.destroy_subscription(sub)
    if not modes:
        raise RuntimeError('No ready Go2. Source tools/go2-env.bash and wait for Go2 controllers active.')
    mode, _, hold = modes[-1].partition('/')
    options = {
        'scara': 'scara:=true',
        'seven_mission': 'seven:=true mission:=true',
        'mission': 'mission:=true', 'course': 'arm:=true navigation:=true',
        'red': 'arm:=true heading:=0.25 tray:=true',
        'green': 'arm:=true heading:=1.26 fixture:=green',
        'blue': 'arm:=true heading:=0.73 fixture:=blue',
        'crawl': 'crawl:=true',
    }
    if mode != expected:
        raise RuntimeError(f'Current setup is {mode}. Restart with ros2 launch me332_go2 '
                           f'course.launch.py gui:=true {options[expected]}')
    if hold:
        resume = node.create_client(Empty, '/unpause_physics')
        if not resume.wait_for_service(timeout_sec=3):
            raise RuntimeError('Missing Gazebo unpause service')
        future = resume.call_async(Empty.Request())
        rclpy.spin_until_future_complete(node, future, timeout_sec=4)
        if not future.done() or future.exception():
            raise RuntimeError('Could not unpause Gazebo')
        node.destroy_client(resume)
