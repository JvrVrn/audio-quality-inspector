#!/usr/bin/env python3
"""
Verdict-tree tests for the corpus-driven analyzer rules (see HANDOFF-analyzer-next-steps.md).

The spectrum analysis and hole measurement are stubbed, so each test pins one rule of
evaluate_track() to the feature values measured on the real-music corpus. The corpus itself
(tests/test_samples/corpus, built by build_corpus.py and scored by run_corpus.py) stays the
end-to-end check.

Run: .venv\\Scripts\\python.exe tests\\test_analyzer_verdicts.py
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import numpy as np  # noqa: E402

from core import analyzer  # noqa: E402
from core.analyzer import CodecEdge, HoleStats, apply_album_consistency, evaluate_track  # noqa: E402
from core.aac_grid import AacGridResult  # noqa: E402
from core.mp3_grid import GridResult  # noqa: E402
from core.mp3_lattice import LatticeResult  # noqa: E402
from core.models import TrackInfo, VerdictCategory  # noqa: E402

SR = 44100
SMOOTH = HoleStats(hf_holes_pct=0.74, ref_holes_pct=0.80, hf_coverage=0.35, hf_cells=72225, ref_cells=127754,
                   hf_holes_upper=0.82, ratio_upper=1.08)   # genuine Zappa
HOLED = HoleStats(hf_holes_pct=3.9, ref_holes_pct=0.70, hf_coverage=0.89, hf_cells=180420, ref_cells=142379)     # Swift V0 -> FLAC
SOURCE_HOLES = HoleStats(hf_holes_pct=0.85, ref_holes_pct=6.4, hf_coverage=0.52, hf_cells=105634, ref_cells=189686)  # 96k -> 192k CBR


def _details(cutoff, slope, brickwall, dither=False, bw_p50=None, slope_p50=0.0, hbt=False):
    """A stand-in for _analyze_spectrum_details' return tuple."""
    return (cutoff, slope, brickwall, dither, None, bw_p50, slope_p50, hbt)


