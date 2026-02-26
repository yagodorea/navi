"""Audio utilities for device detection and management."""
import sounddevice as sd
from typing import Optional, List, Dict


def list_audio_devices() -> None:
    """List all available audio devices with their indices and capabilities."""
    print("\n=== Available Audio Devices ===\n")
    devices = sd.query_devices()

    for idx, device in enumerate(devices):
        print(f"Device {idx}: {device['name']}")
        print(f"  Max Input Channels: {device['max_input_channels']}")
        print(f"  Max Output Channels: {device['max_output_channels']}")
        print(f"  Default Sample Rate: {device['default_samplerate']}")
        print()


def find_device_by_name(name: str, input_device: bool = True) -> Optional[int]:
    """
    Find device index by name (partial match, case-insensitive).

    Args:
        name: Device name or partial name to search for
        input_device: If True, only consider devices with input channels

    Returns:
        Device index if found, None otherwise
    """
    devices = sd.query_devices()
    name_lower = name.lower()

    for idx, device in enumerate(devices):
        if name_lower in device['name'].lower():
            if input_device and device['max_input_channels'] > 0:
                return idx
            elif not input_device and device['max_output_channels'] > 0:
                return idx

    return None


def get_device_info(device_index: Optional[int] = None) -> Dict:
    """
    Get information about a specific audio device.

    Args:
        device_index: Device index (None for default)

    Returns:
        Device information dictionary
    """
    return sd.query_devices(device_index)


def get_default_input_device() -> int:
    """Get the default input device index."""
    return sd.default.device[0]


def get_default_output_device() -> int:
    """Get the default output device index."""
    return sd.default.device[1]


def find_virtual_audio_device() -> Optional[int]:
    """
    Automatically detect virtual audio devices (BlackHole, Soundflower, etc.).

    Searches for common virtual audio device names used for system audio capture.

    Returns:
        Device index if found, None otherwise
    """
    # List of known virtual audio device names (in order of preference)
    virtual_device_names = [
        "BlackHole",
        "Soundflower",
        "VB-Cable",
        "Virtual Audio",
        "Loopback"
    ]

    for device_name in virtual_device_names:
        device_index = find_device_by_name(device_name, input_device=True)
        if device_index is not None:
            device_info = get_device_info(device_index)
            return device_index

    return None


def get_device_name(device_index: Optional[int]) -> str:
    """
    Get the name of an audio device.

    Args:
        device_index: Device index (None for default)

    Returns:
        Device name
    """
    try:
        device_info = get_device_info(device_index)
        return device_info['name']
    except Exception:
        return "Unknown Device"


if __name__ == "__main__":
    # When run as a script, list all devices
    list_audio_devices()
    print("\n=== Default Devices ===")
    print(f"Default Input Device: {get_default_input_device()}")
    print(f"Default Output Device: {get_default_output_device()}")
