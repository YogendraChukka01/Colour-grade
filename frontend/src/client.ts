export type Settings = {
  style: string;
  intensity: number;
  protect: boolean;
  colour_only: boolean;
  manual: Record<string, number>;
};
export const defaults: Settings = {
  style: "Auto",
  intensity: 1,
  protect: true,
  colour_only: true,
  manual: {},
};
export const percent = (n: number) => Math.round(100 * n) + "%";
export type Photo = {
  id: string;
  width: number;
  height: number;
  alpha: boolean;
  name: string;
  original: string;
  analysis: {
    scene: string;
    structure: {
      focus_source: string;
      shadows: number;
      highlights: number;
      grid: [number, number, number, number][][];
    };
    confidence: number;
    method: string;
    light: string;
    temperature: string;
    palette: string[];
    histogram: number[][];
  };
};
export type Grade = {
  preview: string;
  config: Settings & { reasons: string[] };
  quality: {
    retries: string[][];
    mean_delta_e?: number;
    after: { highlight_clip: number; shadow_clip: number };
  };
};
export async function call(
  route: string,
  body?: FormData | object,
  signal?: AbortSignal,
) {
  const form = body instanceof FormData;
  const response = await fetch("/api/" + route, {
    method: body ? "POST" : "GET",
    headers: form || !body ? {} : { "Content-Type": "application/json" },
    body: form ? body : JSON.stringify(body),
    signal,
  });
  if (!response.ok)
    throw Error(
      (await response.json().catch(() => null))?.error?.message ||
        "Request failed. Check your connection.",
    );
  return response;
}
