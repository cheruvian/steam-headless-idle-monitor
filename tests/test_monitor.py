import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

import monitor


class PollFinished(Exception):
    pass


class MonitorTest(unittest.TestCase):
    def test_last_stream_event(self):
        stopped = "[date][time] >>> Stopped desktop stream\r\n"
        started = "[date][time] Streaming started to client\r\n"
        for events, expected in ((stopped, True), (stopped + started, False),
                                 (started + stopped, True), ("", False)):
            with self.subTest(events=events), patch.object(monitor, "output", return_value=events):
                self.assertEqual(monitor.stream_stopped("id"), expected)

    def test_lifecycle_rules(self):
        cases = [
            ("online starts", "online", "exited", False, "start"),
            ("online unpauses", "online", "paused", False, "unpause"),
            ("offline stays paused", "offline", "paused", True, None),
            ("offline pauses on stop", "offline", "running", True, "pause"),
            ("offline leaves active stream alone", "offline", "running", False, None),
            ("offline with no log evidence", "offline", "running", subprocess.CalledProcessError(1, "grep"), None),
            ("away leaves running", "away", "running", True, None),
        ]
        for label, presence, status, stopped, expected in cases:
            with self.subTest(label=label):
                action = Mock()
                with (
                    patch.object(sys, "argv", ["monitor", "example", "--steam-id", "0" * 17]),
                    patch.object(monitor, "get_presence", return_value=presence),
                    patch.object(monitor, "container_state", return_value=(status, "id", "start")),
                    patch.object(monitor, "stream_stopped", side_effect=[stopped]),
                    patch.object(monitor, "set_container_state", action),
                    patch.object(monitor.time, "sleep", side_effect=PollFinished),
                    patch("builtins.print"),
                    self.assertRaises(PollFinished),
                ):
                    monitor.main()
                self.assertEqual([call.args for call in action.call_args_list],
                                 [(expected, "id")] if expected else [])
