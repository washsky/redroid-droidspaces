#!/usr/bin/env python3
"""Compile the actual ZygoteInit.java mask expression, with a minimal capget fixture."""
from pathlib import Path
import subprocess, tempfile, sys, re
src = Path(sys.argv[1]).read_text()
expr, = re.findall(r'capabilities &= [^;]*data\[0\]\.effective[^;]*;', src)
code = """
class Test {
    static class Word { int effective; }
    static long filtered(long capabilities, long available) {
        Word[] data = {new Word(), new Word()};
        data[0].effective = (int) available;
        data[1].effective = (int) (available >>> 32);
        EXPRESSION
        return capabilities;
    }
    public static void main(String[] args) {
        long request = 0x1804887c20L;
        if (filtered(request, 0xbdacfffbL) != 0x4887c20L) throw new AssertionError("PDEM30 standard");
        if (filtered(request, 0x1abdacffffL) != request) throw new AssertionError("PDEM30 nocaps");
        long[] masks = {0, -1, 0x80000000L, 0x7fffffffL, 0x1800000000L, 0x8000000080000000L};
        for (long allowed : masks)
            for (int i = 0; i < 64; ++i)
                if (filtered(1L << i, allowed) != (allowed & (1L << i))) throw new AssertionError(i);
        System.out.println("PASS: 2 PDEM30 cases and 384 bit checks");
    }
}
""".replace('EXPRESSION', expr)
with tempfile.TemporaryDirectory() as d:
    Path(d, 'Test.java').write_text(code)
    subprocess.run(['javac', 'Test.java'], cwd=d, check=True)
    sys.exit(subprocess.run(['java', 'Test'], cwd=d).returncode)
