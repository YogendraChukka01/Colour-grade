# V1 CPU evaluation

[Four-way contact sheet](comparison.jpg) · [Full measurements](results.json) · [Sources](../datasets/README.md)

Run `.venv/bin/python -m benchmarks.evaluate` from the project root on Linux. A fresh run writes to benchmarks/output. The checked-in report used a four-core cloud allocation with 32 GiB RAM, Python 3.12.14, OpenCV with two threads, the bundled Haar detector and no accelerator.

| Pixels | Decode + analysis | Predict | Checked preview | Checked full render + JPEG | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 600 × 400 | 150 ms | 0.13 ms | 134 ms | 139 ms | 152 MiB |
| 1536 × 1024 | 485 ms | 0.40 ms | 448 ms | 693 ms | 208 MiB |
| 3000 × 2000 | 669 ms | 0.17 ms | 457 ms | 1774 ms | 275 MiB |
| 4242 × 2828 | 991 ms | 0.11 ms | 522 ms | 3552 ms | 368 MiB |

These are individual wall-clock measurements using resized copies of the coffee photograph. Each stage ran once per size after the comparison pass. Peak RSS is the cumulative process high-water mark. Measurements exclude HTTP transfer, queueing and browser costs. Full-resolution export through the API also resolves a checked preview and decodes the source again. These timings do not establish real-time capability.

## Image comparison

Five source photographs and eight controlled variants cover exposure, colour casts, spatially mixed light, a prior LUT, a simulated sunset and a simulated night scene. Each row compares the source with 1% per-channel autocontrast, a fixed 17³ split-tone LUT and the adaptive result. Metrics are listed in the JSON in the same order. The fixed baseline has no scene-dependent logic.

- The ordinary, darkened and brightened portrait variants produced different EV adjustments. The darkest variant remained darker than the original even after correction. Clipped areas of the overexposed portrait remained featureless.
- The launch photograph kept a dark sky. The flower and simulated night image triggered automatic strength reductions to 70%.
- The sunset simulation scored as food, the simulated night scene as landscape and the severely overexposed portrait as indoor. Scores can be misleading for a strong colour cast, low detail or small faces. Global balance did not remove both casts from the mixed-light simulation.
- Real-world coverage is limited. The set lacks a diverse consented portrait panel, genuine night streets, outdoor portraits across skin tones, real sunsets and independently professionally graded photographs. Synthetic skin-colour patches test chroma suppression only. YuNet and CUDA inference have not been validated on this machine.

## Human review protocol

An independent human study remains outstanding. For each scene, randomize variant order, hide labels and review at fit and 100% on a colour-managed display. Record preference, skin naturalness, cast preservation, clipping, banding and visible texture. Allow ties and unacceptable results. Report counts and disagreements separately for each lighting and skin-tone group. No human ratings are included here.
