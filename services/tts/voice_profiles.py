import json
from dataclasses import dataclass
from pathlib import Path
from tts_paths import DATA_DIR


PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_PROFILES_DIR = PROJECT_DIR / "profiles"


class VoiceProfileError(Exception):
    """Raised when a voice profile is invalid or unavailable."""


@dataclass(frozen=True)
class VoiceProfile:
    profile_id: str
    name: str
    role: str
    language: str
    gender: str
    model: str
    generation_method: str
    audio_path: Path
    sample_text: str
    voice_description: str


def _load_profile_file(path: Path) -> VoiceProfile:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VoiceProfileError(
            f"Cannot read profile '{path.name}': {exc}"
        ) from exc

    required_fields = (
        "profile_id",
        "name",
        "role",
        "language",
        "gender",
        "model",
        "generation_method",
        "audio_path",
        "sample_text",
        "voice_description",
    )

    missing = [
        field for field in required_fields
        if not isinstance(data.get(field), str) or not data[field].strip()
    ]

    if missing:
        raise VoiceProfileError(
            f"Profile '{path.name}' is missing fields: {', '.join(missing)}"
        )

    audio_path = Path(data["audio_path"])

    if not audio_path.is_absolute():
        audio_path = DATA_DIR / audio_path

    audio_path = audio_path.resolve()

    # Built-in profiles can be listed before optional user audio is installed.
    if path.parent != DEFAULT_PROFILES_DIR and not audio_path.is_file():
        raise VoiceProfileError(
            f"Audio file not found for '{data['profile_id']}': {audio_path}"
        )

    return VoiceProfile(
        profile_id=data["profile_id"],
        name=data["name"],
        role=data["role"],
        language=data["language"],
        gender=data["gender"],
        model=data["model"],
        generation_method=data["generation_method"],
        audio_path=audio_path,
        sample_text=data["sample_text"],
        voice_description=data["voice_description"],
    )


def load_profiles(
    profiles_dir: Path = DEFAULT_PROFILES_DIR,
) -> dict[str, VoiceProfile]:
    profiles_dir = Path(profiles_dir)

    if not profiles_dir.is_dir():
        raise VoiceProfileError(
            f"Profiles directory not found: {profiles_dir}"
        )

    profiles: dict[str, VoiceProfile] = {}

    for path in sorted(profiles_dir.glob("*.json")):
        profile = _load_profile_file(path)

        if profile.profile_id in profiles:
            raise VoiceProfileError(
                f"Duplicate profile ID: {profile.profile_id}"
            )

        profiles[profile.profile_id] = profile

    return profiles


def get_profile(
    profile_id: str,
    profiles_dir: Path = DEFAULT_PROFILES_DIR,
) -> VoiceProfile:
    profiles = load_profiles(profiles_dir)

    try:
        return profiles[profile_id]
    except KeyError as exc:
        available = ", ".join(sorted(profiles)) or "none"
        raise VoiceProfileError(
            f"Unknown voice profile '{profile_id}'. "
            f"Available profiles: {available}"
        ) from exc


if __name__ == "__main__":
    print("========== ETHERION VOICE PROFILES ==========")

    profiles = load_profiles()

    for profile in profiles.values():
        print(f"\nName:       {profile.name}")
        print(f"ID:         {profile.profile_id}")
        print(f"Role:       {profile.role}")
        print(f"Language:   {profile.language}")
        print(f"Model:      {profile.model}")
        print(f"Audio:      {profile.audio_path}")
        print(f"Audio OK:   {profile.audio_path.is_file()}")

    print(f"\nTotal profiles: {len(profiles)}")