class _VerdictBase(unittest.TestCase):
    """evaluate_track with decoding and the spectrum features stubbed."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "x.bin"
        self.path.write_bytes(b"")
        rng = np.random.default_rng(0)
        audio = (rng.standard_normal(SR * 2) * 0.1).astype(np.float32)
        patcher = patch.object(analyzer, "decode_audio", return_value=(audio, SR, 2.0))
        self.decode = patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._tmp.cleanup)

    def _track(self, lossless, kbps=None, mode=None, container=None):
        return TrackInfo(
            file_path=self.path, file_name="x", container=container or ("FLAC" if lossless else "MP3"),
            file_size_bytes=1, duration_seconds=2.0, sample_rate=SR, channels=2,
            nominal_bitrate_kbps=kbps, is_lossless=lossless, bitrate_mode=mode,
        )

    def _run(self, track, details, holes=SMOOTH, floor_step=None, codec_edge=None, grid=None, aac=None,
             lattice=None):
        with patch.object(analyzer, "_analyze_spectrum_details", return_value=details), \
             patch.object(analyzer, "_hf_hole_stats", return_value=holes), \
             patch.object(analyzer, "_noise_floor_step", return_value=floor_step), \
             patch.object(analyzer, "_codec_edge", return_value=codec_edge), \
             patch.object(analyzer, "_mp3_grid", return_value=grid), \
             patch.object(analyzer, "_aac_grid", return_value=aac) as self.aac_scan, \
             patch.object(analyzer, "_mp3_lattice", return_value=lattice) as self.lattice_scan:
            return evaluate_track(track)


class VerdictRuleTests(_VerdictBase):
    # A1: LAME VBR sfb21 cutoff on quiet material is not upscaling evidence
    def test_vbr_v0_with_sfb21_cliff_is_genuine(self):
        r = self._run(self._track(False, 234, "VBR"), _details(16040, 89.6, True, bw_p50=16040, slope_p50=80))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)

    def test_cbr_256_with_16k_cliff_stays_fake(self):
        r = self._run(self._track(False, 256, "CBR"), _details(16030, 78.0, True))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    def test_vbr_with_128k_lowpass_cliff_stays_fake(self):
        # 16.7 kHz is LAME's 128k lowpass, not the 16.0 kHz sfb21 edge
        r = self._run(self._track(False, 234, "VBR"), _details(16720, 78.0, True))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    # B2: tighter limits for CBR only
    def test_cbr_256_cut_at_18_8k_is_fake(self):
        r = self._run(self._track(False, 256, "CBR"), _details(18830, 107.0, True))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    def test_vbr_and_unknown_256_cut_at_18_8k_keep_old_limit(self):
        for mode in ("VBR", None):
            r = self._run(self._track(False, 256, mode), _details(18830, 107.0, True))
            self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, mode)

    def test_genuine_cbr_256_lowpass_passes(self):
        r = self._run(self._track(False, 256, "CBR"), _details(19340, 71.0, True))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE)

    def test_cbr_224_uses_looser_limit(self):
        r = self._run(self._track(False, 224, "CBR"), _details(18830, 107.0, True))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE)

    def test_cbr_320_cut_at_19_5k_is_fake(self):
        r = self._run(self._track(False, 320, "CBR"), _details(19510, 111.0, True))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)
        self.assertNotIn("from ~320k", r.verdict_text)

    def test_genuine_cbr_320_lowpass_passes(self):
        r = self._run(self._track(False, 320, "CBR"), _details(20040, 82.0, True))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE)

    # B3: 96k source re-encoded at 192k CBR
    def test_cbr_192_from_96k_source_is_fake(self):
        r = self._run(self._track(False, 192, "CBR"), _details(16040, 96.7, True, bw_p50=15420, slope_p50=91.7),
                      holes=SOURCE_HOLES)
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    def test_genuine_cbr_192_quiet_material_passes(self):
        r = self._run(self._track(False, 192, "CBR"), _details(16040, 86.2, True, bw_p50=16030, slope_p50=87.0),
                      holes=HoleStats(0.92, 1.21, 0.61, 90000, 150000))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE)

    # A2/A3: a smooth mastering low-pass near 20.6 kHz is not a 320k MP3
    def test_mastering_lowpass_without_holes_is_genuine(self):
        r = self._run(self._track(True), _details(20620, 46.6, True, hbt=True), holes=SMOOTH)
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)

    def test_gentle_320_cliff_with_holes_stays_fake(self):
        r = self._run(self._track(True), _details(20040, 52.0, True, hbt=True),
                      holes=HoleStats(1.95, 0.70, 0.67, 120000, 140000))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    def test_steep_320_cliff_without_holes_is_suspicious(self):
        # Springsteen *The River* and stationary synthetic noise through LAME 320 -> 24-bit look the same here:
        # a steep cliff, no holes, no grid, no codec edge (wayfinder ticket "Can the veto drop its slope gate")
        r = self._run(self._track(True), _details(20134, 71.9, True, hbt=True), holes=SMOOTH)
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)
        self.assertIn("Band-Limited Master or ~320k Transcode", r.verdict_text)

    def test_faint_grid_keeps_a_steep_hole_free_cliff_fake(self):
        r = self._run(self._track(True), _details(20134, 71.9, True, hbt=True), holes=SMOOTH,
                      grid=GridResult(4.8, 48, 0.04, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_faint_aac_grid_keeps_a_steep_hole_free_cliff_fake(self):
        r = self._run(self._track(True), _details(20134, 71.9, True, hbt=True), holes=SMOOTH,
                      aac=AacGridResult(4.8, 512, "sine", 0.04, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_codec_edge_keeps_a_steep_hole_free_cliff_fake(self):
        # electronic_massiveattack_fromopus160 (holdout, fast): slope 69, edge 20.109 kHz, no grid
        r = self._run(self._track(True), _details(20170, 68.7, True), holes=SMOOTH,
                      codec_edge=CodecEdge(edge_hz=20109.0, drop_db=22.1, blocks=10, block_iqr_hz=24.9))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_steep_hole_free_cliff_above_20_85k_stays_fake(self):
        # the slope gate stays outside 19.8-20.85 kHz: no genuine file reached it there
        r = self._run(self._track(True), _details(21300, 68.2, True, hbt=True), holes=SMOOTH)
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_unmeasurable_band_does_not_veto(self):
        r = self._run(self._track(True), _details(20069, 36.0, True), holes=HoleStats(0.8, 1.2, 0.02, 3000, 140000))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    # B4: full-band lossless with codec holes
    def test_full_band_lossless_with_codec_holes_is_fake(self):
        r = self._run(self._track(True), _details(22050, 5.9, False, dither=True), holes=HOLED)
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    def test_full_band_genuine_lossless_passes(self):
        r = self._run(self._track(True), _details(22050, 5.7, False, dither=True),
                      holes=HoleStats(1.07, 0.88, 0.79, 160000, 150000))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE)

    # B1: encoder lowpass hidden in the noise floor below quiet music
    def test_low_cutoff_music_with_noise_floor_step_is_fake(self):
        r = self._run(self._track(True), _details(6660, 15.6, False), floor_step=(16100.0, 6.4))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    def test_noise_floor_step_in_src_range_is_only_suspicious(self):
        r = self._run(self._track(True), _details(6680, 13.3, False), floor_step=(19800.0, 5.8))
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS)

    def test_low_cutoff_music_without_step_is_genuine(self):
        r = self._run(self._track(True), _details(6675, 2.3, False), floor_step=None)
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE)


# genuine Winston, deep, with no usable hole bound (as if too few blocks); with its real bound it vetoes
QUIET_HF = HoleStats(hf_holes_pct=0.70, ref_holes_pct=0.72, hf_coverage=0.13, hf_cells=38594, ref_cells=61217)


class HeldOutRuleTests(_VerdictBase):
    """Rules added after the held-out corpus (tests/test_samples/corpus_holdout); values measured there."""

    # A gentle ~20.5 kHz cliff over a band too quiet to measure: early-digital master or 320k MP3
    def test_early_digital_lowpass_with_unmeasurable_band_is_suspicious(self):
        r = self._run(self._track(True), _details(20500, 36.2, True, hbt=True), holes=QUIET_HF)
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)

    # A quiet band still vetoes when the hole rates' 99 % upper bound is clean
    def test_early_digital_lowpass_with_tight_clean_bound_is_genuine(self):
        holes = HoleStats(0.70, 0.72, 0.13, 38594, 61217, hf_holes_upper=0.81, ratio_upper=1.17)  # genuine Winston, deep
        r = self._run(self._track(True), _details(20500, 36.2, True, hbt=True), holes=holes)
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)
        self.assertIn("Band-Limited Master", r.verdict_text)

    def test_clean_bound_on_a_near_silent_band_does_not_veto(self):
        # baseline historic_ferrier_from320.wav, fast: only the loudest scraps of the band are measurable
        holes = HoleStats(0.86, 1.56, 0.026, 4780, 1285, hf_holes_upper=1.20, ratio_upper=0.99)
        r = self._run(self._track(True), _details(20070, 36.5, True), holes=holes)
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_veto_uses_the_upper_bound_not_the_point_estimate(self):
        # holdout ambient_vangelis_fromaac256, fast: 1.19 % holes passes, its 99 % bound (1.34 %) doesn't
        holes = HoleStats(1.19, 1.07, 0.46, 97015, 101252, hf_holes_upper=1.34, ratio_upper=1.31)
        r = self._run(self._track(True), _details(20570, 26.7, True), holes=holes)
        self.assertNotEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)

    def test_lame_320_lowpass_with_unmeasurable_band_stays_fake(self):
        # baseline historic_ferrier_from320: same slope, but at LAME's 20.0-20.2 kHz lowpass
        r = self._run(self._track(True), _details(20070, 36.2, True), holes=HoleStats(1.03, 1.13, 0.10, 20000, 60000))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    def test_steep_cliff_at_20_6k_with_unmeasurable_band_stays_fake(self):
        r = self._run(self._track(True), _details(20600, 70.0, True, hbt=True), holes=QUIET_HF)
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    # The smooth-lowpass veto also clears gentle cliffs that lack the 320k signature
    def test_gentle_smooth_cliff_is_genuine(self):
        r = self._run(self._track(True), _details(20080, 22.3, True),
                      holes=HoleStats(0.67, 0.76, 0.79, 266314, 322881, hf_holes_upper=0.71, ratio_upper=0.95))  # Dua Lipa, deep
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)

    def test_gentle_cliff_with_holes_stays_suspicious(self):
        r = self._run(self._track(True), _details(20080, 22.3, True), holes=HoleStats(1.9, 0.7, 0.6, 120000, 140000))
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS)

    # Codec-hole rule: the ratio separates, the hf percentage floor is 1.5 %
    def test_v0_transcode_of_dense_material_is_fake(self):
        r = self._run(self._track(True), _details(22050, 10.2, False),
                      holes=HoleStats(1.77, 0.68, 0.86, 179098, 149518))  # Rammstein V0 -> FLAC
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    def test_genuine_with_highest_measured_hole_rate_passes(self):
        r = self._run(self._track(True), _details(22050, 6.0, False),
                      holes=HoleStats(1.2, 1.01, 0.8, 150000, 150000))  # Krall library FLAC
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE)

    def test_hole_ratio_below_2_stays_genuine(self):
        # BADBADNOTGOOD V0 -> FLAC (1.34 %, ratio 1.94): a known miss, kept so on purpose
        r = self._run(self._track(True), _details(22050, 6.5, False), holes=HoleStats(1.34, 0.69, 0.6, 126269, 96502))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE)

    # Noise-floor step now also checked when the loudest frames reach Nyquist
    def test_noise_floor_step_under_full_band_spectrum_is_fake(self):
        r = self._run(self._track(True), _details(22050, 40.1, False), floor_step=(15900.0, 9.7))  # organ V0
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)
        self.assertIn("no encoder cliff", r.explanation)

    # Lossy: a sub-12 kHz cliff in a VBR file is not proof of a 64k source
    def test_vbr_with_cliff_below_12k_is_suspicious(self):
        r = self._run(self._track(False, 138.8, "VBR"), _details(10440, 30.0, True))  # Django V2
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS)

    def test_cbr_with_cliff_below_12k_stays_fake(self):
        r = self._run(self._track(False, 192, "CBR"), _details(11060, 62.3, True))  # Horowitz 96 -> 192
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)


class VbrUpscaleTests(_VerdictBase):
    """MP3 -> V0 Upscales (wayfinder ticket "Catch MP3 -> V0 Upscales"); values measured on
    corpus_holdout and the V1-V5 ladder (.scratch/analyzer-precision/assets/10-vbr-upscale-findings.md)."""

    # A 128k / V5 lowpass at a bitrate no genuine V5 reaches, over the 128k encode's 12-16 kHz holes
    def test_vbr_with_128k_lowpass_and_source_holes_is_fake(self):
        r = self._run(self._track(False, 205, "VBR"), _details(16650, 81.5, True, bw_p50=16090, slope_p50=96.9),
                      holes=HoleStats(1.25, 3.16, 0.6, 120000, 134379))  # Massive Attack 128 -> V0
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)
        self.assertIn("128", r.verdict_text)

    def test_genuine_v5_on_the_same_cliff_passes(self):
        r = self._run(self._track(False, 150, "VBR"), _details(16710, 90.0, True, bw_p50=16070, slope_p50=90.0),
                      holes=HoleStats(1.5, 2.12, 0.6, 120000, 191424))  # Cream V5 (ladder), the highest V5 bitrate
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)

    def test_vbr_with_16k_lowpass_but_no_source_holes_passes(self):
        # an encoder that picks a ~16.5 kHz lowpass at a high bitrate leaves 12-16 kHz intact
        r = self._run(self._track(False, 205, "VBR"), _details(16650, 81.5, True),
                      holes=HoleStats(1.0, 1.1, 0.6, 120000, 215099))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)

    def test_sfb21_cliff_upscale_stays_a_known_miss(self):
        # 128 -> V0 on an sfb21 cliff looks like genuine V1 there; it needs grid depth (not in core yet)
        r = self._run(self._track(False, 193, "VBR"), _details(16040, 93.2, True, bw_p50=16070, slope_p50=50.3),
                      holes=HoleStats(2.69, 5.27, 0.6, 120000, 186022))  # Torrent 128 -> V0
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)


class CodecEdgeTests(_VerdictBase):
    """A coded-band edge at 20 kHz (Opus fullband, LAME 320): wayfinder ticket "Tell Opus transcodes
    from band-limited masters"; values from .scratch/analyzer-precision/assets/11-opus-edge-findings.md."""

    def test_opus_edge_under_a_smooth_lowpass_is_fake(self):
        # electronic_skrillex_fromopus96: the smooth-lowpass veto calls it a band-limited master today
        r = self._run(self._track(True), _details(20040, 48.6, True), holes=SMOOTH,
                      codec_edge=CodecEdge(edge_hz=20056.6, drop_db=18.3, blocks=17, block_iqr_hz=11.7))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_same_edge_just_below_20k_is_only_suspicious(self):
        # Robe, Se nos lleva el aire 06: unknown provenance, a hard 20 kHz master or a lossy rip
        r = self._run(self._track(True), _details(20015, 45.0, True), holes=SMOOTH,
                      codec_edge=CodecEdge(edge_hz=19999.0, drop_db=19.7, blocks=105, block_iqr_hz=32.3))
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)

    def test_steep_master_lowpass_above_the_codec_edge_stays_genuine(self):
        # Thank You Scientist (holdout): steep, but at 20.26 kHz
        r = self._run(self._track(True), _details(20110, 26.0, True), holes=SMOOTH,
                      codec_edge=CodecEdge(edge_hz=20262.7, drop_db=11.1, blocks=7, block_iqr_hz=40.4))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)

    def test_gentle_master_lowpass_at_the_codec_edge_stays_genuine(self):
        # Dua Lipa (holdout): its strongest drop sits at 20.12 kHz but is only 5.8 dB
        r = self._run(self._track(True), _details(20080, 22.3, True), holes=SMOOTH,
                      codec_edge=CodecEdge(edge_hz=20117.4, drop_db=5.8, blocks=0, block_iqr_hz=0.0))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)

    def test_edge_that_wanders_between_blocks_stays_genuine(self):
        # Garbarek/Hilliard, Officium (library): 10 dB at 20.02 kHz overall, block edges spread 780 Hz
        r = self._run(self._track(True), _details(20390, 30.0, True), holes=SMOOTH,
                      codec_edge=CodecEdge(edge_hz=20020.5, drop_db=10.1, blocks=4, block_iqr_hz=780.6))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)


