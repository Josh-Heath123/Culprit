// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";

import { expect, test, type Page, type Route } from "@playwright/test";

import { go, open, state } from "../e2e/fixtures.ts";

/** The dashboard's screens, for the review to judge (Phase 44 batch 5,
 * decision 2; docs/FIELD_READINESS_PLAN.md §4.7). Evidence, not a check:
 * nothing here fails on what it sees, with one exception: a state that
 * answered none of the /api/ requests the populated page made, and whose
 * picture is byte for byte the populated one at every width, was never
 * drawn, and that fails the run. (Answering nothing alone is not enough:
 * a request an earlier page made under the same state, still held, is
 * one the page reuses rather than makes again.) It renders every route in
 * src/routes/ at 390, 768 and 1440 px wide, in five states, and records
 * beside each screenshot what a picture cannot show: console errors,
 * horizontal overflow, and text below WCAG 2.2 AA contrast.
 *
 * The states:
 *   populated    the quickstart's own data, and what global setup seeds;
 *   empty        each of the route's API answers with its lists emptied
 *                (a list route), or 404 (a record's route: the record is
 *                missing);
 *   error        each of the route's API calls answered 500;
 *   loading      each of the route's API calls held unanswered;
 *   overflowing  the real answers, each list twelve times as long and
 *                every displayed text field lengthened with an unbroken
 *                run of characters.
 * Everything but `populated` is made in the browser, by answering the
 * page's own requests to /api/ (never /api/auth/, so the session holds);
 * the stack is the e2e one, unchanged. The manifest says, for each
 * screenshot, which state it is and how it was made.
 *
 * Run by ci-cd.yml's `screens` job, started by hand only; `just screens`
 * against a quickstart stack. Writes to $CULPRIT_SCREENS_DIR (default
 * frontend/screens/.out, ignored). Signs in once, with the quickstart's
 * generated admin, and moves inside the app, as the e2e tour does. */

const WIDTHS = [390, 768, 1440] as const;
const STATES = ["populated", "empty", "error", "loading", "overflowing"] as const;
type State = (typeof STATES)[number];

const OUT = process.env.CULPRIT_SCREENS_DIR ?? path.resolve(import.meta.dirname, ".out");

interface Screen {
  name: string;
  path: () => string;
  /** A record's page: `empty` means the record is missing. */
  record?: boolean;
}

interface Entry {
  file: string;
  /** /api/ requests the page made under this state (populated), or that
   * this state answered (every other state). */
  apiRequests?: number;
  /** The picture is byte for byte the populated one at this width. Not a
   * failure (an empty state can be what a page with nothing in it already
   * shows), but a state the review cannot take as drawn without looking. */
  samePictureAsPopulated?: boolean;
  route: string;
  path: string;
  state: State;
  width: number;
  made: string;
  consoleErrors: string[];
  horizontalOverflowPx: number;
  contrastBelowAA: Contrast[];
  note?: string;
}

interface Contrast {
  text: string;
  ratio: number;
  required: number;
  color: string;
  background: string;
  fontSize: string;
}

const MADE: Record<State, string> = {
  populated: "the quickstart's data and global setup's seeds, unchanged",
  empty: "each /api/ answer's lists emptied and counts zeroed in the browser (a record's page: answered 404)",
  error: "each /api/ call answered 500 in the browser",
  loading: "each /api/ call held unanswered in the browser",
  overflowing: "each /api/ answer's top-level lists repeated 12 times and its display text lengthened, in the browser",
};

// ---- the answers each state gives -------------------------------------

const API = /\/api\/(?!auth\/)/;
const LONG = " overflowing-text overflowing-text overflowing-text " + "W".repeat(72);
const DISPLAY = /name|title|symptom|label|summary|description|username|environment|message|detail|statement|reason|text|subject|component|service|host|url|address/i;
const KEEP = /(^id$|_id$|Id$|_at$|At$|status|state|kind|role|verdict|severity|type|outcome|effect|plane|method|format|version|token)/;

function emptied(value: unknown): unknown {
  if (Array.isArray(value)) return [];
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).map(([key, field]) => [
        key,
        Array.isArray(field) ? [] : /^(total|count)$/.test(key) && typeof field === "number" ? 0 : field,
      ]),
    );
  }
  return value;
}

