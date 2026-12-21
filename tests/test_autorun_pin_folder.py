"""Lead round 25: the autorun hook pin empties its own folder on sync, so it must refuse any folder that is not
its own pin- folder (a test that patched tempfile.mkdtemp once handed it the workspace and it emptied it)."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from harness.tools import autorun


class PinFolder(unittest.TestCase):
    def test_never_syncs_a_folder_it_did_not_make(self):
        ws = Path(tempfile.mkdtemp(prefix="hx_ws_"))
        (ws / "keep.txt").write_text("user file")
        (ws / ".git" / "hooks").mkdir(parents=True)
        ctx = SimpleNamespace(workspace=ws, config=SimpleNamespace(extra={}))
        with mock.patch.object(autorun.tempfile, "mkdtemp", return_value=str(ws)):
            pin = autorun._Pin(ctx)
        self.assertFalse(pin.active)
        self.assertEqual((ws / "keep.txt").read_text(), "user file")


if __name__ == "__main__":
    unittest.main()