class Mp3GridVerdictTests(_VerdictBase):
    """The MP3 Grid Contrast on lossless containers: wayfinder ticket "Build the MP3-grid rule into
    core/", decided in "Prototype the MP3-grid quantisation feature" (z >= 6 Fake, 4-6 Suspicious,
    a missing grid never clears anything)."""

    FULL_BAND = _details(22050, 5.7, False, dither=True)

    def test_grid_on_a_full_band_file_is_fake(self):
        # BADBADNOTGOOD V0 -> FLAC: no cliff, no holes, but the MP3 grid stands out at z 65
        r = self._run(self._track(True), self.FULL_BAND, grid=GridResult(z=65.0, offset=48, drop=0.31, windows=3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)
        self.assertIn("Transcoded from MP3", r.verdict_text)
        self.assertEqual((r.mp3_grid_z, r.mp3_grid_offset), (65.0, 48))

    def test_grid_upgrades_a_suspicious_verdict_to_fake(self):
        # Garbarek 10 s 320 type: early-digital benefit of the doubt, but the grid is there
        r = self._run(self._track(True), _details(20400, 30.0, True, hbt=True),
                      holes=HoleStats(0.8, 1.2, 0.02, 3000, 140000), grid=GridResult(6.4, 48, 0.12, 1))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_weak_grid_turns_genuine_into_suspicious(self):
        # Ferrier 320 -> FLAC (quiet historic, -22 dB): z 5.1
        r = self._run(self._track(True), self.FULL_BAND, grid=GridResult(5.1, 48, 0.05, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)

    def test_genuine_with_no_grid_stays_genuine(self):
        for grid in (GridResult(1.9, 211, 0.01, 3), None):
            r = self._run(self._track(True), self.FULL_BAND, grid=grid)
            self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, grid)

    def test_missing_grid_never_clears_a_suspicious_verdict(self):
        # AAC, Opus and resampled transcodes have no MP3 grid either
        for grid in (GridResult(0.4, 3, 0.0, 3), None):
            r = self._run(self._track(True), _details(20400, 30.0, True, hbt=True),
                          holes=HoleStats(0.8, 1.2, 0.02, 3000, 140000), grid=grid)
            self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, grid)

    def test_missing_grid_never_clears_a_fake_verdict(self):
        r = self._run(self._track(True), _details(16000, 90.0, True), grid=GridResult(0.7, 100, 0.0, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)

    def test_mp3_containers_are_untouched(self):
        r = self._run(self._track(False, 320, "CBR"), _details(20040, 82.0, True), grid=GridResult(40.0, 48, 0.2, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)
        self.assertIsNone(r.mp3_grid_z)

    def test_album_consistency_does_not_clear_a_weak_grid(self):
        weak = self._run(self._track(True), self.FULL_BAND, grid=GridResult(5.1, 48, 0.05, 3))
        weak.track_info.file_path = Path(self._tmp.name) / "album" / "weak.flac"
        others = []
        for i in range(4):
            g = self._run(self._track(True), self.FULL_BAND, grid=None)
            g.track_info = TrackInfo(**{**g.track_info.__dict__, "file_path": Path(self._tmp.name) / "album" / f"{i}.flac"})
            others.append(g)
        weak.detected_cutoff_hz = 19000.0
        apply_album_consistency(others + [weak])
        self.assertEqual(weak.verdict_category, VerdictCategory.SUSPICIOUS, weak.verdict_text)



class BandLimitedCliffTests(_VerdictBase):
    """A hole-free, grid-free brickwall at 19.6-19.8 kHz is Suspicious, not Fake: wayfinder ticket "Decide
    the verdict for hole-free 19.4-19.8 kHz cliffs". Genuine Victoria (Savall, Alia Vox) masters sit at
    19.70-19.83 kHz; LAME 256 at 44.1 kHz lands at 19.25-19.50 and stays Fake."""

    # Victoria *Ave Maria*, whole track, fast mode
    VICTORIA = HoleStats(hf_holes_pct=0.69, ref_holes_pct=0.71, hf_coverage=0.40, hf_cells=130000, ref_cells=180000,
                         hf_holes_upper=0.75, ratio_upper=1.07)
    # Ferrier 256 -> WAV in deep mode: every hole gate passes, only its faint grid and its cliff give it away
    FERRIER = HoleStats(hf_holes_pct=0.74, ref_holes_pct=1.37, hf_coverage=0.29, hf_cells=90000, ref_cells=150000,
                        hf_holes_upper=0.81, ratio_upper=0.84)

    def test_hole_free_grid_free_cliff_in_range_is_suspicious(self):
        for cutoff in (19600, 19760, 19800):
            r = self._run(self._track(True), _details(cutoff, 39.0, True), holes=self.VICTORIA,
                          grid=GridResult(0.4, 211, 0.0, 3))
            self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, (cutoff, r.verdict_text))
            self.assertIn("Band-Limited Master", r.verdict_text)

    def test_missing_grid_measurement_still_allows_suspicious(self):
        r = self._run(self._track(True), _details(19760, 39.0, True), holes=self.VICTORIA, grid=None)
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)

    def test_faint_grid_keeps_the_cliff_fake(self):
        r = self._run(self._track(True), _details(19700, 38.0, True), holes=self.FERRIER,
                      grid=GridResult(5.44, 48, 0.05, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_lame_256_range_below_19_6k_stays_fake(self):
        # Ferrier itself: 19.39 kHz, hole-free, grid below 4 would not save it here
        r = self._run(self._track(True), _details(19390, 38.0, True), holes=self.FERRIER,
                      grid=GridResult(1.0, 48, 0.0, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_holes_keep_the_cliff_fake(self):
        # Garbarek/Hilliard 320 -> FLAC at 19.82 has bounds 1.78 / 1.93; Thank You Scientist 320 at 19.72
        holed = HoleStats(hf_holes_pct=1.51, ref_holes_pct=0.99, hf_coverage=0.45, hf_cells=100000, ref_cells=150000,
                          hf_holes_upper=1.78, ratio_upper=1.93)
        r = self._run(self._track(True), _details(19720, 45.0, True), holes=holed, grid=GridResult(0.4, 3, 0.0, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_steep_cliff_stays_fake(self):
        r = self._run(self._track(True), _details(19640, 80.0, True), holes=self.VICTORIA, grid=None)
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_band_too_quiet_to_bound_stays_fake(self):
        quiet = HoleStats(hf_holes_pct=0.6, ref_holes_pct=0.9, hf_coverage=0.04, hf_cells=3000, ref_cells=30000)
        r = self._run(self._track(True), _details(19700, 38.0, True), holes=quiet, grid=None)
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_album_consistency_does_not_clear_it(self):
        # the cliff is a brickwall, so the album rule never lifts it to Genuine
        genuine = [self._run(self._track(True), _details(22050, 5.7, False, dither=True)) for _ in range(4)]
        cliff = self._run(self._track(True), _details(19760, 39.0, True), holes=self.VICTORIA, grid=None)
        apply_album_consistency(genuine + [cliff])
        self.assertEqual(cliff.verdict_category, VerdictCategory.SUSPICIOUS, cliff.verdict_text)


class AacGridVerdictTests(_VerdictBase):
    """The AAC Grid Contrast on lossless containers: wayfinder ticket "Build the AAC-grid rule into
    core/", decided in "Prototype the AAC-grid variant" (the MP3 grid's thresholds: z >= 6 Fake,
    4-6 Suspicious, a missing grid never clears anything)."""

    FULL_BAND = _details(22050, 5.7, False, dither=True)

    def test_grid_on_a_full_band_file_is_fake(self):
        # FFmpeg AAC 256 -> FLAC: full band, no holes, but the AAC grid stands out at z 22+
        r = self._run(self._track(True), self.FULL_BAND, aac=AacGridResult(z=31.0, offset=17, shape="kbd", drop=0.2, windows=3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)
        self.assertIn("Transcoded from AAC", r.verdict_text)
        self.assertEqual((r.aac_grid_z, r.aac_grid_offset, r.aac_grid_shape), (31.0, 17, "kbd"))

    def test_weak_grid_turns_genuine_into_suspicious(self):
        r = self._run(self._track(True), self.FULL_BAND, aac=AacGridResult(4.6, 900, "sine", 0.02, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)
        self.assertIn("AAC", r.verdict_text)

    def test_genuine_with_no_grid_stays_genuine(self):
        for aac in (AacGridResult(1.9, 211, "sine", 0.01, 3), None):
            r = self._run(self._track(True), self.FULL_BAND, aac=aac)
            self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, aac)

    def test_grid_upgrades_a_suspicious_verdict_to_fake(self):
        r = self._run(self._track(True), _details(20500, 37.0, True),
                      holes=HoleStats(0.8, 1.2, 0.02, 3000, 140000), aac=AacGridResult(22.6, 5, "kbd", 0.1, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_missing_grid_never_clears_a_suspicious_verdict(self):
        for aac in (AacGridResult(0.4, 3, "kbd", 0.0, 3), None):
            r = self._run(self._track(True), _details(20500, 37.0, True),
                          holes=HoleStats(0.8, 1.2, 0.02, 3000, 140000), aac=aac)
            self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, aac)

    def test_an_existing_fake_keeps_its_text(self):
        r = self._run(self._track(True), _details(16000, 90.0, True), aac=AacGridResult(40.0, 0, "sine", 0.3, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)
        self.assertNotIn("AAC", r.verdict_text)
        self.assertEqual(r.aac_grid_z, 40.0)

    def test_strong_mp3_grid_skips_the_scan(self):
        r = self._run(self._track(True), self.FULL_BAND, grid=GridResult(65.0, 48, 0.31, 3),
                      aac=AacGridResult(30.0, 0, "kbd", 0.2, 3))
        self.assertIn("Transcoded from MP3", r.verdict_text)
        self.aac_scan.assert_not_called()
        self.assertIsNone(r.aac_grid_z)

    def test_weak_mp3_grid_and_strong_aac_grid_is_fake(self):
        r = self._run(self._track(True), self.FULL_BAND, grid=GridResult(4.5, 48, 0.05, 3),
                      aac=AacGridResult(25.0, 0, "kbd", 0.2, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)
        self.assertIn("Transcoded from AAC", r.verdict_text)

    def test_faint_grid_keeps_a_band_limited_cliff_fake(self):
        # an AAC transcode with a 19.6-19.8 kHz hole-free cliff is held only by its hole bounds otherwise
        r = self._run(self._track(True), _details(19700, 38.0, True), holes=BandLimitedCliffTests.VICTORIA,
                      grid=GridResult(0.4, 211, 0.0, 3), aac=AacGridResult(4.4, 300, "sine", 0.03, 3))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)
        self.assertIn("AAC", r.verdict_text)

    def test_lossy_containers_are_not_scanned(self):
        r = self._run(self._track(False, 256, "CBR", container="M4A"), _details(20040, 82.0, True),
                      aac=AacGridResult(60.0, 0, "sine", 0.3, 3))
        self.aac_scan.assert_not_called()
        self.assertIsNone(r.aac_grid_z)

    def test_deep_mode_searches_three_windows(self):
        with patch.object(analyzer, "_analyze_spectrum_details", return_value=self.FULL_BAND), \
             patch.object(analyzer, "_hf_hole_stats", return_value=SMOOTH), \
             patch.object(analyzer, "_noise_floor_step", return_value=None), \
             patch.object(analyzer, "_codec_edge", return_value=None), \
             patch.object(analyzer, "_mp3_grid", return_value=None), \
             patch.object(analyzer, "aac_grid_contrast", return_value=None) as scan:
            self.decode.side_effect = lambda *a, stereo_out=None, **k: (
                (stereo_out.append(object()) if stereo_out is not None else None),
                self.decode.return_value)[1]
            evaluate_track(self._track(True), mode="deep")
            evaluate_track(self._track(True), mode="fast")
        self.assertEqual(scan.call_args_list[0].kwargs.get("search_windows"), 3)
        self.assertIsNone(scan.call_args_list[1].kwargs.get("search_windows"))

    def test_album_consistency_does_not_clear_a_weak_grid(self):
        weak = self._run(self._track(True), self.FULL_BAND, aac=AacGridResult(5.1, 48, "kbd", 0.05, 3))
        self.assertEqual(weak.verdict_category, VerdictCategory.SUSPICIOUS)
        genuine = [self._run(self._track(True), self.FULL_BAND) for _ in range(4)]
        apply_album_consistency(genuine + [weak])
        self.assertEqual(weak.verdict_category, VerdictCategory.SUSPICIOUS, weak.verdict_text)


class FrameGridThreadTests(_VerdictBase):
    """The grid scans run in a background thread beside the spectrum analysis (deep-runtime ticket)."""

    def _evaluate(self, samples, **patches):
        with patch.object(analyzer, "decode_audio", return_value=(samples, SR, 10.0)), \
             patch.object(analyzer, "_mp3_grid", **patches) as mp3, \
             patch.object(analyzer, "_aac_grid", return_value=None) as aac:
            return evaluate_track(self._track(lossless=True, kbps=900)), mp3, aac

    def test_scan_failure_becomes_an_error_result(self):
        noise = np.random.default_rng(0).normal(0, 0.1, SR * 10).astype(np.float32)
        with self.assertLogs("core.analyzer", level="ERROR"):
            r, _, _ = self._evaluate(noise, side_effect=RuntimeError("scan broke"))
        self.assertEqual(r.verdict_category, VerdictCategory.ERROR)
        self.assertIn("scan broke", r.error_message)

    def test_silence_starts_no_scan(self):
        r, mp3, aac = self._evaluate(np.zeros(SR * 10, np.float32), return_value=None)
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS)
        mp3.assert_not_called()
        aac.assert_not_called()

    def test_result_does_not_keep_the_whole_spectrogram(self):
        noise = np.random.default_rng(0).normal(0, 0.1, SR * 40).astype(np.float32)
        spec = analyzer.analyze_audio_cutoff(noise, SR)[4]
        self.assertIsNone(spec.spec_db.base)
        self.assertEqual(spec.spec_db.shape, (len(spec.frequencies), len(spec.times)))


class Mp3LatticeVerdictTests(_VerdictBase):
    """The requantisation lattice on MP3 containers: wayfinder ticket "Build the MP3 lattice rule
    into core/", decided in "Prototype the requantisation lattice test for Upscales" (>= 100
    eligible bands and hit >= 0.10 -> Fake; a low hit or too few bands never clears)."""

    V0_LOOKS_GENUINE = _details(19450, 70.0, True)  # V2 -> V0 Upscale at 18-19.5 kHz, ~240 kbps

    def test_v2_to_v0_upscale_is_fake(self):
        r = self._run(self._track(False, 241, "VBR"), self.V0_LOOKS_GENUINE,
                      lattice=LatticeResult(hit=0.55, eligible=2300, granules=280, offset=1))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)
        self.assertIn("Upscaled MP3", r.verdict_text)
        self.assertEqual((r.lattice_hit, r.lattice_eligible), (0.55, 2300))

    def test_limits_are_inclusive(self):
        r = self._run(self._track(False, 241, "VBR"), self.V0_LOOKS_GENUINE,
                      lattice=LatticeResult(hit=0.10, eligible=100, granules=40, offset=1))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)

    def test_genuine_encode_stays_genuine(self):
        # Ferrier V4, the highest genuine hit with >= 100 eligible bands
        for lat in (LatticeResult(0.082, 146, 120, 1), LatticeResult(0.02, 4000, 280, 1), None):
            r = self._run(self._track(False, 241, "VBR"), self.V0_LOOKS_GENUINE, lattice=lat)
            self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, lat)

    def test_too_few_eligible_bands_change_nothing(self):
        # Torrent 10 s CBR 320: 25 eligible bands
        r = self._run(self._track(False, 320, "CBR"), _details(20040, 82.0, True),
                      lattice=LatticeResult(0.6, 99, 30, 1))
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)

    def test_low_hit_never_clears_a_suspicious_verdict(self):
        # Django V2: a VBR cliff below 12 kHz
        r = self._run(self._track(False, 138.8, "VBR"), _details(10440, 30.0, True),
                      lattice=LatticeResult(0.01, 3000, 280, 1))
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)

    def test_an_existing_fake_keeps_its_text_and_skips_the_scan(self):
        r = self._run(self._track(False, 320, "CBR"), _details(16030, 78.0, True),
                      lattice=LatticeResult(0.4, 3000, 280, 1))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)
        self.assertEqual(r.verdict_text, "Upscaled MP3 (Fake 320k from ~128k)")
        self.lattice_scan.assert_not_called()

    def test_only_mp3_containers_are_scanned(self):
        for track, details in ((self._track(True), _details(22050, 5.7, False, dither=True)),
                               (self._track(False, 256, container="M4A/AAC"), _details(19500, 70.0, True))):
            r = self._run(track, details, lattice=LatticeResult(0.6, 3000, 280, 1))
            self.assertNotEqual(r.verdict_category, VerdictCategory.FAKE, track.container)
            self.assertIsNone(r.lattice_hit)
            self.lattice_scan.assert_not_called()

    def test_mp3_container_decode_keeps_the_stereo_windows(self):
        self._run(self._track(False, 241, "VBR"), self.V0_LOOKS_GENUINE)
        self.assertIsInstance(self.decode.call_args.kwargs.get("stereo_out"), list)


class MedianCliffTests(_VerdictBase):
    """The 320k median-spectrum (p50) cliff: wayfinder ticket "Check the p50-branch Fakes on library
    LAME 320 files". Values are library LAME 320 files: a-ha (lone track in a full-band album) and
    Clapton & Beck (an album made of Upscales)."""

    AHA = _details(20000, 60.0, True, bw_p50=16960, slope_p50=62.7)

    def test_median_cliff_alone_is_fake_and_marked(self):
        r = self._run(self._track(False, 320, "CBR"), self.AHA, lattice=LatticeResult(0.013, 2593, 140, 1))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)
        self.assertIn("170-220k", r.verdict_text)
        self.assertTrue(r.median_cliff_only)
        self.assertEqual((r.lattice_hit, r.lattice_eligible), (0.013, 2593))

    def test_median_cliff_alone_admits_the_genuine_explanation(self):
        # Genuine LAME 3.99.5 -q 0 encode of Bowie's Hunky Dory, a weak-treble recording
        r = self._run(self._track(False, 320, "CBR"), _details(20130, 86.5, True, bw_p50=16040, slope_p50=52.7),
                      lattice=LatticeResult(0.015, 2000, 140, 1))
        self.assertTrue(r.median_cliff_only)
        self.assertIn("genuine 320 kbps encode of a recording with very weak treble", r.explanation)
        self.assertLess(r.confidence, 0.8)

    def test_lattice_confirms_a_median_cliff(self):
        r = self._run(self._track(False, 320, "CBR"), _details(19860, 60.0, True, bw_p50=16040, slope_p50=101.0),
                      lattice=LatticeResult(0.392, 1600, 140, 1))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)
        self.assertIn("coarser MP3", r.verdict_text)
        self.assertFalse(r.median_cliff_only)

    def test_cutoff_fake_is_not_marked(self):
        r = self._run(self._track(False, 320, "CBR"), _details(18790, 60.0, True, bw_p50=16070, slope_p50=110.4))
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)
        self.assertFalse(r.median_cliff_only)

    # The album step -----------------------------------------------------------------------------

    def _lone(self, lattice=LatticeResult(0.013, 2593, 140, 1)):
        return self._run(self._track(False, 320, "CBR"), self.AHA, lattice=lattice)

    def _full_band(self, n, kbps=320, mode="CBR"):
        return [self._run(self._track(False, kbps, mode), _details(20180, 90.0, True, bw_p50=20160, slope_p50=110.0))
                for _ in range(n)]

    def _cutoff_fakes(self, n):
        return [self._run(self._track(False, 320, "CBR"), _details(16040, 90.0, True)) for _ in range(n)]

    def test_lone_median_cliff_in_a_genuine_album_is_suspicious(self):
        lone = self._lone()
        others = self._full_band(6) + self._cutoff_fakes(4)  # exactly 60 % of the others
        apply_album_consistency(others + [lone])
        self.assertEqual(lone.verdict_category, VerdictCategory.SUSPICIOUS, lone.verdict_text)
        self.assertIn("6 of the 10 other tracks", lone.explanation)
        self.assertLess(lone.confidence, 0.9)

    def test_median_cliff_stays_fake_below_the_album_share(self):
        lone = self._lone()
        apply_album_consistency(self._full_band(5) + self._cutoff_fakes(4) + [lone])
        self.assertEqual(lone.verdict_category, VerdictCategory.FAKE)

    def test_median_cliff_stays_fake_in_a_folder_of_two(self):
        lone = self._lone()
        apply_album_consistency(self._full_band(1) + [lone])
        self.assertEqual(lone.verdict_category, VerdictCategory.FAKE)

    def test_lattice_confirmed_or_cutoff_fakes_are_never_softened(self):
        confirmed = self._lone(LatticeResult(0.257, 1481, 140, 1))  # Lana Del Rey
        cutoff = self._cutoff_fakes(1)[0]
        apply_album_consistency(self._full_band(10) + [confirmed, cutoff])
        self.assertEqual(confirmed.verdict_category, VerdictCategory.FAKE)
        self.assertEqual(cutoff.verdict_category, VerdictCategory.FAKE)

    def test_only_mp3s_are_marked_or_vouch(self):
        # The lattice can't be read in an AAC file, so nothing was looked for there
        aac = self._run(self._track(False, 320, container="M4A/AAC"), self.AHA)
        self.assertEqual(aac.verdict_category, VerdictCategory.FAKE)
        self.assertFalse(aac.median_cliff_only)
        lone = self._lone()
        apply_album_consistency([self._run(self._track(False, 320, container="M4A/AAC"), _details(20180, 90.0, True))
                                 for _ in range(9)] + [lone])
        self.assertEqual(lone.verdict_category, VerdictCategory.FAKE)

    def test_lower_bitrate_companions_do_not_vouch_for_a_320(self):
        # A genuine V2 never claimed the band the 320k file is missing
        lone = self._lone()
        apply_album_consistency(self._full_band(9, kbps=190, mode="VBR") + [lone])
        self.assertEqual(lone.verdict_category, VerdictCategory.FAKE)


