import { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Upload,
  Download,
  RotateCcw,
  SlidersHorizontal,
  ScanLine,
  Sparkles,
  Columns2,
  Image as PhotoIcon,
  Eye,
  ChevronsLeftRight,
  Aperture,
  ShieldCheck,
  ChartNoAxesColumn,
  Palette,
  ChevronDown,
} from "lucide-react";
import { defaults, call, percent, type Photo, type Grade } from "./client";
import { StructurePanel, StructureOverlay, type Layer } from "./Structure";
import "./studio.css";

const samples = ["coffee.png", "rocket.jpg", "astronaut.png"];
function Analysis({
  photo,
  grade,
  layer,
  select,
}: {
  photo: Photo;
  grade?: Grade;
  layer?: Layer;
  select: (layer?: Layer) => void;
}) {
  const a = photo.analysis,
    max = Math.max(...a.histogram.flat());
  return (
    <section className="analysis">
      <h2>
        <ScanLine />
        Image analysis
      </h2>
      <div className="flex justify-between">
        <strong>{a.scene}</strong>
        <span>{percent(a.confidence)} score</span>
      </div>
      <small>{a.method}</small>
      <p>
        {a.light} light · {a.temperature} balance
      </p>
      <div className="palette">
        {a.palette.map((color, i) => (
          <div key={i} title={color} style={{ background: color }} />
        ))}
      </div>
      <StructurePanel structure={a.structure} layer={layer} select={select} />
      <h3>RGB Histogram</h3>
      <svg
        role="img"
        aria-label="RGB histogram"
        viewBox="0 0 256 72"
        className="hist"
      >
        {a.histogram.map((channel, i) => (
          <polygon
            key={i}
            fill={["#ff606e", "#40e999", "#617fff"][i]}
            opacity=".7"
            style={{ mixBlendMode: "screen" }}
            points={
              "0,72 " +
              channel
                .map((v, j) => j * 4 + "," + (72 - 70 * Math.sqrt(v / max)))
                .join(" ") +
              " 256,72"
            }
          />
        ))}
      </svg>
      {grade && (
        <details>
          <summary>Grading decisions</summary>
          {grade.config.reasons.map((r) => (
            <p key={r}>{r}</p>
          ))}
          <p>
            Highlight clipping {percent(grade.quality.after.highlight_clip)} ·
            Shadow clipping {percent(grade.quality.after.shadow_clip)}
          </p>
        </details>
      )}
    </section>
  );
}
function Studio() {
  const [photo, setPhoto] = useState<Photo>(),
    [grade, setGrade] = useState<Grade>(),
    [settings, set] = useState(defaults),
    [options, optionsSet] = useState<{ styles: string[]; controls: string[] }>({
      styles: ["Auto"],
      controls: [],
    });
  const [lut, setLut] = useState<{
    id: string;
    name: string;
    size: number;
    strength: number;
  }>();
  const lutInput = useRef<HTMLInputElement>(null);
  const [layer, inspect] = useState<Layer>();
  const [mode, view] = useState("Compare"),
    [split, slide] = useState(46),
    [busy, status] = useState("Loading"),
    [error, warn] = useState(""),
    [format, choose] = useState("PNG"),
    [drag, hover] = useState(false);
  const input = useRef<HTMLInputElement>(null),
    active = useRef<AbortController | null>(null);
  function next() {
    active.current?.abort();
    active.current = new AbortController();
    warn("");
    return active.current.signal;
  }
  function fail(e: Error, signal: AbortSignal) {
    if (!signal.aborted) {
      status("");
      warn(e.message);
    }
  }
  async function importLut(file: File) {
    const signal = next();
    status("Importing LUT");
    try {
      const form = new FormData();
      form.append("file", file);
      const data = await (await call("luts", form, signal)).json();
      if (!signal.aborted) {
        setLut({
          id: data.lut_id,
          name: file.name,
          size: data.size,
          strength: 1,
        });
        set((current) =>
          current.intensity ? current : { ...current, intensity: 1 },
        );
        view("Compare");
        status("");
      }
    } catch (e) {
      fail(e as Error, signal);
    }
  }
  async function load(source: string | File) {
    const signal = next();
    inspect(undefined);
    status("Analysing");
    setGrade(undefined);
    setPhoto(undefined);
    try {
      const file =
        typeof source === "string"
          ? new File(
              [await (await fetch("/" + source, { signal })).blob()],
              source,
            )
          : source;
      const form = new FormData();
      form.append("file", file);
      const data = await (await call("analyze", form, signal)).json();
      if (!signal.aborted) {
        set(defaults);
        choose("PNG");
        view("Compare");
        slide(46);
        setPhoto({ ...data, name: file.name });
      }
    } catch (e) {
      fail(e as Error, signal);
    }
  }
  useEffect(() => {
    call("styles")
      .then((r) => r.json())
      .then(optionsSet)
      .catch((e) => warn(e.message));
    load(samples[0]);
  }, []);
  useEffect(() => {
    if (!photo) return;
    inspect(undefined);
    const signal = next();
    status("Rendering");
    const timer = setTimeout(async () => {
      try {
        const data = await (
          await call(
            "preview",
            {
              id: photo.id,
              ...settings,
              lut_id: lut?.id,
              lut_strength: lut?.strength,
            },
            signal,
          )
        ).json();
        if (!signal.aborted) {
          setGrade(data);
          status("");
        }
      } catch (e) {
        fail(e as Error, signal);
      }
    }, 160);
    return () => clearTimeout(timer);
  }, [photo, settings, lut]);
  async function save() {
    if (!photo) return;
    const signal = next();
    status("Exporting");
    try {
      const response = await call(
        "export",
        {
          id: photo.id,
          ...settings,
          format,
          lut_id: lut?.id,
          lut_strength: lut?.strength,
        },
        signal,
      );
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await response.blob());
      link.download =
        photo.name.replace(/\.[^.]*$/, "") + "-chroma." + format.toLowerCase();
      if (!signal.aborted) {
        link.click();
        status("");
        if (
          Number(response.headers.get("X-Intensity")) !==
          grade?.config.intensity
        )
          warn("Intensity reduced for full-resolution safety.");
      }
      setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    } catch (e) {
      fail(e as Error, signal);
    }
  }
  const compare = mode === "Compare";
  return (
    <main
      onDragOver={(e) => {
        e.preventDefault();
        hover(true);
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node)) hover(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        hover(false);
        if (e.dataTransfer.files[0]) load(e.dataTransfer.files[0]);
      }}
    >
      {drag && <div className="drop">Drop a photograph to grade</div>}
      <header>
        <div className="brand">
          <Aperture />
          Chroma <span>Engine</span>
          <small>V1</small>
        </div>
        <input
          hidden
          type="file"
          accept="image/jpeg,image/png,image/webp"
          ref={input}
          onChange={(e) => {
            if (e.target.files?.[0]) load(e.target.files[0]);
            e.target.value = "";
          }}
        />
        <button onClick={() => input.current?.click()}>
          <Upload />
          Upload
        </button>
        <div className="flex ml-auto gap-2">
          <button
            title="Reset"
            aria-label="Reset"
            onClick={() => {
              set({ ...defaults, intensity: 0 });
              inspect(undefined);
              view("Graded");
            }}
          >
            <RotateCcw />
          </button>
          <select
            aria-label="Export format"
            value={format}
            onChange={(e) => choose(e.target.value)}
          >
            <option>PNG</option>
            {!photo?.alpha && <option>JPEG</option>}
            <option>WEBP</option>
          </select>
          <button
            className="primary"
            disabled={!grade || !!busy || !!error}
            onClick={save}
          >
            <Download />
            Export
          </button>
        </div>
      </header>
      {error && (
        <button role="alert" onClick={() => warn("")}>
          {error} ×
        </button>
      )}
      <div className="workspace">
        <article>
          <div className="toolbar">
            <div className="modes">
              {[
                ["Original", Eye],
                ["Compare", Columns2],
                ["Graded", PhotoIcon],
              ].map(([name, Icon]) => (
                <button
                  key={String(name)}
                  aria-pressed={!layer && mode === name}
                  onClick={() => {
                    inspect(undefined);
                    view(String(name));
                  }}
                >
                  <Icon />
                  {String(name)}
                </button>
              ))}
            </div>
          </div>
          <div className="canvas">
            {photo ? (
              <figure
                style={{
                  aspectRatio: photo.width + "/" + photo.height,
                  width:
                    "min(100%, calc(var(--height) * " +
                    photo.width / photo.height +
                    "))",
                }}
              >
                <img
                  src={
                    layer || mode === "Original"
                      ? photo.original
                      : grade?.preview || photo.original
                  }
                  alt="Photograph"
                />
                {layer && (
                  <StructureOverlay
                    structure={photo.analysis.structure}
                    layer={layer}
                  />
                )}
                {!layer && compare && (
                  <>
                    <img
                      alt="Original"
                      src={photo.original}
                      style={{
                        clipPath: "inset(0 " + (100 - split) + "% 0 0)",
                      }}
                    />
                    <b>Before</b>
                    <b className="right">{grade ? "After" : "Grading…"}</b>
                    <div className="line" style={{ left: split + "%" }}>
                      <ChevronsLeftRight />
                    </div>
                    <input
                      type="range"
                      aria-label="Comparison"
                      value={split}
                      onChange={(e) => slide(+e.target.value)}
                    />
                  </>
                )}
              </figure>
            ) : (
              <button onClick={() => input.current?.click()}>
                Drop or choose a photo
              </button>
            )}
          </div>
          <footer>
            <span>{photo?.name}</span>
            {photo && (
              <span>
                {photo.width} × {photo.height} · sRGB
              </span>
            )}
            <span className="ml-auto" role="status">
              {busy || grade?.config.style}
            </span>
          </footer>
          <div className="samples">
            <h3>Samples</h3>
            {samples.map((s, i) => (
              <button
                key={s}
                aria-pressed={photo?.name === s}
                onClick={() => load(s)}
              >
                <img src={"/" + s} alt={["Coffee", "Launch", "Portrait"][i]} />
              </button>
            ))}
            <button
              title="Choose a photograph"
              onClick={() => input.current?.click()}
            >
              <Upload />
            </button>
            <small className="ml-auto">Drop JPEG, PNG or WebP</small>
          </div>
        </article>
        <aside>
          <section>
            <h2>
              <SlidersHorizontal />
              Adjustments
            </h2>
            <button
              className="auto"
              disabled={!photo}
              onClick={() => {
                inspect(undefined);
                set({
                  ...defaults,
                  colour_only: settings.colour_only,
                  protect: settings.protect,
                });
                view("Compare");
              }}
            >
              <Sparkles />
              Auto Grade
            </button>
            <h3>Aesthetic</h3>
            <div className="relative">
              <select
                className="w-full appearance-none"
                aria-label="Aesthetic"
                value={settings.style}
                onChange={(e) =>
                  set({
                    ...settings,
                    style: e.target.value,
                    intensity: settings.intensity || 1,
                  })
                }
              >
                {options.styles.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
              <ChevronDown className="absolute right-3 top-3 pointer-events-none" />
            </div>
            <h3>Custom LUT</h3>
            <input
              hidden
              type="file"
              accept=".cube"
              aria-label="LUT file"
              ref={lutInput}
              onChange={(e) => {
                if (e.target.files?.[0]) importLut(e.target.files[0]);
                e.target.value = "";
              }}
            />
            <div className="flex gap-2">
              <button
                onClick={() => lutInput.current?.click()}
                disabled={!photo || !!busy}
              >
                {lut ? "Replace .cube LUT" : "Import .cube LUT"}
              </button>
              {lut && (
                <button onClick={() => setLut(undefined)} disabled={!!busy}>
                  Remove LUT
                </button>
              )}
            </div>
            {lut && (
              <>
                <p className="break-all">
                  {lut.name} · {lut.size}³
                </p>
                <label>
                  LUT strength <span>{percent(lut.strength)}</span>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={lut.strength * 100}
                    onChange={(e) =>
                      setLut({ ...lut, strength: +e.target.value / 100 })
                    }
                  />
                </label>
              </>
            )}
            <label>
              Intensity <span>{percent(settings.intensity)}</span>
              <input
                type="range"
                min="0"
                max="100"
                value={settings.intensity * 100}
                onChange={(e) =>
                  set({ ...settings, intensity: +e.target.value / 100 })
                }
              />
            </label>
            <button
              className="toggle colour-lock"
              aria-pressed={settings.colour_only}
              onClick={() =>
                set({ ...settings, colour_only: !settings.colour_only })
              }
            >
              <Palette /> Colour only <i />
            </button>
            <small>
              {settings.colour_only
                ? "Preserves original brightness and contrast"
                : "Exposure and tone adjustments enabled"}
            </small>
            <button
              className="toggle"
              aria-pressed={settings.protect}
              onClick={() => set({ ...settings, protect: !settings.protect })}
            >
              <ShieldCheck />
              Skin protection
              <i />
            </button>
            {busy === "" &&
              grade &&
              settings.intensity > 0 &&
              (grade.quality.mean_delta_e ?? Infinity) < 2 && (
                <p>
                  {grade.quality.mean_delta_e === 0
                    ? "The grade left this preview unchanged."
                    : "This grade makes a subtle change."}{" "}
                  Try an aesthetic like Teal and orange for a stronger colour
                  shift.
                </p>
              )}
            {!!grade?.quality.retries.length && (
              <p>
                Quality guard reduced intensity to{" "}
                {percent(grade.config.intensity)}.
              </p>
            )}
          </section>
          {photo && (
            <Analysis
              photo={photo}
              grade={grade}
              layer={layer}
              select={(value) => {
                inspect(value);
                if (value && window.matchMedia("(max-width: 850px)").matches)
                  document
                    .querySelector(".canvas")
                    ?.scrollIntoView({ block: "center" });
              }}
            />
          )}
          <section>
            <h2>
              <ChartNoAxesColumn />
              Manual adjustments
            </h2>
            {options.controls
              .filter(
                (k) =>
                  !settings.colour_only ||
                  ["temperature", "tint", "saturation", "vibrance"].includes(k),
              )
              .map((k) => (
                <label key={k}>
                  {k}
                  <span>{Math.round(100 * (settings.manual[k] || 0))}</span>
                  <input
                    type="range"
                    min="-100"
                    max="100"
                    value={(settings.manual[k] || 0) * 100}
                    onChange={(e) =>
                      set({
                        ...settings,
                        intensity: settings.intensity || 1,
                        manual: {
                          ...settings.manual,
                          [k]: +e.target.value / 100,
                        },
                      })
                    }
                  />
                </label>
              ))}
          </section>
        </aside>
      </div>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<Studio />);
