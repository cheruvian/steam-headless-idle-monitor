import sys
import unittest
from unittest.mock import Mock, patch

import monitor


class PollFinished(Exception):
    pass


class MonitorTest(unittest.TestCase):
    def test_lifecycle_rules(self):
        cases = [
            ("online starts", ["online"], "exited", [], ["start"]),
            ("online unpauses", ["online"], "paused", [], ["unpause"]),
            ("offline stays paused", ["offline"], "paused", [], []),
            ("offline pauses after 30 seconds", ["offline"] * 2, "running", [(1, 2)] * 2, ["pause"]),
            ("incoming traffic resets idle", ["offline"] * 2, "running", [(1, 2), (2, 2)], []),
            ("outgoing traffic resets idle", ["offline"] * 2, "running", [(1, 2), (1, 3)], []),
            ("missing counters reset idle", ["offline"] * 2, "running", [(1, 2), ValueError()], []),
            ("away resets idle", ["offline", "away", "offline"], "running", [(1, 2)] * 2, []),
        ]
        for label, presence, status, counters, expected in cases:
            with self.subTest(label=label):
                action = Mock()
                with (
                    patch.object(sys, "argv", ["monitor", "example", "--steam-id", "0" * 17, "--idle-seconds", "30"]),
                    patch.object(monitor, "get_presence", side_effect=presence),
                    patch.object(monitor, "container_state", return_value=(status, "id", "start")),
                    patch.object(monitor, "network_bytes", side_effect=counters),
                    patch.object(monitor, "set_container_state", action),
                    patch.object(monitor.time, "monotonic", side_effect=[0, 30]),
                    patch.object(monitor.time, "sleep", side_effect=[None] * (len(presence) - 1) + [PollFinished]),
                    patch("builtins.print"),
                    self.assertRaises(PollFinished),
                ):
                    monitor.main()
                self.assertEqual([call.args for call in action.call_args_list],
                                 [(name, "example") for name in expected])
