"""Timeline: decides which effects act at any moment. evaluate(t) is stateless."""
from __future__ import annotations

import math

from config import TIMELINE_SECTIONS, Settings
from core.depth_engine import DepthEngine
from core.dot_generator import ParticleSet
from effects.base import FrameState
from effects.digital_scan import DigitalScan
from effects.explosion import Explosion
from effects.formation import FloatingDust, Formation
from effects.heart_particles import HeartParticles
from effects.liquid_wave import LiquidWave
from effects.magnetic import Magnetic, Rotation
from effects.particle_rain import ParticleRain
from effects.three_d_effect import ThreeDEffect

SINGLE_LENGTH = 8.0


class ParticleEngine:
    def __init__(self, particles: ParticleSet, settings: Settings) -> None:
        self.p = particles
        self.settings = settings
        self.dust = FloatingDust()
        self.formation = Formation()
        self.explosion = Explosion()
        self.wave = LiquidWave()
        self.magnetic = Magnetic()
        self.rotation = Rotation()
        self.hearts = HeartParticles()
        self.rain = ParticleRain()
        self.scan = DigitalScan()
        self.camera = ThreeDEffect()

    @property
    def duration(self) -> float:
        """Length in animation seconds (before the speed setting)."""
        if self.settings.animation != "timeline":
            return SINGLE_LENGTH
        return max(1.0, sum(self.settings.durations.values()))

    def section_at(self, t: float):
        start = 0.0
        sections = [(k, self.settings.durations.get(k, d)) for k, _, d in TIMELINE_SECTIONS]
        sections = [(k, d) for k, d in sections if d > 0]
        for key, length in sections:
            if t < start + length:
                return key, t - start, length
            start += length
        key, length = sections[-1] if sections else ("finale", 1.0)
        return key, length, length

    def evaluate(self, t: float) -> FrameState:
        t = min(max(t, 0.0), self.duration)
        state = FrameState.still(self.p)
        if self.settings.animation == "timeline":
            self._timeline(state, t)
        else:
            self._single(state, t, self.settings.animation)
        if self.settings.style == "3D Depth Portrait":
            state.yaw += 0.16 * _sin(t * 1.3)
            state.z = state.z * 1.6
        if self.settings.style == "White Glow":
            state.glow *= 2.4
        state.pos, scale = DepthEngine.project(state.pos, state.z, state.yaw, state.pitch,
                                               state.zoom, state.pan)
        state.size = state.size * scale
        state.fade *= min(1.0, t / 0.6, max(0.0, (self.duration - t) / 1.2))
        return state

    def _timeline(self, state: FrameState, t: float) -> None:
        key, local, length = self.section_at(t)
        prog = local / length
        p = self.p
        if key == "dust":
            self.dust.apply(state, p, local, prog)
        elif key == "gather":
            self.formation.apply(state, p, local, prog)
            state.glow = 1.0 + 0.3 * prog
        elif key == "portrait":
            state.glow = 1.1 + 0.4 * _sin(prog * 3.14159)
            state.zoom = 1.0 + 0.025 * _sin(prog * 3.14159)
            state.rays = _sin(prog * 3.14159)
            self.scan.apply(state, p, local, prog)
        elif key == "wave":
            self.wave.apply(state, p, local, prog)
            self.hearts_if_romantic(state, p, local, prog)
        elif key == "explode":
            self.explosion.apply(state, p, local, prog)
        else:
            self.camera.apply(state, p, local, prog)
            # settle back to a front view for the closing shot
            settle = 1.0 - _smooth((prog - 0.65) / 0.3)
            state.yaw *= settle
            state.pitch *= settle
            state.rays = _sin(prog * 3.14159) * 0.9
            state.flare = max(0.0, _sin((prog - 0.1) * 2.2)) * 0.7
            state.glow = 1.15
            self.hearts_if_romantic(state, p, local, prog)

    def hearts_if_romantic(self, state, p, local, prog) -> None:
        if self.settings.style == "Red Romantic":
            self.hearts.apply(state, p, local, prog)

    def _single(self, state: FrameState, t: float, name: str) -> None:
        prog = t / SINGLE_LENGTH
        p = self.p
        hold = min(prog / 0.8, 1.0)  # build-up effects rest at the end
        if name == "formation":
            self.formation.apply(state, p, t, hold)
        elif name == "explosion":
            self.explosion.apply(state, p, t, prog)
        elif name == "wave":
            self.wave.apply(state, p, t, prog)
        elif name == "magnetic":
            self.magnetic.apply(state, p, t, prog)
        elif name == "hearts":
            self.hearts.apply(state, p, t, prog)
        elif name == "rain":
            self.rain.apply(state, p, t, hold)
        elif name == "scan":
            DigitalScan(sweeps=2.0).apply(state, p, t, prog)
        elif name == "depth":
            self.camera.apply(state, p, t, prog)
        elif name == "trails":
            self.magnetic.apply(state, p, t, prog)
            self.rotation.apply(state, p, t, prog)
        elif name == "rotation":
            self.rotation.apply(state, p, t, prog)


def _sin(x: float) -> float:
    return math.sin(x)


def _smooth(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)
