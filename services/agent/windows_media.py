"""Windows Core Audio endpoints and the current Windows media session."""

from contextlib import contextmanager, suppress

import comtypes
from pycaw.api.policyconfig import IPolicyConfig
from pycaw.constants import CLSID_CPolicyConfigClient, DEVICE_STATE, EDataFlow, ERole
from pycaw.utils import AudioUtilities
from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager

from .media import MediaAction, Output


@contextmanager
def _audio_errors():
    try:
        yield
    except (comtypes.COMError, AttributeError) as error:
        raise OSError("Windows audio service unavailable") from error


def _snapshot(device):
    endpoint = device.EndpointVolume
    return Output(device.id, device.FriendlyName or "Без названия",
                  round(100 * endpoint.GetMasterVolumeLevelScalar()), bool(endpoint.GetMute()))


class WindowsMedia:
    def __init__(self, prepare_route):
        self.prepare_route = prepare_route

    def current(self):
        with _audio_errors():
            return _snapshot(AudioUtilities.GetSpeakers())

    def outputs(self):
        with _audio_errors():
            devices = AudioUtilities.GetAllDevices(EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value)
            return [_snapshot(d) for d in devices if d]

    @staticmethod
    def _defaults():
        enum = AudioUtilities.GetDeviceEnumerator()
        return {role: enum.GetDefaultAudioEndpoint(EDataFlow.eRender.value, role.value).GetId()
                for role in (ERole.eConsole, ERole.eMultimedia)}

    def _switch(self, target):
        # Resolve the speech route before changing Windows. Device indexes
        # cached by PortAudio may no longer correspond to the current endpoint.
        commit_route = self.prepare_route(target.name)
        previous = self._defaults()
        policy = comtypes.CoCreateInstance(CLSID_CPolicyConfigClient, IPolicyConfig, comtypes.CLSCTX_ALL)
        try:
            for role, device_id in previous.items():
                if device_id != target.id:
                    policy.SetDefaultEndpoint(target.id, role.value)
            if set(self._defaults().values()) != {target.id}:
                raise OSError("Audio endpoint change was not verified")
            commit_route()
        except (OSError, comtypes.COMError):
            for role, device_id in previous.items():
                with suppress(OSError, comtypes.COMError):
                    if self._defaults()[role] == target.id and device_id != target.id:
                        policy.SetDefaultEndpoint(device_id, role.value)
            raise
        return True

    def change(self, device, action, level):
        with _audio_errors():
            if action == MediaAction.SWITCH:
                return self._switch(device)
            active = AudioUtilities.GetSpeakers()
            if active.id != device.id:
                return False
            volume = active.EndpointVolume
            if action == MediaAction.SET:
                volume.SetMasterVolumeLevelScalar(level / 100, None)
                return abs(100 * volume.GetMasterVolumeLevelScalar() - level) <= 1
            if action not in (MediaAction.MUTE, MediaAction.UNMUTE):
                return False
            muted = action == MediaAction.MUTE
            volume.SetMute(int(muted), None)
            return bool(volume.GetMute()) == muted

    async def transport(self, action):
        manager = await GlobalSystemMediaTransportControlsSessionManager.request_async()
        session = manager.get_current_session()
        if session is None:
            return None
        method = {
            MediaAction.PLAY: session.try_play_async,
            MediaAction.PAUSE: session.try_pause_async,
            MediaAction.NEXT: session.try_skip_next_async,
            MediaAction.PREVIOUS: session.try_skip_previous_async,
        }[action]
        return await method()