function lengthened(value: unknown, key = ""): unknown {
  if (typeof value === "string") {
    return DISPLAY.test(key) && !KEEP.test(key) && value.length > 0 ? value + LONG : value;
  }
  if (Array.isArray(value)) return value.map((item) => lengthened(item, key));
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).map(([field, inner]) => [field, lengthened(inner, field)]),
    );
  }
  return value;
}

function repeated(items: unknown[]): unknown[] {
  if (!items.every((item) => item && typeof item === "object")) return items;
  const out: unknown[] = [];
  for (let copy = 0; copy < 12; copy += 1) {
    for (const item of items as Record<string, unknown>[]) {
      out.push(copy === 0 ? item : { ...item, ...(typeof item.id === "string" ? { id: `${item.id}-${copy}` } : {}) });
    }
  }
  return out;
}

function overflowing(value: unknown): unknown {
  let body = value;
  if (Array.isArray(body)) body = repeated(body);
  else if (body && typeof body === "object") {
    body = Object.fromEntries(
      Object.entries(body as Record<string, unknown>).map(([key, field]) => [
        key,
        Array.isArray(field) ? repeated(field) : key === "total" && typeof field === "number" ? field * 12 : field,
      ]),
    );
  }
  return lengthened(body);
}

async function answer(route: Route, how: State, record: boolean, held: Route[]): Promise<void> {
  if (how === "loading") {
    held.push(route);
    return;
  }
  if (how === "error") {
    await route.fulfill({ status: 500, contentType: "application/json", body: '{"detail":"Internal Server Error"}' });
    return;
  }
  if (how === "empty" && record) {
    await route.fulfill({ status: 404, contentType: "application/json", body: '{"detail":"Not found"}' });
    return;
  }
  const real = await route.fetch();
  const type = real.headers()["content-type"] ?? "";
  if (!real.ok() || !type.includes("json")) {
    await route.fulfill({ response: real });
    return;
  }
  const body = (await real.json()) as unknown;
  await route.fulfill({ response: real, json: how === "empty" ? emptied(body) : overflowing(body) });
}

// ---- what a picture cannot show ------------------------------------------

/** Settled: no request in flight for 500 ms (at most 15 s). A held
 * request never settles, so the loading state waits a fixed second. */
async function settle(page: Page, inFlight: () => number, how: State): Promise<void> {
  if (how === "loading") {
    await page.waitForTimeout(1000);
    return;
  }
  const deadline = Date.now() + 15_000;
  let quietSince = Date.now();
  while (Date.now() < deadline) {
    if (inFlight() > 0) quietSince = Date.now();
    else if (Date.now() - quietSince >= 500) break;
    await page.waitForTimeout(100);
  }
  await page.waitForTimeout(300); // the 150–220 ms transitions end
}

/** Text whose contrast with what is drawn behind it is below WCAG 2.2 AA
 * (1.4.3): 4.5:1, or 3:1 for large text (24 px, or 18.66 px bold). The
 * background is the nearest ancestor's opaque colour; text over an image
 * or a gradient is skipped, and opacity is not folded in. */
async function contrast(page: Page): Promise<Contrast[]> {
  return page.evaluate(() => {
    const parse = (value: string): [number, number, number, number] | null => {
      const match = value.match(/rgba?\(([^)]+)\)/);
      if (!match) return null;
      const parts = match[1].split(/[ ,/]+/).filter(Boolean).map(Number);
      return [parts[0], parts[1], parts[2], parts.length > 3 ? parts[3] : 1];
    };
    const luminance = ([r, g, b]: number[]) => {
      const channel = (c: number) => {
        const s = c / 255;
        return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
      };
      return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
    };
    const backgroundOf = (element: Element | null): number[] | null => {
      for (let node = element; node; node = node.parentElement) {
        const style = getComputedStyle(node);
        if (style.backgroundImage && style.backgroundImage !== "none") return null;
        const colour = parse(style.backgroundColor);
        if (colour && colour[3] >= 0.99) return colour;
      }
      return [255, 255, 255, 1];
    };
    const found = new Map<string, Contrast>();
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = (node.textContent ?? "").trim();
      const element = node.parentElement;
      if (!text || !element) continue;
      const box = element.getBoundingClientRect();
      const style = getComputedStyle(element);
      if (box.width === 0 || box.height === 0 || style.visibility === "hidden" || style.display === "none") continue;
      const colour = parse(style.color);
      const background = backgroundOf(element);
      if (!colour || !background) continue;
      const [lighter, darker] = [luminance(colour), luminance(background)].sort((a, b) => b - a);
      const ratio = (lighter + 0.05) / (darker + 0.05);
      const size = parseFloat(style.fontSize);
      const large = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700);
      const required = large ? 3 : 4.5;
      if (ratio + 1e-9 >= required) continue;
      const key = `${style.color}|${background.join(",")}|${style.fontSize}`;
      if (!found.has(key)) {
        found.set(key, {
          text: text.slice(0, 60),
          ratio: Math.round(ratio * 100) / 100,
          required,
          color: style.color,
          background: `rgb(${background.slice(0, 3).join(", ")})`,
          fontSize: style.fontSize,
        });
      }
    }
    return [...found.values()];
  });
}

