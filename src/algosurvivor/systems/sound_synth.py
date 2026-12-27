"""Bộ tổng hợp âm thanh retro nhẹ hoàn toàn bằng thư viện chuẩn Python."""

from __future__ import annotations

import array
import math
import time

import pygame

from algosurvivor.systems.profile import PROFILE_STORE


class SoundSynth:
    """Sinh hiệu ứng 8-bit trong bộ nhớ kèm chuỗi âm pentatonic tăng cao độ."""

    def __init__(self) -> None:
        self.enabled: bool = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._xp_notes: list[pygame.mixer.Sound] = []
        self._xp_combo: int = 0
        self._last_xp_time: float = 0.0
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self._sounds = {
                "shoot": self._make_tone(640.0, 0.045, 0.11),
                "hit": self._make_tone(220.0, 0.055, 0.13),
                "crit": self._make_sweep(780.0, 1280.0, 0.075, 0.15),
                "graze": self._make_sweep(980.0, 1480.0, 0.045, 0.10),
                "shield": self._make_tone(480.0, 0.08, 0.15),
                "shockwave": self._make_tone(150.0, 0.18, 0.20),
                "lightning": self._make_tone(1120.0, 0.09, 0.14),
                "dash": self._make_sweep(340.0, 780.0, 0.11, 0.15),
                "magnet": self._make_sweep(420.0, 960.0, 0.18, 0.16),
                "chest": self._make_sweep(520.0, 1080.0, 0.24, 0.18),
                "evolution": self._make_sweep(440.0, 1320.0, 0.34, 0.22),
                "boss_warn": self._make_sweep(260.0, 140.0, 0.28, 0.20),
                "boss_kill": self._make_sweep(310.0, 72.0, 0.38, 0.24),
                "aoe_boom": self._make_sweep(190.0, 80.0, 0.22, 0.19),
                "levelup": self._make_tone(880.0, 0.16, 0.19),
                "correct": self._make_tone(988.0, 0.14, 0.18),
                "wrong": self._make_tone(175.0, 0.16, 0.18),
            }
            # Dải 8 nốt ngũ cung tăng cao độ cho chuỗi nhặt ngọc XP / Nam châm
            pentatonic_hz = (523.3, 587.3, 659.3, 784.0, 880.0, 1046.5, 1174.7, 1318.5)
            self._xp_notes = [self._make_tone(hz, 0.055, 0.095) for hz in pentatonic_hz]
            self.enabled = True
        except pygame.error:
            self.enabled = False

    @staticmethod
    def _make_tone(freq: float, duration: float, volume: float) -> pygame.mixer.Sound:
        sample_rate = 22050
        n_samples = int(sample_rate * duration)
        buf = array.array("h")
        amp = int(32767 * volume)
        for i in range(n_samples):
            env = 1.0 - (i / max(1, n_samples))
            sample = int(amp * env * math.sin(2.0 * math.pi * freq * i / sample_rate))
            buf.append(sample)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    @staticmethod
    def _make_sweep(
        freq_start: float, freq_end: float, duration: float, volume: float
    ) -> pygame.mixer.Sound:
        sample_rate = 22050
        n_samples = int(sample_rate * duration)
        buf = array.array("h")
        amp = int(32767 * volume)
        phase = 0.0
        for i in range(n_samples):
            t = i / max(1, n_samples)
            freq = freq_start + (freq_end - freq_start) * t
            phase += 2.0 * math.pi * freq / sample_rate
            env = 1.0 - t
            buf.append(int(amp * env * math.sin(phase)))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def play(self, name: str) -> None:
        """Phát âm thanh theo tên nếu âm thanh khả dụng và không bị tắt tiếng."""
        if not self.enabled or PROFILE_STORE.sound_muted:
            return
        sound = self._sounds.get(name)
        if sound is not None:
            sound.play()

    def play_xp_pickup(self) -> None:
        """Phát chuỗi nốt tăng dần cao độ khi nhặt liên tiếp nhiều viên XP."""
        if not self.enabled or PROFILE_STORE.sound_muted or not self._xp_notes:
            return
        now = time.perf_counter()
        if now - self._last_xp_time > 0.42:
            self._xp_combo = 0
        elif now - self._last_xp_time < 0.032:
            return
        else:
            self._xp_combo = min(len(self._xp_notes) - 1, self._xp_combo + 1)
        self._last_xp_time = now
        self._xp_notes[self._xp_combo].play()
