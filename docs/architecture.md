# Processing architecture

## Boundaries

The React client holds controls, normalized comparison previews and an opaque session ID. It debounces changes for 160 ms, aborts superseded requests and only applies the current result. FastAPI validates settings with Pydantic. Services own a bounded, expiring memory cache and orchestrate the engine. Engine modules have no dependency on the API or browser.

The backend decodes supported images from bytes with Pillow, normalizes EXIF orientation, transforms tagged images to the bundled LittleCMS sRGB profile and separates alpha. Untagged RGB is treated as sRGB. Only colour data enters the transforms. PNG preserves alpha exactly. Transparent RGB may influence the analysis. High bit depth inputs are reduced to 8-bit RGB before grading.

## Engine contract

- `analyze(image)` returns JSON-compatible statistics and a soft protection mask on a maximum 1024-pixel long edge. CIELAB L* quantiles, neutral RGB residuals, hue occupancy, gradients, line segments and face detections contribute to the scene scores. Estimated direction is the brightest image border region. Temperature is relative to neutral samples. Neither is a calibrated illuminant measurement.
- `predict(analysis, style, intensity, protect, manual)` resolves Auto, then computes bounded corrections from the image and style targets. For example, the difference between target and measured lightness drives EV. A face influences that estimate when present. Low confidence, strong existing saturation and uncertain segmentation attenuate stylization. Prediction produces a portable parameter dictionary with reasons.
- `render(image, config, mask, lut=None)` works in horizontal strips of at most 400,000 pixels. It resizes the mask once, keeps RGB in float32 and copies source alpha. The returned fraction describes final gamut compression. The optional LUT takes a normalized N×N×N×3 RGB array indexed in R,G,B order. Trilinear interpolation weights the eight neighbours. The benchmark uses a generated fixed table for comparison only.
- `checked(image, config, mask)` compares normalized source and rendered samples. It reduces intensity to 70%, 45%, 20% and finally zero if required. Preview and export resolve the same settings. Export rechecks full-render samples and can further reduce intensity. The response records any rejected attempts.

## Regional colour grading

The analysis pass pools colour difference from the outer frame, face coverage, luminance texture at two scales and evidence from neutral midtones on a compact grid. Low-confidence local casts shrink toward the global estimate. Fully transparent pixels have zero weight in the grid. Rendering interpolates the same grid in absolute image coordinates for every strip, attenuating style changes over likely focal regions and texture. Analysis overlays are rendered only in the browser.

The studio defaults to colour-only grading. It bypasses the exposure, shoulder and tone operations below. After white balance, stylization and protection, the engine converts the adjusted RGB values to linear light, subtracts their Rec. 709 luminance and adds the original pixel luminance. It scales the remaining chroma around that neutral value to fit the gamut. This preserves relative luminance before quantization. The reference is the colour-managed sRGB source. Eight-bit rounding introduces small differences and lossy export introduces further changes.

## Colour operations

1. Invert the sRGB transfer function, multiply linear RGB by exposure and white balance gains, apply a soft shoulder and return to display RGB.
2. Derive luma, remap black and white points, apply gamma, adaptive midtone contrast and shadow/highlight adjustments, and add the luma difference back to RGB.
3. Use OpenCV HLS for selective hue shifts, chroma and vibrance. Apply smooth channel curves and luminance-weighted cool/warm colour balance. Apply an optional LUT.
4. Combine YCrCb and Lab evidence with feathered face ellipses. Suppress chromatic change more strongly within likely skin while retaining luminance changes. The fallback is conservative global stylization. No blur is applied to the photograph.
5. Blend by intensity, compress remaining excursions toward the neutral axis, quantize and reattach alpha. Zero intensity skips the transform.
6. Assess additional clipped highlights and shadows, high chroma, luma contrast, Laplacian detail, increased flat steps, skin-region colour change and final gamut compression. Flat steps are a rough banding indicator. Validation checks dimensions and finite output. These checks cannot establish artistic quality or recover detail absent from the source.

## Model and deployment roadmap

Keep the renderer and safety checks as independent references. For V2, collect licensed or consented source/editor pairs, with edit settings and display profiles where available. Split by photographer, subject and capture session before augmentation. Train a compact PyTorch parameter predictor against the bounded parameter contract, with rendering losses for perceptual colour error, clipping and protected-region drift. Compare with the shipped heuristics on held-out scenes, varied skin tones and blinded human preferences. Export only after CPU ONNX parity checks.

For V3, learn weights over regularized monotonic LUTs with smoothness and identity penalties. V4 can add consented semantic masks with edge and fairness evaluation. For V5, benchmark temporal smoothing, exposure transitions and memory on real devices before choosing LiteRT or mobile GPU rendering. Keep V6 preferences opt-in and V7 reference matching separate from identity or content reconstruction. Uploaded V1 photos are never added to training data.
