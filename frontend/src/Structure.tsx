import { useEffect, useRef } from "react";
import { percent, type Photo } from "./client";

const layers = ["Focus", "Detail", "Colour cast"] as const;
export type Layer = (typeof layers)[number];
type Structure = Photo["analysis"]["structure"];

export function StructurePanel({
  structure,
  layer,
  select,
}: {
  structure: Structure;
  layer?: Layer;
  select: (value?: Layer) => void;
}) {
  const shadows = Math.round(100 * structure.shadows);
  const highlights = Math.min(
    100 - shadows,
    Math.round(100 * structure.highlights),
  );
  return (
    <>
      <h3>Image structure</h3>
      <div className="tone-strip" aria-hidden>
        <div style={{ width: percent(structure.shadows) }} />
        <div style={{ width: percent(structure.highlights) }} />
      </div>
      <div className="tone-values">
        <span>{shadows}% dark</span>
        <span>{100 - highlights - shadows}% mid</span>
        <span>{highlights}% light</span>
      </div>
      <div role="group" aria-label="Inspect image structure" className="layers">
        {layers.map((name) => (
          <button
            key={name}
            aria-pressed={layer === name}
            onClick={() => select(layer === name ? undefined : name)}
          >
            {name}
          </button>
        ))}
      </div>
      <p>
        {layer === "Focus"
          ? structure.focus_source + " · estimated focus"
          : layer === "Detail"
            ? "Fine texture and local edges"
            : layer === "Colour cast"
              ? "Local casts estimated from neutral colours"
              : "Select a map to inspect the original."}
      </p>
    </>
  );
}

export function StructureOverlay({
  structure,
  layer,
}: {
  structure: Structure;
  layer: Layer;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const context = canvas.current?.getContext("2d");
    if (!context) return;
    const data = context.createImageData(
      structure.grid[0].length,
      structure.grid.length,
    );
    structure.grid.flat().forEach(([focus, detail, warmth, tint], i) => {
      const colour =
        layer === "Colour cast"
          ? [
              Math.max(0, warmth - tint / 2),
              Math.max(0, tint),
              Math.max(0, -warmth - tint / 2),
            ]
          : [0, 1, 0.9];
      const peak = Math.max(...colour, 1);
      const opacity =
        layer === "Colour cast"
          ? Math.hypot(warmth, tint) / 60
          : (layer === "Detail" ? detail : focus) / 850;
      data.data.set(
        [...colour.map((c) => (255 * c) / peak), Math.min(225, opacity * 225)],
        i * 4,
      );
    });
    context.putImageData(data, 0, 0);
  }, [layer, structure]);
  return (
    <>
      <canvas
        className="structure-overlay"
        ref={canvas}
        width={structure.grid[0].length}
        height={structure.grid.length}
        role="img"
        aria-label={layer + " analysis map"}
      />
      <b>{layer} map</b>
    </>
  );
}
