"""Exercise the production helper with a small host fixture."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


class RegressionTest(unittest.TestCase):
    def test_gb202_wire_depth(self):
        source = (ROOT / "kernel-open/nvidia-modeset/nvidia_rs_modeset.c").read_text()
        start = source.index("static bool hp_x34_rgb8(const struct nv_rs_kms_device *dev, u32 dpy,")
        end = source.index("\n}", start) + 2
        fixture = r"""
#include <assert.h>
#include <stdbool.h>
#define __KERNEL__ 1
typedef unsigned int u32;
enum { NV_RS_KMS_CONN_HDMI, NV_RS_KMS_CONN_DP };
struct nv_rs_kms_device { struct { u32 core_channel_class; } caps; };
struct nv_rs_kms_mode_timings { u32 hdisplay, vdisplay, pixel_clock_khz; };
static bool ca_multi, hp_sst_trial, hp_x34_165;
HELPER
int main(void)
{
    struct nv_rs_kms_device dev = { { 0xca7d } };
    struct nv_rs_kms_mode_timings m = { 3440, 1440, 915870 };
    assert(!hp_x34_rgb8(&dev, 0x800, NV_RS_KMS_CONN_DP, &m));
    hp_sst_trial = hp_x34_165 = true;
    assert(hp_x34_rgb8(&dev, 0x800, NV_RS_KMS_CONN_DP, &m));
    assert(!hp_x34_rgb8(&dev, 0x800, NV_RS_KMS_CONN_HDMI, &m));
    m.pixel_clock_khz = 320790;
    assert(!hp_x34_rgb8(&dev, 0x800, NV_RS_KMS_CONN_DP, &m));
    assert(!hp_x34_rgb8(&dev, 0x200, NV_RS_KMS_CONN_DP, &m));
    ca_multi = true;
    assert(hp_x34_rgb8(&dev, 0x200, NV_RS_KMS_CONN_DP, &m));
    assert(hp_x34_rgb8(&dev, 0x100, NV_RS_KMS_CONN_HDMI, &m));
    dev.caps.core_channel_class = 0xc97d;
    assert(!hp_x34_rgb8(&dev, 0x100, NV_RS_KMS_CONN_HDMI, &m));
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "probe"
            subprocess.run(
                [os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Werror", "-x", "c", "-", "-o", str(exe)],
                input=fixture.replace("HELPER", source[start:end]), text=True, check=True,
            )
            subprocess.run([exe], check=True)


if __name__ == "__main__":
    unittest.main()
