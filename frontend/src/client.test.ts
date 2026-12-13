import { it, expect, vi } from "vitest";
import { call, defaults, percent } from "./client";
it("keeps protection on at full strength", () => {
  expect(defaults.protect).toBe(true);
  expect(percent(defaults.intensity)).toBe("100%");
});
it("surfaces API errors", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json({ error: { message: "Expired" } }, { status: 404 }),
  );
  await expect(call("export", {})).rejects.toThrow("Expired");
  vi.unstubAllGlobals();
});
