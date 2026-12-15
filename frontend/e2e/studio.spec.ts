import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
for (const width of [1440, 390])
  test("Grade and export " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    const save = page.getByRole("button", { name: "Export" });
    await expect(save).toBeEnabled();
    expect(
      await page.evaluate(() => document.body.scrollWidth),
    ).toBeLessThanOrEqual(width);
    await page.screenshot({ path: "/tmp/studio" + width + ".png" });
    await page
      .locator("input[type=file]")
      .setInputFiles("public/astronaut.png");
    await expect(page.getByText("512 × 512 · sRGB")).toBeVisible();
    await expect(save).toBeEnabled();
    const original = await page
      .getByRole("img", { name: "Original", exact: true })
      .getAttribute("src");
    await expect(
      page.getByRole("img", { name: "Photograph" }),
    ).not.toHaveAttribute("src", original!);
    const lock = page.getByRole("button", { name: "Colour only" });
    await expect(lock).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByLabel(/^exposure/i)).toHaveCount(0);
    for (const name of ["Focus", "Detail", "Colour cast"]) {
      await page.getByRole("button", { name, exact: true }).click();
      await expect(
        page.getByRole("img", { name: name + " analysis map" }),
      ).toBeVisible();
      if (name === "Focus")
        await page.screenshot({ path: "/tmp/focus" + width + ".png" });
    }
    await page.getByRole("button", { name: "Compare" }).click();
    await page.getByLabel("Comparison").press("ArrowLeft");
    await lock.click();
    await page.getByLabel(/^exposure/i).press("ArrowRight");
    await lock.click();
    await page.getByLabel("Aesthetic").selectOption("Warm cinematic");
    await page.getByLabel(/^temperature/i).press("ArrowRight");
    await expect(page.getByRole("status")).toHaveText("Warm cinematic");
    await page.getByRole("button", { name: "Skin protection" }).click();
    await expect(save).toBeEnabled();
    const event = page.waitForEvent("download");
    await save.click();
    const bytes = await readFile(await (await event).path());
    expect([bytes.readUInt32BE(16), bytes.readUInt32BE(20)]).toEqual([
      512, 512,
    ]);
    await page.getByRole("button", { name: "Reset" }).click();
    await expect(page.getByLabel(/Intensity/)).toHaveValue("0");
    await page.getByText("Auto Grade").click();
    await expect(page.getByLabel(/Intensity/)).toHaveValue("100");
  });