// ---- the routes ------------------------------------------------------------

const entries: Entry[] = [];
const populatedPictures = new Map<string, Buffer>();

function record(entry: Entry): void {
  entries.push(entry);
  mkdirSync(OUT, { recursive: true });
  writeFileSync(path.join(OUT, "manifest.json"), JSON.stringify(entries, null, 2) + "\n");
}

async function shoot(
  page: Page,
  screen: Screen,
  how: State,
  errors: string[],
  note?: string,
  apiRequests?: number,
): Promise<boolean> {
  let samePicture = true;
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    await page.waitForTimeout(250);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    await page.evaluate(() => window.scrollTo(0, 0));
    const file = `${screen.name}--${how}--${width}.png`;
    const picture = await page.screenshot({ path: path.join(OUT, file), fullPage: true, animations: "disabled" });
    const key = `${screen.name}--${width}`;
    if (how === "populated") populatedPictures.set(key, picture);
    const populatedPicture = populatedPictures.get(key);
    samePicture = samePicture && populatedPicture !== undefined && picture.equals(populatedPicture);
    record({
      file,
      route: screen.name,
      path: new URL(page.url()).pathname,
      state: how,
      width,
      made: MADE[how],
      consoleErrors: [...errors],
      horizontalOverflowPx: Math.max(0, overflow),
      contrastBelowAA: await contrast(page),
      ...(note ? { note } : {}),
      ...(apiRequests === undefined ? {} : { apiRequests }),
      ...(how !== "populated" && populatedPicture ? { samePictureAsPopulated: picture.equals(populatedPicture) } : {}),
    });
  }
  return samePicture;
}

test.describe.configure({ mode: "serial" });

