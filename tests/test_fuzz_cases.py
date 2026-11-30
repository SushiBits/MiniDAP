import os
import subprocess
import sys
import types
import unittest
from unittest import mock

import fuzz_case


class FuzzCaseTests(unittest.TestCase):
    def test_packets_fit_the_64_byte_report(self):
        for name, (_, packets) in fuzz_case.CASES.items():
            for packet in packets:
                with self.subTest(case=name):
                    self.assertLessEqual(len(packet), 64)
                    self.assertTrue(all(0 <= value <= 255 for value in packet))

    def test_target_disconnection_confirmation_required(self):
        result = subprocess.run(
            [sys.executable, fuzz_case.__file__, "--case", "swd_clock_zero"],
            capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--target-disconnected", result.stderr)

    def test_swd_case_does_not_send_setup_sequences(self):
        lab = mock.Mock()
        lab.connect.return_value = 1
        lab.raw.return_value = (bytes([0x11, 0xFF]), 0.1)
        fake_module = types.SimpleNamespace(DapLab=mock.Mock(return_value=lab))
        with mock.patch.dict(sys.modules, {"dap_lab": fake_module}), \
                mock.patch.object(sys, "argv", ["fuzz_case.py", "--case",
                                               "swd_clock_zero", "--target-disconnected"]), \
                mock.patch.object(fuzz_case.os, "_exit", side_effect=SystemExit) as exit_process:
            with self.assertRaises(SystemExit):
                fuzz_case.main()
        exit_process.assert_called_once_with(0)
        lab.connect.assert_called_once_with(1)
        lab.raw.assert_called_once_with([0x11, 0, 0, 0, 0], timeout_ms=5000)
        lab.swj_sequence.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows HID client")
    def test_oversized_report_rejected_before_io(self):
        import dap_hid

        device = object.__new__(dap_hid.DapHid)
        device.out_len = 65
        with mock.patch.object(device, "_io") as io:
            with self.assertRaises(ValueError):
                device.xfer(bytes(65))
            io.assert_not_called()


if __name__ == "__main__":
    unittest.main()
