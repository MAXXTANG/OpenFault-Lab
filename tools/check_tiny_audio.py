"""Cross-check local feature journal scores in Python and host C, without loading a device (MIT)."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import tempfile
from train_tiny_audio import frames, score, header

ROOT = Path(__file__).resolve().parents[1]
RUNNER = r"""
#include <stdio.h>
#include "tiny_audio.h"
#include "weights.h"
int main(void) {
    of_features f = {0};
    f.rms_dbfs = -60.0f;  /* Input journal quality is checked on import. */
    while (scanf("%f", &f.bands_dbfs[0]) == 1) {
        for (unsigned j = 1; j < OF_BANDS; j++)
            if (scanf("%f", &f.bands_dbfs[j]) != 1) return 2;
        float err;
        if (!of_audio_mse(&of_local_model, &f, &err)) return 3;
        printf("%.9g\n", (double)err);
    }
    return 0;
}
"""


def check(rows, model, cc):
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        (tmp/"weights.h").write_text(header(model))
        (tmp/"main.c").write_text(RUNNER)
        common = ROOT/"firmware/common"
        subprocess.run([cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-Os", "-I", str(common),
                        str(tmp/"main.c"), str(common/"tiny_audio.c"), "-lm", "-o", str(tmp/"replay")],
                       check=True)
        lines = [" ".join(map(str, values)) for _, values in rows]
        out = subprocess.run([str(tmp/"replay")], input="\n".join(lines)+"\n",
                             text=True, capture_output=True, check=True)
    actual = list(map(float, out.stdout.split()))
    expected = [score(model, values) for _, values in rows]
    if len(actual) != len(expected) or not expected:
        raise ValueError("Missing comparisons")
    for index, (a, b) in enumerate(zip(actual, expected)):
        if not math.isfinite(a) or not math.isclose(a, b, abs_tol=1.e-5, rel_tol=1.e-5):
            raise ValueError(f"Mismatch at row {index}")
    return dict(n=len(rows), max_abs_error=max(abs(a-b) for a,b in zip(actual,expected)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--model-dir", type=Path, required=True)
    p.add_argument("--cc", default="cc")
    args = p.parse_args()
    model = json.loads((args.model_dir/"model.json").read_text())
    if set(model) != {"mean", "inv_std", "encoder", "enc_bias", "decoder", "dec_bias"}:
        raise ValueError("Unexpected model")
    metrics = args.model_dir/"metrics.json"
    reference = json.loads(metrics.read_text()).get("training_median_dbfs") if metrics.exists() else None
    if (args.model_dir/"weights.h").read_text() != header(model, reference):
        raise ValueError("Export differs from supplied weights")
    with args.input.open() as f:
        print(json.dumps(check(list(frames(f)), model, args.cc)))


if __name__ == "__main__":
    main()
