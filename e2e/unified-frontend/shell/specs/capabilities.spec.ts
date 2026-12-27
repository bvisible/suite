import { expect, test } from "@playwright/test";

import { patchAccount } from "../../helpers/shell";

test.afterEach(async ({ page }) => {
	await page.unrouteAll({ behavior: "wait" });
});

//// Neoffice — the Calendar no longer needs a mailbox: a desk user without one has the local calendar (maintenance#1387).
//// An account with neither a mailbox nor a desk seat (`can_use_calendar: false`) is the one that sees no Calendar item.
test("an account without jmap or a desk seat sees no Mail or Calendar rail item", async ({ page }) => {
	await patchAccount(page, {
		is_jmap_configured: false,
		can_use_calendar: false,
		capabilities: { jmap: false, calendar: false },
	});
	//// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
	await page.goto("/suite/home");
	const rail = page.getByRole("navigation", { name: "Areas" });
	await expect(rail.getByRole("link", { name: "Home" })).toBeVisible();
	await expect(rail.getByRole("link", { name: "Drive" })).toBeVisible();
	await expect(rail.getByRole("link", { name: "Mail" })).toHaveCount(0);
	await expect(rail.getByRole("link", { name: "Calendar" })).toHaveCount(0);
});

test("a direct /mail URL answers with the unavailable surface and keeps the URL", async ({ page }) => {
	const productRequests: string[] = [];
	page.on("request", (request) => {
		if (/\/api\/suite\/mail\//.test(request.url())) productRequests.push(request.url());
	});

	await patchAccount(page, {
		is_jmap_configured: false,
		is_mail_server_configured: false,
		capabilities: { jmap: false },
	});
	await page.goto("/mail");
	await expect(page.getByRole("heading", { name: /Mail is unavailable/i })).toBeVisible();
	await expect(page.getByText("This area needs a configured mail account.")).toBeVisible();
	await expect(page).toHaveURL(/\/mail$/);
	expect(productRequests).toEqual([]);
});

//// Neoffice — only Mail still needs a mailbox: the Calendar is the person's own, with or without one (tests below).
for (const area of ["mail"]) {
	test(`/${area} tells a person without a Mail account to ask their admin`, async ({ page }) => {
		await patchAccount(page, {
			is_jmap_configured: false,
			is_mail_server_configured: true,
			capabilities: { jmap: false },
		});
		await page.goto(`/${area}`);
		await expect(page.getByText("You don't have a Mail account.")).toBeVisible();
		await expect(page.getByText("Ask your admin to add one.")).toBeVisible();
	});
}

//// Neoffice — no « you don't have a Mail account » screen on /calendar for a desk user without a mailbox.
test("a desk user without a mailbox keeps the Calendar in the rail and on /calendar", async ({ page }) => {
	await patchAccount(page, {
		is_jmap_configured: false,
		is_mail_server_configured: true,
		can_use_calendar: true,
		capabilities: { jmap: false },
	});
	//// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
	await page.goto("/suite/home");
	const rail = page.getByRole("navigation", { name: "Areas" });
	await expect(rail.getByRole("link", { name: "Mail" })).toHaveCount(0);
	await expect(rail.getByRole("link", { name: "Calendar" })).toBeVisible();

	await page.goto("/calendar");
	await expect(page.getByRole("heading", { name: /Calendar is unavailable/i })).toHaveCount(0);
	await expect(page.getByText("You don't have a Mail account.")).toHaveCount(0);
});

//// Neoffice — an account with no calendar at all still gets the unavailable page, with the generic reason (not a mailbox one).
test("a direct /calendar URL answers with the unavailable surface, without a word about mail, for an account that has no calendar", async ({
	page,
}) => {
	await patchAccount(page, {
		is_jmap_configured: false,
		is_mail_server_configured: true,
		can_use_calendar: false,
		capabilities: { jmap: false, calendar: false },
	});
	await page.goto("/calendar");
	await expect(page.getByRole("heading", { name: /Calendar is unavailable/i })).toBeVisible();
	//// Neoffice — the reason is the generic one: nothing here is about a mailbox.
	await expect(page.getByText("Your account does not have the capability required for this area.")).toBeVisible();
	await expect(page.getByText("You don't have a Mail account.")).toHaveCount(0);
	await expect(page).toHaveURL(/\/calendar$/);
});

test("an account with jmap sees Mail and Calendar in the rail", async ({ page }) => {
	await patchAccount(page, { is_jmap_configured: true });
	//// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
	await page.goto("/suite/home");
	const rail = page.getByRole("navigation", { name: "Areas" });
	await expect(rail.getByRole("link", { name: "Mail" })).toBeVisible();
	await expect(rail.getByRole("link", { name: "Calendar" })).toBeVisible();
});
