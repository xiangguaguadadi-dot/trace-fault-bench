"""Validate the frozen predictions and regenerate both baseline tables locally."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from evaluate import METRICS, report
from inference import sha

LABELS = {
    'direct_glm': 'GLM-5.4 · Direct',
    'rca_glm': 'GLM-5.4 · RCA-assisted',
    'direct_luna': 'GPT-6 Luna · Direct',
    'rca_luna': 'GPT-6 Luna · RCA-assisted',
    'direct_flash': 'GLM-5.3-Flash · Direct',
    'rca_flash': 'GLM-5.3-Flash · RCA-assisted',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'runs' / 'baselines')
    args = parser.parse_args()
    manifest = json.loads((HERE / 'manifest.json').read_text(encoding='utf-8'))
    for name, expected in manifest['files'].items():
        if sha((HERE / name).read_bytes()) != expected:
            raise ValueError(f'Prediction checksum mismatch ({name})')

    for view, groups in manifest['expected_hits'].items():
        paths = {}
        expected = {}
        for method, hits in groups.items():
            label = LABELS[method]
            source = HERE / 'predictions' / view / method
            paths[label] = (source / 'top1.jsonl', source / 'top3.jsonl')
            expected[label] = {
                metric: dict(hits=n, total=50, accuracy=n / 50)
                for metric, n in zip(METRICS, hits, strict=True)
            }
        report(paths, args.out / view, f'TraceFault Bench · {view}', expected)


if __name__ == '__main__':
    main()