test("every route, every state, three widths", async ({ browser }, testInfo) => {
  test.setTimeout(30 * 60_000);
  const context = await browser.newContext({ baseURL: testInfo.project.use.baseURL });
  const page = await context.newPage();
  let inFlight = 0;
  page.on("request", () => (inFlight += 1));
  page.on("requestfinished", () => (inFlight -= 1));
  page.on("requestfailed", () => (inFlight -= 1));
  const errors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(`${message.text()} (${message.location().url})`);
  });
  page.on("pageerror", (error) => errors.push(`page error: ${error.message}`));

  // The sign-in screen, signed out: as it opens, and after a wrong password
  // (one of the ten sign-ins a minute the API allows).
  const login: Screen = { name: "login", path: () => "/login" };
  await page.goto("/login");
  await settle(page, () => inFlight, "populated");
  await shoot(page, login, "populated", errors, "signed out; the sign-in screen has no data of its own");
  errors.length = 0;
  await page.getByLabel("Username").fill("no-such-user");
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await settle(page, () => inFlight, "error");
  await shoot(page, login, "error", errors, "a wrong username and password, answered by the real API");
  errors.length = 0;

  await open(page, "/investigations");
  const seeds = state();

  // A postmortem of its own, so the record's page has one to show.
  await go(page, "/postmortems/new");
  await page.getByLabel("Title").fill("Screens: a postmortem to look at");
  await page.getByRole("button", { name: "Create postmortem" }).click();
  await page.waitForURL(/\/postmortems\/[0-9a-f-]{36}$/);
  const postmortem = new URL(page.url()).pathname;

  const incidentId = await firstIncident(page);

  const screens: Screen[] = [
    { name: "investigations", path: () => "/investigations" },
    { name: "investigation-complete", path: () => `/investigations/${seeds.complete}`, record: true },
    { name: "investigation-partial", path: () => `/investigations/${seeds.partialRefused}`, record: true },
    { name: "investigation-boundary", path: () => `/investigations/${seeds.partialBoundary}`, record: true },
    { name: "incidents", path: () => "/incidents" },
    ...(incidentId
      ? [
          { name: "incident", path: () => `/incidents/${incidentId}`, record: true },
          { name: "incident-postmortem", path: () => `/incidents/${incidentId}/postmortem`, record: true },
        ]
      : []),
    { name: "postmortems", path: () => "/postmortems" },
    { name: "postmortem-new", path: () => "/postmortems/new" },
    { name: "postmortem", path: () => postmortem, record: true },
    { name: "settings-services", path: () => "/settings/services" },
    { name: "settings-users", path: () => "/settings/users" },
    { name: "settings-agents", path: () => "/settings/agents" },
    { name: "not-found", path: () => "/no-such-page" },
  ];
  if (!incidentId) {
    record({
      file: "",
      route: "incident, incident-postmortem",
      path: "/incidents/:incidentId",
      state: "populated",
      width: 0,
      made: "",
      consoleErrors: [],
      horizontalOverflowPx: 0,
      contrastBelowAA: [],
      note: "UNTESTED: the e2e stack holds no incident (the incident tables are read-only history), so no incident's page could be opened",
    });
  }

  // A state that answered none of the requests the populated page made
  // was never drawn: its picture is the populated one.
  const populatedRequests = new Map<string, number>();
  const notDrawn: string[] = [];
  let apiRequests = 0;
  let stateAnswers = 0;
  page.on("request", (request) => {
    if (API.test(request.url())) apiRequests += 1;
  });

  // Each state starts from a full page load and a fresh sign-in, so the
  // dashboard's query cache holds nothing from another state: moving by
  // go() alone kept it, and the first run's every state was drawn from
  // the populated answers (five sign-ins in all, within the API's ten a
  // minute). The routes are then visited in turn under that state.
  for (const how of STATES) {
    let current: Screen = screens[0];
    const held: Route[] = [];
    const handler = (route: Route) => {
      stateAnswers += 1;
      return answer(route, how, current.record ?? false, held);
    };
    if (how !== "populated") await page.route(API, handler);
    await open(page, "/investigations");
    for (const screen of screens) {
      current = screen;
      // Leave first, so the route's data is requested under this state.
      await go(page, "/no-such-page");
      await page.waitForTimeout(200);
      errors.length = 0;
      apiRequests = 0;
      stateAnswers = 0;
      await go(page, screen.path());
      await settle(page, () => inFlight, how);
      const made = how === "populated" ? apiRequests : stateAnswers;
      const samePicture = await shoot(page, screen, how, errors, undefined, made);
      if (how === "populated") populatedRequests.set(screen.name, made);
      else if (made === 0 && samePicture && (populatedRequests.get(screen.name) ?? 0) > 0) {
        notDrawn.push(`${screen.name}--${how}`);
      }
    }
    if (how !== "populated") await page.unroute(API, handler);
    for (const route of held) await route.abort().catch(() => undefined);
    inFlight = Math.max(0, inFlight);
  }
  await context.close();
  expect(notDrawn, "states that answered none of the page's /api/ requests and look exactly as populated: never drawn").toEqual([]);
});

/** The first incident the incidents page is sent, read from its own
 * answer (the session token is in memory only, so the spec cannot ask the
 * API itself). */
async function firstIncident(page: Page): Promise<string | null> {
  await go(page, "/no-such-page");
  const answered = page.waitForResponse((response) => /\/api\/incidents\?/.test(response.url()), { timeout: 15_000 });
  await go(page, "/incidents");
  const response = await answered.catch(() => null);
  if (!response || !response.ok()) return null;
  const body = (await response.json()) as { items?: { id: string }[] };
  return body.items?.[0]?.id ?? null;
}
