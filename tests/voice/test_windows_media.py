import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

from services.agent.media import MediaAction, Output

try:
    if sys.platform == "win32":
        from services.agent import windows_media as win
    else:
        win = None
except ImportError:
    win = None


@unittest.skipIf(win is None, "optional Windows media dependencies")
class WindowsMediaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.target = Output("new", "Speakers", 45, False)
        self.route = Mock()
        self.backend = win.WindowsMedia(self.route)
        self.initial = {win.ERole.eConsole: "one", win.ERole.eMultimedia: "two"}
        self.state = self.initial.copy()
        self.backend._defaults = Mock(side_effect=self.state.copy)
        self.policy = self.enterContext(patch.object(win.comtypes, "CoCreateInstance")).return_value
        self.policy.SetDefaultEndpoint.side_effect = self.set_default

    def set_default(self, device_id, role):
        self.state[win.ERole(role)] = device_id

    def test_commit_after_both_roles_change(self):
        self.assertTrue(self.backend.change(self.target, MediaAction.SWITCH, 45))
        self.assertEqual(self.state, dict.fromkeys(self.initial, "new"))
        self.route.assert_called_once_with("Speakers")
        self.route.return_value.assert_called_once_with()

    def test_rollback_if_windows_ignores_second_change(self):
        def partial(device_id, role):
            if role == win.ERole.eConsole.value:
                self.set_default(device_id, role)
        self.policy.SetDefaultEndpoint.side_effect = partial
        with self.assertRaises(OSError):
            self.backend.change(self.target, MediaAction.SWITCH, 45)
        self.assertEqual(self.state, self.initial)
        self.route.return_value.assert_not_called()

    def test_verify_volume_and_guard_against_device_change(self):
        with patch.object(win, "AudioUtilities") as api:
            device = api.GetSpeakers.return_value
            volume = device.EndpointVolume
            device.id = "other"
            self.assertFalse(self.backend.change(self.target, MediaAction.SET, 30))
            volume.SetMasterVolumeLevelScalar.assert_not_called()
            device.id = "new"
            volume.GetMasterVolumeLevelScalar.return_value = .45
            self.assertFalse(self.backend.change(self.target, MediaAction.SET, 30))
            volume.SetMasterVolumeLevelScalar.assert_called_once_with(.3, None)

    async def test_transport(self):
        with patch.object(win, "GlobalSystemMediaTransportControlsSessionManager") as api:
            manager = Mock()
            api.request_async = AsyncMock(return_value=manager)
            session = manager.get_current_session.return_value
            session.try_pause_async = AsyncMock(return_value=False)
            self.assertFalse(await self.backend.transport(MediaAction.PAUSE))
            session.try_pause_async.assert_awaited_once()
            manager.get_current_session.return_value = None
            self.assertIsNone(await self.backend.transport(MediaAction.PLAY))