class EmptiedTopBandTests(_VerdictBase):
    """Cutoff rules on 320k MP3s whose top band LAME may have emptied itself: wayfinder ticket "Decide the
    verdict for 320k MP3s whose top band LAME may have emptied". 18.95-19.4 kHz is Suspicious per file,
    19.4-19.8 kHz only through the album step, and below 18.95 kHz (192k Upscales) stays Fake."""

    NO_LATTICE = LatticeResult(0.0143, 1821, 140, 1)   # library-source Hives 192 -> 320, misaligned grids
    CONFIRMED = LatticeResult(0.4781, 1715, 140, 1)    # Muse 192 -> 320

    def _cut(self, cutoff, lattice=NO_LATTICE, mode="CBR", container=None, kbps=320, **details):
        return self._run(self._track(False, kbps, mode, container), _details(cutoff, 90.0, True, **details), lattice=lattice)

    def _full_band(self, n):
        return [self._cut(20180) for _ in range(n)]

    def test_cliff_in_the_window_is_suspicious(self):
        # Genuine LAME 3.97 encode of Pet Sounds, and both edges of the window
        for cutoff in (18950, 19020, 19400):
            r = self._cut(cutoff)
            self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, cutoff)
            self.assertIn("LAME", r.explanation)
            self.assertEqual((r.lattice_hit, r.lattice_eligible), (0.0143, 1821))
            self.assertFalse(r.high_cliff_only)

    def test_unread_lattice_leaves_the_window_suspicious(self):
        for lattice in (None, LatticeResult(0.6, 99, 30, 1)):
            self.assertEqual(self._cut(19020, lattice).verdict_category, VerdictCategory.SUSPICIOUS, lattice)

    def test_median_cliff_does_not_make_the_window_fake(self):
        # Genuine LAME 3.97 encode of Enya: the emptied band shows in both profiles
        r = self._cut(19340, bw_p50=16030, slope_p50=58.2)
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)

    def test_lattice_makes_the_window_fake(self):
        r = self._cut(19000, self.CONFIRMED)
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE)
        self.assertIn("coarser MP3", r.verdict_text)

    def test_cliffs_outside_the_window_stay_fake(self):
        for cutoff in (18830, 18940, 19410, 19800):  # 18.83: Hives 192 -> 320; 19.46: R. Johnson V2 -> 320
            self.assertEqual(self._cut(cutoff).verdict_category, VerdictCategory.FAKE, cutoff)

    def test_window_needs_a_44k1_cbr_320_mp3(self):
        for kwargs in (dict(mode="VBR"), dict(mode=None), dict(container="M4A/AAC")):
            self.assertEqual(self._cut(19020, **kwargs).verdict_category, VerdictCategory.FAKE, kwargs)
        audio, _, seconds = self.decode.return_value
        self.decode.return_value = (audio, 48000, seconds)  # a 192k Upscale lands at 19.0 kHz there
        self.assertEqual(self._cut(19020).verdict_category, VerdictCategory.FAKE)
        self.assertFalse(self._cut(19600).high_cliff_only)

    def test_unconfirmed_cutoff_fake_admits_the_genuine_explanation(self):
        for cutoff in (17400, 18830, 19510):
            r = self._cut(cutoff)
            self.assertEqual(r.verdict_category, VerdictCategory.FAKE, cutoff)
            self.assertEqual(r.confidence, 0.75, cutoff)
            self.assertIn("weak treble", r.explanation)

    def test_lattice_confirms_a_cutoff_fake(self):
        r = self._cut(19510, self.CONFIRMED)
        self.assertIn("coarser MP3", r.verdict_text)
        self.assertEqual(r.confidence, 0.92)
        self.assertFalse(r.high_cliff_only)

    def test_128k_cliff_keeps_its_verdict_and_skips_the_lattice(self):
        # No genuine LAME encode measured has a cutoff at or below 16.8 kHz (lowest 17.33)
        r = self._cut(16800, self.CONFIRMED)
        self.assertEqual((r.verdict_text, r.confidence), ("Upscaled MP3 (Fake 320k from ~128k)", 0.96))
        self.lattice_scan.assert_not_called()

    def test_aac_cutoff_fake_keeps_its_confidence(self):
        r = self._cut(18830, container="M4A/AAC")
        self.assertEqual(r.confidence, 0.88)
        self.assertNotIn("LAME", r.explanation)

    # The album step -----------------------------------------------------------------------------

    def test_lone_high_cliff_in_a_genuine_album_is_suspicious(self):
        # Rufus T. Firefly, Todas las Cosas Buenas: 19.68 kHz, 9 of the 10 others Genuine
        lone = self._cut(19680, LatticeResult(0.0211, 2000, 140, 1))
        self.assertTrue(lone.high_cliff_only)
        apply_album_consistency(self._full_band(6) + [self._cut(16040) for _ in range(4)] + [lone])
        self.assertEqual(lone.verdict_category, VerdictCategory.SUSPICIOUS, lone.verdict_text)
        self.assertIn("19.7 kHz", lone.verdict_text)
        self.assertIn("6 of the 10 other tracks", lone.explanation)
        self.assertEqual(lone.confidence, 0.6)

    def test_high_cliff_stays_fake_below_the_album_share(self):
        lone = self._cut(19680)
        apply_album_consistency(self._full_band(5) + [self._cut(16040) for _ in range(4)] + [lone])
        self.assertEqual(lone.verdict_category, VerdictCategory.FAKE)

    def test_album_never_softens_a_192k_cliff_or_a_confirmed_one(self):
        # Van Morrison, Still On Top: 18.79 kHz tracks in a compilation are likely real Upscales
        low, confirmed = self._cut(18790), self._cut(19680, self.CONFIRMED)
        apply_album_consistency(self._full_band(10) + [low, confirmed])
        self.assertEqual(low.verdict_category, VerdictCategory.FAKE)
        self.assertEqual(confirmed.verdict_category, VerdictCategory.FAKE)

    def test_suspicious_window_tracks_do_not_vouch(self):
        lone = self._cut(19680)
        apply_album_consistency([self._cut(19020) for _ in range(10)] + [lone])
        self.assertEqual(lone.verdict_category, VerdictCategory.FAKE)


