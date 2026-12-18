"""Exercise the NVOS32 reply pin before RM publishes an allocation."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[2] / "kernel-open/nvidia/rmapi_node.c"


class DescriptorReply(unittest.TestCase):
    def test_copy_across_pages_and_partial_pin(self):
        text = SOURCE.read_text()
        begin = text.index("struct nv_rs_desc_reply {")
        end = text.index("static long nv_rs_rmapi_ioctl(", begin)
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "reply"
            subprocess.run(
                [os.getenv("CC", "cc"), "-Wall", "-Werror", "-x", "c", "-", "-o", str(exe)],
                check=True, text=True, input=FIXTURE.replace("HELPERS", text[begin:end]),
            )
            subprocess.run([exe], check=True)


FIXTURE = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <string.h>
typedef unsigned char u8;
#define __user
#define PAGE_SIZE 4096UL
#define PAGE_MASK (~(PAGE_SIZE - 1))
#define FOLL_WRITE 1
#define access_ok(ptr, size) ((ptr) != NULL)
#define offset_in_page(ptr) ((ptr) & ~PAGE_MASK)
#define DIV_ROUND_UP(x, n) (((x) + (n) - 1) / (n))
#define min_t(t, a, b) ((t)(a) < (t)(b) ? (a) : (b))
struct page { u8 data[PAGE_SIZE]; };
static struct page mem[2];
static long available, pins;
static int lock_depth;
#define mmap_read_lock(mm) do { assert(lock_depth == 0); ++lock_depth; } while (0)
#define mmap_read_unlock(mm) do { assert(lock_depth == 1); --lock_depth; } while (0)
static long nv_rs_pin_user_pages(unsigned long start, unsigned count, int flags, struct page **pages)
{
    assert(lock_depth == 1);
    assert(flags == FOLL_WRITE && start == PAGE_SIZE && count <= 2);
    if (available < 0)
        return available;
    pins = available < count ? available : count;
    for (int i = 0; i < pins; i++)
        pages[i] = &mem[i];
    return pins;
}
static void unpin_user_pages(struct page **pages, unsigned count)
{
    assert(!lock_depth);
    assert(pages[0] == mem && pins == count);
    pins -= count;
}
static void unpin_user_pages_dirty_lock(struct page **pages, unsigned count, bool dirty)
{
    assert(dirty);
    unpin_user_pages(pages, count);
}
#define memcpy_to_page(p, off, src, n) memcpy((p)->data + (off), src, n)
HELPERS
int main(void)
{
    struct nv_rs_desc_reply out = {0};
    u8 block[0xb8];
    memset(block, 0x5a, sizeof(block));
    void *cross = (void *)(2 * PAGE_SIZE - 4);
    for (available = -1; available < 2; available++) {
        assert(nv_rs_desc_reply_pin(&out, cross, sizeof(block)) == -EFAULT);
        assert(!lock_depth && !pins && !out.count);
    }
    assert(nv_rs_desc_reply_pin(&out, cross, sizeof(block)) == 0 && out.count == 2);
    nv_rs_desc_reply_copy(&out, block, sizeof(block));
    assert(!pins && !out.count);
    assert(!memcmp(mem[0].data + PAGE_SIZE - 4, block, 4));
    assert(!memcmp(mem[1].data, block + 4, sizeof(block) - 4));
    assert(!mem[0].data[PAGE_SIZE - 5] && !mem[1].data[sizeof(block) - 4]);
    assert(nv_rs_desc_reply_pin(&out, (void *)PAGE_SIZE, sizeof(block)) == 0 && out.count == 1);
    nv_rs_desc_reply_copy(&out, block, sizeof(block));
    assert(!memcmp(mem[0].data, block, sizeof(block)) && !pins && !out.count);
    return 0;
}
"""

if __name__ == "__main__":
    unittest.main()
