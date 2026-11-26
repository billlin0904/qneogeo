"""Physical-input client for qneogeo's headless FBNeo training runtime."""

import ctypes
from pathlib import Path


# Field order comes from kof_env_joypad_state. Values are physical input bits.
_JOYPAD_FIELDS = (
    ("up", 0x010),
    ("down", 0x020),
    ("left", 0x040),
    ("right", 0x080),
    ("a", 0x001),
    ("b", 0x100),
    ("c", 0x002),
    ("d", 0x200),
    ("start", 0x008),
    ("coin", 0x004),
)
_JOYPAD_MASK = sum(bit for _, bit in _JOYPAD_FIELDS)


class _JoypadState(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint8) for name, _ in _JOYPAD_FIELDS]

    @classmethod
    def from_mask(cls, mask: int):
        if mask & ~_JOYPAD_MASK:
            raise ValueError(f"Unsupported physical input bits: {mask:#x}")
        return cls(*(bool(mask & bit) for _, bit in _JOYPAD_FIELDS))


class FbneoClient:
    """Use one active runtime per process; the core owns global emulation state."""

    def __init__(self, runtime_path, core_path, rom_path, system_dir, save_dir):
        runtime = Path(runtime_path).resolve(strict=True)
        core = Path(core_path).resolve(strict=True)
        rom = Path(rom_path).resolve(strict=True)
        system = Path(system_dir).resolve(strict=True)
        saves = Path(save_dir).resolve()
        saves.mkdir(parents=True, exist_ok=True)

        self._dll = ctypes.CDLL(str(runtime))
        self._configure_api()
        self._handle = self._dll.kof_env_create()
        if not self._handle:
            raise RuntimeError("FBNeo could not allocate a training environment")

        try:
            self._check(self._dll.kof_env_load_core(self._handle, str(core)), "load core")
            self._check(
                self._dll.kof_env_load_game(self._handle, str(rom), str(system), str(saves)),
                "load game",
            )
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self) -> None:
        if self._handle:
            self._dll.kof_env_destroy(self._handle)
            self._handle = None

    def step(self, p1_mask: int, p2_mask: int) -> None:
        """Set physical input for both players and advance exactly one emulated frame."""
        p1 = _JoypadState.from_mask(p1_mask)
        p2 = _JoypadState.from_mask(p2_mask)
        self._dll.kof_env_set_joypad_for_port(self._handle, 0, ctypes.byref(p1))
        self._dll.kof_env_set_joypad_for_port(self._handle, 1, ctypes.byref(p2))
        self._check(self._dll.kof_env_run_frames(self._handle, 1), "run frame")

    def ram(self) -> bytes:
        """Copy the core's raw, word-swapped 68000 system RAM."""
        size = self._dll.kof_env_system_ram_size(self._handle)
        if not size:
            raise RuntimeError("FBNeo returned no system RAM")
        buffer = ctypes.create_string_buffer(size)
        self._check(self._dll.kof_env_copy_system_ram(self._handle, buffer, size), "copy RAM")
        return buffer.raw

    def save(self, path) -> None:
        self._check(self._dll.kof_env_save_state(self._handle, str(Path(path).resolve())), "save state")

    def load(self, path) -> None:
        state_path = Path(path).resolve(strict=True)
        self._check(self._dll.kof_env_load_state(self._handle, str(state_path)), "load state")

    def reset(self) -> None:
        self._check(self._dll.kof_env_reset(self._handle), "reset")

    def _check(self, result: int, operation: str) -> None:
        if result:
            return
        error = self._dll.kof_env_last_error(self._handle)
        detail = error.decode("utf-8", errors="replace") if error else "no details from runtime"
        raise RuntimeError(f"FBNeo could not {operation}: {detail}")

    def _configure_api(self) -> None:
        pointer = ctypes.c_void_p
        path = ctypes.c_wchar_p
        integer = ctypes.c_int
        unsigned32 = ctypes.c_uint32
        signatures = (
            ("create", pointer, ()),
            ("destroy", None, (pointer,)),
            ("load_core", integer, (pointer, path)),
            ("load_game", integer, (pointer, path, path, path)),
            ("reset", integer, (pointer,)),
            ("load_state", integer, (pointer, path)),
            ("save_state", integer, (pointer, path)),
            ("set_joypad_for_port", None, (pointer, ctypes.c_uint, ctypes.POINTER(_JoypadState))),
            ("run_frames", integer, (pointer, ctypes.c_int32)),
            ("system_ram_size", unsigned32, (pointer,)),
            ("copy_system_ram", integer, (pointer, pointer, unsigned32)),
            ("last_error", ctypes.c_char_p, (pointer,)),
        )
        for name, result, arguments in signatures:
            function = getattr(self._dll, f"kof_env_{name}")
            function.restype = result
            function.argtypes = arguments