class ConfidenceCalibrationTests(_VerdictBase):
    """Confidences moved by wayfinder ticket "Check the thresholds and calibrate the confidences with a fitted
    model". Out of sample, the 256k CBR cliff Fake missed a genuine weak-treble encode (Mertens, 18.84 kHz) and
    Genuine 320 did worse than the other genuine MP3 paths; verdicts are unchanged."""

    def test_256k_cbr_cliff_fake_has_the_weak_treble_confidence(self):
        for kbps, cutoff in ((256, 18840), (224, 17800)):
            r = self._run(self._track(False, kbps, "CBR"), _details(cutoff, 90.0, True))
            self.assertEqual(r.verdict_category, VerdictCategory.FAKE, (kbps, r.verdict_text))
            self.assertEqual(r.confidence, 0.75, kbps)

    def test_256k_128k_cliff_keeps_its_confidence(self):
        r = self._run(self._track(False, 256, "CBR"), _details(16030, 78.0, True))
        self.assertEqual((r.verdict_text, r.confidence), ("Upscaled MP3 (Fake 256k from ~128k)", 0.90))

    def test_genuine_320_matches_the_other_genuine_mp3s(self):
        r = self._run(self._track(False, 320, "CBR"), _details(20100, 90.0, True))
        self.assertEqual((r.verdict_text, r.confidence), ("Genuine 320 kbps", 0.90))

    def test_album_rescue_sets_the_warm_master_confidence(self):
        genuine = [self._run(self._track(True), _details(22050, 5.7, False, dither=True)) for _ in range(4)]
        quiet = self._run(self._track(True), _details(18500, 5.0, False), floor_step=(19800.0, 6.0))
        self.assertEqual((quiet.verdict_category, quiet.confidence), (VerdictCategory.SUSPICIOUS, 0.65))
        apply_album_consistency(genuine + [quiet])
        self.assertEqual(quiet.verdict_category, VerdictCategory.GENUINE, quiet.verdict_text)
        self.assertEqual(quiet.confidence, 0.85)


