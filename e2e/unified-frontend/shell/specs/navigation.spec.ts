import { expect, test } from "@playwright/test";

test("the root path redirects to /home", async ({ page }) => {
	await page.goto("/");
	//// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
	await expect(page).toHaveURL(/\/suite\/home$/);
	await expect(page.getByRole("heading", { name: "Recent" })).toBeVisible();
});

test("the rail moves between Home and Drive", async ({ page }) => {
	//// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
	await page.goto("/suite/home");
	const rail = page.getByRole("navigation", { name: "Areas" });
	await expect(rail).toBeVisible();

	await rail.getByRole("link", { name: "Drive" }).click();
	await expect(page).toHaveURL(/\/drive$/);
	await expect(page.getByRole("group", { name: "Locations" })).toBeVisible();

	await rail.getByRole("link", { name: "Home" }).click();
	//// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
	await expect(page).toHaveURL(/\/suite\/home$/);
	await expect(page.getByRole("heading", { name: "Upcoming" })).toBeVisible();
});
