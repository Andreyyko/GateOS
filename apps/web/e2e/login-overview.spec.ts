import { expect, test } from "@playwright/test";

test.describe("GateOS dashboard smoke", () => {
  test("login and land on overview with live feed chrome", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();

    await page.getByLabel("Email").fill("owner@gateos.example");
    await page.getByLabel("Password").fill("GateOS-Dev-Owner-1");
    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page).toHaveURL(/\/overview/);
    await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
    await expect(page.getByText(/Feed (connected|reconnecting)/i)).toBeVisible();
  });

  test("simulator page shows live position panel", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("Email").fill("owner@gateos.example");
    await page.getByLabel("Password").fill("GateOS-Dev-Owner-1");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(/\/overview/);

    await page.getByRole("link", { name: "Gate Simulator", exact: true }).click();
    await expect(page).toHaveURL(/\/simulator/);
    await expect(page.getByRole("heading", { name: "Gate Simulator" })).toBeVisible();
    await expect(page.getByText("Live position")).toBeVisible();
    await expect(page.getByRole("button", { name: "Open" })).toBeVisible();
  });
});