class FastEscalationTests(_VerdictBase):
    """A fast-mode lossless verdict whose hole bound is borderline in the veto zone is decided again
    on 6 windows instead of 3. Values from the early-digital library masters (ticket 06)."""

    WIDER = (0.20, 0.35, 0.50, 0.62, 0.75, 0.90)
    EARLY_DIGITAL = _details(20500, 37.0, True)  # gentle ~20.5 kHz master low-pass (Winston, Stolzman)
    # point estimates clean, 99 % bound over the veto limit (Stolzman *Infant Dreams* in fast mode)
    STRADDLING = HoleStats(hf_holes_pct=0.9, ref_holes_pct=0.85, hf_coverage=0.18, hf_cells=21000, ref_cells=52000,
                           hf_holes_upper=1.6, ratio_upper=1.3)

    def _run_passes(self, track, details, *holes, mode="fast", grid=None):
        with patch.object(analyzer, "_analyze_spectrum_details", return_value=details), \
             patch.object(analyzer, "_hf_hole_stats", side_effect=list(holes)), \
             patch.object(analyzer, "_noise_floor_step", return_value=None), \
             patch.object(analyzer, "_codec_edge", return_value=None), \
             patch.object(analyzer, "_mp3_grid", return_value=grid), \
             patch.object(analyzer, "_aac_grid", return_value=None):
            return evaluate_track(track, mode=mode)

    def test_straddling_hole_bound_is_decided_on_six_windows(self):
        r = self._run_passes(self._track(True), self.EARLY_DIGITAL, self.STRADDLING, SMOOTH)
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)
        self.assertEqual(self.decode.call_count, 2)
        self.assertEqual(self.decode.call_args.kwargs.get("window_fractions"), self.WIDER)
        self.assertEqual(r.scan_mode, "fast")

    def test_band_too_quiet_to_bound_is_decided_on_six_windows(self):
        quiet = HoleStats(hf_holes_pct=0.6, ref_holes_pct=0.9, hf_coverage=0.04, hf_cells=3000, ref_cells=30000)
        r = self._run_passes(self._track(True), self.EARLY_DIGITAL, quiet, SMOOTH)
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)
        self.assertEqual(self.decode.call_count, 2)

    def test_clean_bound_is_decided_on_three_windows(self):
        r = self._run_passes(self._track(True), self.EARLY_DIGITAL, SMOOTH)
        self.assertEqual(r.verdict_category, VerdictCategory.GENUINE, r.verdict_text)
        self.assertEqual(self.decode.call_count, 1)

    def test_fake_verdict_is_never_reopened(self):
        grid = GridResult(z=9.0, offset=48, drop=0.2, windows=3)
        r = self._run_passes(self._track(True), self.EARLY_DIGITAL, self.STRADDLING, SMOOTH, grid=grid)
        self.assertEqual(r.verdict_category, VerdictCategory.FAKE, r.verdict_text)
        self.assertEqual(self.decode.call_count, 1)

    def test_deep_scan_is_not_escalated(self):
        r = self._run_passes(self._track(True), self.EARLY_DIGITAL, self.STRADDLING, SMOOTH, mode="deep")
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)
        self.assertEqual(self.decode.call_count, 1)

    def test_still_borderline_on_six_windows_stays_suspicious(self):
        r = self._run_passes(self._track(True), self.EARLY_DIGITAL, self.STRADDLING, self.STRADDLING)
        self.assertEqual(r.verdict_category, VerdictCategory.SUSPICIOUS, r.verdict_text)
        self.assertEqual(self.decode.call_count, 2)


def _music_like_noise(rng, seconds):
    """White noise with a 30 dB, 2 Hz loudness envelope: music has quiet frames, stationary noise doesn't."""
    n = SR * seconds
    t = np.arange(n) / SR
    env = 10 ** (-1.5 * (0.5 + 0.5 * np.sin(2 * np.pi * 2.0 * t)))
    return rng.standard_normal(n) * 0.2 * env


class FeatureTests(unittest.TestCase):
    def test_smooth_lowpassed_noise_has_no_holes(self):
        from scipy import signal
        rng = np.random.default_rng(1)
        x = signal.sosfilt(signal.butter(2, 9000, fs=SR, output="sos"), _music_like_noise(rng, 30))
        h = analyzer._hf_hole_stats(x.astype(np.float32), SR)
        self.assertTrue(h.measurable)
        self.assertLess(h.hf_holes_pct, 1.3)
        self.assertLess(h.ratio, 1.45)

    def test_hole_bound_tightens_with_length_and_needs_enough_blocks(self):
        from scipy import signal
        rng = np.random.default_rng(1)
        x = signal.sosfilt(signal.butter(2, 9000, fs=SR, output="sos"), _music_like_noise(rng, 30)).astype(np.float32)
        long_h = analyzer._hf_hole_stats(x, SR)
        short_h = analyzer._hf_hole_stats(x[: SR * 6], SR)
        tiny_h = analyzer._hf_hole_stats(x[: SR * 2], SR)  # ~170 frames: under 4 blocks of 64
        self.assertGreater(long_h.hf_holes_upper, long_h.hf_holes_pct)
        self.assertGreater(long_h.ratio_upper, long_h.ratio)
        self.assertGreater(short_h.ratio_upper - short_h.ratio, long_h.ratio_upper - long_h.ratio)
        self.assertLess(long_h.ratio_upper, 1.45)
        self.assertIsNone(tiny_h.ratio_upper)
        self.assertIsNone(tiny_h.hf_holes_upper)

    def test_scattered_zeroed_cells_register_as_holes(self):
        # MP3 holes are scattered MDCT lines quantized to zero, not big blocks, so the measurement
        # core is tested on a spectrogram directly: Rayleigh-distributed cells (noise-like music)
        # with a 25 dB loudness swing over time, then 3 % of cells pushed 60 dB down.
        rng = np.random.default_rng(2)
        bins, frames = 80, 2500
        loud_db = -25.0 * (0.5 + 0.5 * np.sin(np.linspace(0, 60 * np.pi, frames)))
        cells_db = 10 * np.log10(rng.exponential(size=(bins, frames))) + loud_db[None, :] - 40
        clean_pct, _, clean_cells = analyzer._band_hole_pct(cells_db)
        holed = cells_db.copy()
        holed[rng.random(holed.shape) < 0.03] -= 60.0
        holed_pct, _, _ = analyzer._band_hole_pct(holed)
        self.assertGreater(clean_cells, analyzer.HOLE_MIN_CELLS)
        self.assertLess(clean_pct, 1.0)
        self.assertGreater(holed_pct, 2.5)

    def test_opus_roundtrip_gives_a_steady_codec_edge(self):
        # Opus fullband codes nothing above 20.0 kHz; a real libopus 160k round trip at 48 kHz
        import av
        sr = 48000
        rng = np.random.default_rng(5)
        t = np.arange(sr * 20) / sr
        x = (rng.standard_normal(len(t)) * 0.2 * 10 ** (-1.5 * (0.5 + 0.5 * np.sin(2 * np.pi * 2.0 * t))))
        x = x.astype(np.float32)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.opus"
            with av.open(str(path), "w") as c:
                st = c.add_stream("libopus", rate=sr, layout="mono")
                st.codec_context.bit_rate = 160000
                for i in range(0, len(x) - 959, 960):
                    fr = av.AudioFrame.from_ndarray(x[None, i:i + 960], format="flt", layout="mono")
                    fr.sample_rate = sr
                    for pkt in st.encode(fr):
                        c.mux(pkt)
                for pkt in st.encode(None):
                    c.mux(pkt)
            with av.open(str(path)) as c:
                y = np.concatenate([f.to_ndarray().reshape(-1) for f in c.decode(audio=0)])
        y = y + (rng.random(len(y)) - rng.random(len(y))) / 32767.0  # 16-bit TPDF dither on export
        e = analyzer._codec_edge(y.astype(np.float32), sr)
        self.assertIsNotNone(e)
        self.assertTrue(analyzer.CODEC_EDGE_FAKE_HZ[0] <= e.edge_hz <= analyzer.CODEC_EDGE_FAKE_HZ[1], e)
        self.assertTrue(e.steady, e)

    def test_gentle_lowpass_near_20k_is_not_a_codec_edge(self):
        from scipy import signal
        rng = np.random.default_rng(6)
        x = signal.sosfilt(signal.butter(4, 19500, fs=SR, output="sos"), _music_like_noise(rng, 30))
        e = analyzer._codec_edge(x.astype(np.float32), SR)
        self.assertTrue(e is None or not e.steady, e)

    def test_short_input_is_not_measurable(self):
        rng = np.random.default_rng(4)
        h = analyzer._hf_hole_stats(_music_like_noise(rng, 4).astype(np.float32), SR)
        self.assertFalse(h.measurable)

    def test_noise_floor_step_found_and_smooth_floor_ignored(self):
        from scipy import signal
        rng = np.random.default_rng(3)
        n = SR * 8
        hiss = rng.standard_normal(n) * 1e-4
        spectrum = np.fft.rfft(hiss)
        spectrum[np.fft.rfftfreq(n, 1 / SR) > 16000] = 0  # an encoder's lowpass / sfb21 zeroing
        lowpassed = np.fft.irfft(spectrum, n)
        dither = rng.standard_normal(n) * 2e-5
        step = analyzer._noise_floor_step((lowpassed + dither).astype(np.float32), SR)
        self.assertIsNotNone(step)
        self.assertAlmostEqual(step[0], 16000, delta=400)
        self.assertIsNone(analyzer._noise_floor_step((hiss + dither).astype(np.float32), SR))


def _stereo_music(rng, seconds, gain=1.0):
    """Two decorrelated music-like channels (shared loudness envelope)."""
    return np.stack([_music_like_noise(rng, seconds), _music_like_noise(rng, seconds)]) * gain


def _encode(x, path, codec, bitrate, sr=SR, vbr_q=None):
    """bitrate in bit/s for CBR, or vbr_q (0..9) for LAME VBR -V n."""
    import av
    size = {"libmp3lame": 1152, "aac": 1024}.get(codec, 4096)
    with av.open(str(path), "w") as c:
        st = c.add_stream(codec, rate=sr, layout="stereo")
        if vbr_q is not None:
            st.codec_context.qscale = True
            st.codec_context.options = {"global_quality": str(vbr_q * 118)}  # FF_QP2LAMBDA
        elif bitrate:
            st.codec_context.bit_rate = bitrate
        for i in range(0, x.shape[1] - size + 1, size):
            fr = av.AudioFrame.from_ndarray(np.ascontiguousarray(x[:, i:i + size], dtype=np.float32),
                                            format="fltp", layout="stereo")
            fr.sample_rate = sr
            for pkt in st.encode(fr):
                c.mux(pkt)
        for pkt in st.encode(None):
            c.mux(pkt)


def _lossy_to_flac(x, d, codec, bitrate):
    """x (2, n) -> lossy codec -> decoded -> 16-bit FLAC (clipping at full scale, as an export does)."""
    import av
    lossy = Path(d) / ("x.mp3" if codec == "libmp3lame" else "x.m4a")
    _encode(x, lossy, codec, bitrate)
    with av.open(str(lossy)) as c:
        rs = av.AudioResampler(format="fltp", layout="stereo", rate=SR)
        y = np.concatenate([r.to_ndarray() for f in c.decode(audio=0) for r in rs.resample(f)], axis=1)
    out = Path(d) / "x.flac"
    _write_flac(y, out)
    return out


def _write_flac(y, path):
    import av
    pcm = np.clip(np.round(y * 32768.0), -32768, 32767).astype(np.int16)
    with av.open(str(path), "w") as c:
        st = c.add_stream("flac", rate=SR, layout="stereo")
        st.codec_context.format = "s16"
        for i in range(0, pcm.shape[1], 4096):
            fr = av.AudioFrame.from_ndarray(np.ascontiguousarray(pcm[:, i:i + 4096].T.reshape(1, -1)),
                                            format="s16", layout="stereo")
            fr.sample_rate = SR
            for pkt in st.encode(fr):
                c.mux(pkt)
        for pkt in st.encode(None):
            c.mux(pkt)


def _grid_of(path, mode="fast"):
    from core.decoder import decode_audio
    from core.mp3_grid import grid_contrast
    stereo = []
    _, sr, _ = decode_audio(path, mode=mode, stereo_out=stereo)
    return grid_contrast(stereo, sr)


class Mp3GridFeatureTests(unittest.TestCase):
    """The Grid Contrast on real codec round trips (PyAV's LAME and FFmpeg AAC)."""

    def test_quiet_mp3_320_to_flac_shows_the_grid(self):
        rng = np.random.default_rng(11)
        with tempfile.TemporaryDirectory() as d:
            g = _grid_of(_lossy_to_flac(_stereo_music(rng, 20, gain=0.1), d, "libmp3lame", 320000))
        self.assertIsNotNone(g)
        self.assertGreaterEqual(g.z, 6.0, g)

    def test_clipped_loud_mp3_to_flac_shows_the_grid(self):
        # a limited master whose MP3 decode overshoots full scale and clips on the 16-bit export
        rng = np.random.default_rng(12)
        x = np.clip(_stereo_music(rng, 20, gain=8.0), -0.999, 0.999)
        with tempfile.TemporaryDirectory() as d:
            path = _lossy_to_flac(x, d, "libmp3lame", 320000)
            from core.decoder import decode_audio
            stereo = []
            decode_audio(path, mode="fast", stereo_out=stereo)
            clipped = sum(int((np.abs(w.samples) >= 32767 / 32768).sum()) for w in stereo)
            g = _grid_of(path)
        self.assertGreater(clipped, 100)
        self.assertGreaterEqual(g.z, 6.0, g)

    def test_long_track_combines_the_fast_mode_windows(self):
        rng = np.random.default_rng(13)
        with tempfile.TemporaryDirectory() as d:
            g = _grid_of(_lossy_to_flac(_stereo_music(rng, 70, gain=0.3), d, "libmp3lame", 256000))
        self.assertEqual(g.windows, 3, g)
        self.assertGreaterEqual(g.z, 6.0, g)

    def test_genuine_full_band_file_has_no_grid(self):
        rng = np.random.default_rng(14)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.flac"
            _write_flac(_stereo_music(rng, 20), path)
            g = _grid_of(path)
        self.assertLess(g.z, 4.0, g)

    def test_aac_to_flac_is_ungraded(self):
        rng = np.random.default_rng(15)
        with tempfile.TemporaryDirectory() as d:
            g = _grid_of(_lossy_to_flac(_stereo_music(rng, 20), d, "aac", 256000))
        self.assertTrue(g is None or g.z < 4.0, g)

    def test_digital_silence_is_inconclusive(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.flac"
            _write_flac(np.zeros((2, SR * 5)), path)
            g = _grid_of(path)
        self.assertTrue(g is None or g.z < 4.0, g)

    def test_grid_strength_does_not_depend_on_the_granule_phase(self):
        # The encoder inverts the odd samples of odd subbands within each granule, so the
        # inversion parity must follow the granule being scored, not the absolute frame index.
        # Shifting the decode moves the grid to granule starts of either frame parity.
        import av
        from core.decoder import StereoWindow
        from core.mp3_grid import grid_contrast
        rng = np.random.default_rng(11)
        x = _stereo_music(rng, 12, gain=0.1)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.mp3"
            _encode(x, p, "libmp3lame", 320000)
            with av.open(str(p)) as c:
                rs = av.AudioResampler(format="fltp", layout="stereo", rate=SR)
                y = np.concatenate([r.to_ndarray() for f in c.decode(audio=0) for r in rs.resample(f)], axis=1)
        y = np.round(y * 32768.0) / 32768.0  # the 16-bit export
        zs = {}
        for shift in (0, 16, 32, 529, 100):
            ys = np.concatenate([np.zeros((2, shift)), y], axis=1).astype(np.float32)
            g = grid_contrast([StereoWindow(0, ys)], SR)
            self.assertEqual(g.offset, (48 + shift) % 576, (shift, g))
            zs[shift] = g.z
        self.assertGreaterEqual(min(zs.values()), 0.8 * max(zs.values()), zs)


def _aac_of(path, mode="fast"):
    from core.aac_grid import aac_grid_contrast
    from core.decoder import decode_audio
    stereo = []
    _, sr, _ = decode_audio(path, mode=mode, stereo_out=stereo)
    return aac_grid_contrast(stereo, sr, search_windows=3 if mode == "deep" else None)


def _opus_to_flac(x, d):
    """x (2, n), treated as 48 kHz -> libopus 160k -> decoded at 44.1 kHz -> 16-bit FLAC."""
    import av
    p = Path(d) / "x.opus"
    with av.open(str(p), "w") as c:
        st = c.add_stream("libopus", rate=48000, layout="stereo")
        st.codec_context.bit_rate = 160000
        for i in range(0, x.shape[1] - 959, 960):
            fr = av.AudioFrame.from_ndarray(np.ascontiguousarray(x[:, i:i + 960], dtype=np.float32),
                                            format="fltp", layout="stereo")
            fr.sample_rate = 48000
            for pkt in st.encode(fr):
                c.mux(pkt)
        for pkt in st.encode(None):
            c.mux(pkt)
    with av.open(str(p)) as c:
        rs = av.AudioResampler(format="fltp", layout="stereo", rate=SR)
        y = np.concatenate([r.to_ndarray() for f in c.decode(audio=0) for r in rs.resample(f)], axis=1)
    out = Path(d) / "x.flac"
    _write_flac(y, out)
    return out


class AacGridFeatureTests(unittest.TestCase):
    """The AAC Grid Contrast on real codec round trips (FFmpeg's AAC, LAME and libopus)."""

    def test_aac_256_to_flac_shows_the_grid(self):
        rng = np.random.default_rng(31)
        with tempfile.TemporaryDirectory() as d:
            path = _lossy_to_flac(_stereo_music(rng, 20, gain=0.5), d, "aac", 256000)
            fast, deep = _aac_of(path), _aac_of(path, "deep")
        for g in (fast, deep):
            self.assertIsNotNone(g)
            self.assertGreaterEqual(g.z, 6.0, g)
        self.assertEqual(fast.shape, "kbd", fast)  # FFmpeg's encoder uses the KBD window

    def test_long_aac_track_combines_the_fast_mode_windows(self):
        rng = np.random.default_rng(32)
        with tempfile.TemporaryDirectory() as d:
            g = _aac_of(_lossy_to_flac(_stereo_music(rng, 70, gain=0.3), d, "aac", 256000))
        self.assertEqual(g.windows, 3, g)
        self.assertGreaterEqual(g.z, 6.0, g)

    def test_genuine_full_band_file_has_no_grid(self):
        rng = np.random.default_rng(33)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.flac"
            _write_flac(_stereo_music(rng, 20), path)
            g = _aac_of(path)
        self.assertLess(g.z, 4.0, g)

    def test_genuine_short_excerpt_has_no_grid(self):
        rng = np.random.default_rng(34)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.flac"
            _write_flac(_stereo_music(rng, 3), path)
            g = _aac_of(path)
        self.assertTrue(g is None or g.z < 4.0, g)

    def test_short_aac_excerpt_shows_the_grid(self):
        rng = np.random.default_rng(35)
        with tempfile.TemporaryDirectory() as d:
            g = _aac_of(_lossy_to_flac(_stereo_music(rng, 3, gain=0.5), d, "aac", 256000))
        self.assertGreaterEqual(g.z, 6.0, g)

    def test_mp3_to_flac_is_ungraded(self):
        rng = np.random.default_rng(36)
        with tempfile.TemporaryDirectory() as d:
            g = _aac_of(_lossy_to_flac(_stereo_music(rng, 20, gain=0.3), d, "libmp3lame", 320000))
        self.assertTrue(g is None or g.z < 4.0, g)

    def test_opus_to_flac_is_ungraded(self):
        rng = np.random.default_rng(37)
        with tempfile.TemporaryDirectory() as d:
            g = _aac_of(_opus_to_flac(_stereo_music(rng, 20, gain=0.3), d))
        self.assertTrue(g is None or g.z < 4.0, g)

    def test_digital_silence_is_inconclusive(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.flac"
            _write_flac(np.zeros((2, SR * 5)), path)
            g = _aac_of(path)
        self.assertTrue(g is None or g.z < 4.0, g)

    def test_fully_clipped_input_is_inconclusive(self):
        from core.aac_grid import aac_grid_contrast
        from core.decoder import StereoWindow
        x = np.full((2, SR * 2), 32767 / 32768, dtype=np.float32)
        self.assertIsNone(aac_grid_contrast([StereoWindow(0, x)], SR))

    def test_offset_follows_the_frame_phase(self):
        from core.aac_grid import aac_grid_contrast
        from core.decoder import StereoWindow
        import av
        rng = np.random.default_rng(38)
        x = _stereo_music(rng, 8, gain=0.5)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.m4a"
            _encode(x, p, "aac", 256000)
            with av.open(str(p)) as c:
                rs = av.AudioResampler(format="fltp", layout="stereo", rate=SR)
                y = np.concatenate([r.to_ndarray() for f in c.decode(audio=0) for r in rs.resample(f)], axis=1)
        y = np.round(y * 32768.0) / 32768.0
        base = aac_grid_contrast([StereoWindow(0, y.astype(np.float32))], SR)
        for shift in (1, 333, 1000):
            ys = np.concatenate([np.zeros((2, shift)), y], axis=1).astype(np.float32)
            g = aac_grid_contrast([StereoWindow(0, ys)], SR)
            self.assertEqual(g.offset, (base.offset + shift) % 1024, (shift, g, base))
            self.assertGreaterEqual(g.z, 6.0, g)



def _decode_float(path):
    import av
    with av.open(str(path)) as c:
        rs = av.AudioResampler(format="fltp", layout="stereo", rate=SR)
        return np.concatenate([r.to_ndarray() for f in c.decode(audio=0) for r in rs.resample(f)], axis=1)


def _lame(x, path, rate):
    """rate: a CBR bitrate in kbps (int) or a LAME VBR preset ("V0".."V9")."""
    if isinstance(rate, str):
        _encode(x, path, "libmp3lame", None, vbr_q=int(rate[1:]))
    else:
        _encode(x, path, "libmp3lame", rate * 1000)


def _mp3_upscale(x, d, first, second):
    """x -> LAME `first` -> float decode -> LAME `second`, the way an Upscale is made."""
    a = Path(d) / "first.mp3"
    _lame(x, a, first)
    out = Path(d) / "up.mp3"
    _lame(_decode_float(a), out, second)
    return out


def _lattice_of(path, mode="fast"):
    from core.decoder import decode_audio
    from core.mp3_lattice import lattice_scan
    stereo = []
    _, sr, _ = decode_audio(path, mode=mode, stereo_out=stereo)
    return lattice_scan(stereo, sr)


class Mp3LatticeFeatureTests(unittest.TestCase):
    """The requantisation lattice on real LAME round trips (wayfinder ticket "Build the MP3 lattice
    rule into core/"): an Upscale's last-encode values also sit on the earlier encode's coarser
    lattice."""

    def test_v2_to_v0_upscale_sits_on_an_earlier_lattice(self):
        rng = np.random.default_rng(41)
        with tempfile.TemporaryDirectory() as d:
            r = _lattice_of(_mp3_upscale(_stereo_music(rng, 20, gain=0.3), d, "V2", "V0"))
        self.assertIsNotNone(r)
        self.assertGreaterEqual(r.eligible, 100, r)
        self.assertGreaterEqual(r.hit, 0.10, r)

    def test_128_to_v0_upscale_sits_on_an_earlier_lattice(self):
        rng = np.random.default_rng(44)
        with tempfile.TemporaryDirectory() as d:
            r = _lattice_of(_mp3_upscale(_stereo_music(rng, 20, gain=0.3), d, 128, "V0"))
        self.assertGreaterEqual(r.eligible, 100, r)
        self.assertGreaterEqual(r.hit, 0.10, r)

    def test_upscale_cut_from_an_excerpt_is_a_known_miss(self):
        # the second encode's grid doesn't line up with the first's, so the earlier lattice is
        # invisible on the container's grid (the corpus's library-source Upscales)
        rng = np.random.default_rng(45)
        with tempfile.TemporaryDirectory() as d:
            a = Path(d) / "first.mp3"
            _lame(_stereo_music(rng, 20, gain=0.3), a, "V2")
            out = Path(d) / "up.mp3"
            _lame(_decode_float(a)[:, 1000:], out, "V0")
            r = _lattice_of(out)
        self.assertGreaterEqual(r.eligible, 100, r)
        self.assertLess(r.hit, 0.10, r)

    def test_digital_silence_has_no_eligible_bands(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.mp3"
            _lame(np.zeros((2, SR * 5)), p, 320)
            r = _lattice_of(p)
        self.assertTrue(r is None or r.eligible == 0, r)

    def test_short_genuine_excerpt_is_not_flagged(self):
        rng = np.random.default_rng(46)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.mp3"
            _lame(_stereo_music(rng, 1, gain=0.3)[:, :SR // 2], p, "V0")
            r = _lattice_of(p)
        self.assertTrue(r is None or r.eligible < 100 or r.hit < 0.10, r)

    def test_unsupported_sample_rate_is_not_scanned(self):
        from core.decoder import StereoWindow
        from core.mp3_lattice import lattice_scan
        x = np.zeros((2, 22050 * 2), dtype=np.float32)
        self.assertIsNone(lattice_scan([StereoWindow(0, x)], 22050))

    def test_lattice_is_recovered_at_any_granule_phase(self):
        # untagged library MP3s and excerpts put the container's grid at other phases, including
        # granule starts on even subband frames (see "Fix the odd-subband parity")
        from core.decoder import StereoWindow
        from core.mp3_lattice import lattice_scan
        rng = np.random.default_rng(43)
        with tempfile.TemporaryDirectory() as d:
            y = _decode_float(_mp3_upscale(_stereo_music(rng, 12, gain=0.3), d, "V2", "V0"))
        for shift in (0, 16, 32, 100, 529):
            ys = np.concatenate([np.zeros((2, shift)), y], axis=1).astype(np.float32)
            r = lattice_scan([StereoWindow(0, ys)], SR)
            self.assertEqual(r.offset, (48 + shift) % 576, (shift, r))
            self.assertGreaterEqual(r.hit, 0.10, (shift, r))

    def test_genuine_lame_encodes_sit_on_one_lattice_only(self):
        rng = np.random.default_rng(42)
        x = _stereo_music(rng, 20, gain=0.3)
        for rate in (320, "V2"):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "x.mp3"
                _lame(x, p, rate)
                r = _lattice_of(p)
            self.assertGreaterEqual(r.eligible, 100, (rate, r))
            self.assertLess(r.hit, 0.05, (rate, r))


class EscalatedDecodeTests(unittest.TestCase):
    """decode_audio with the escalated window set on real FLACs."""

    def test_long_track_gives_six_ten_second_windows(self):
        rng = np.random.default_rng(21)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "long.flac"
            _write_flac(_stereo_music(rng, 120, gain=0.3), path)
            from core.decoder import decode_audio
            stereo = []
            samples, sr, _ = decode_audio(path, mode="fast", stereo_out=stereo,
                                          window_fractions=analyzer.ESCALATED_WINDOW_FRACTIONS)
        self.assertAlmostEqual(len(samples) / sr, 60.0, delta=0.1)
        self.assertEqual(len(stereo), 6)
        starts = [w.start / sr for w in stereo]
        for got, want in zip(starts, (24, 42, 60, 74.4, 90, 108)):
            self.assertAlmostEqual(got, want, delta=0.5)

    def test_short_track_is_decoded_whole(self):
        rng = np.random.default_rng(22)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "short.flac"
            _write_flac(_stereo_music(rng, 40, gain=0.3), path)
            from core.decoder import decode_audio
            samples, sr, _ = decode_audio(path, mode="fast", window_fractions=analyzer.ESCALATED_WINDOW_FRACTIONS)
        self.assertAlmostEqual(len(samples) / sr, 40.0, delta=0.1)

if __name__ == "__main__":
    unittest.main(verbosity=1)
