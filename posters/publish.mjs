import { decodeSource, renderPage } from "./render.mjs";

const endpoint =
  (process.env.TARGET === "staging"
    ? "https://staging.vrcbaseball.com"
    : "https://www.vrcbaseball.com") + "/api/team-posters/build";
let token,
  refresh = 0;
async function call(params = {}, method = "GET", body) {
  if (Date.now() >= refresh) {
    const url = new URL(process.env.ACTIONS_ID_TOKEN_REQUEST_URL);
    url.searchParams.set("audience", endpoint);
    const r = await fetch(url, {
      redirect: "error",
      headers: {
        Authorization: "Bearer " + process.env.ACTIONS_ID_TOKEN_REQUEST_TOKEN,
      },
    });
    if (!r.ok) throw new Error("Could not authenticate publication");
    token = (await r.json()).value;
    refresh = Date.now() + 150000;
  }
  const headers = { Authorization: "Bearer " + token };
  if (body) headers["Content-Type"] = "image/png";
  for (let attempt = 0; attempt < 3; attempt++) {
    const r = await fetch(endpoint + "?" + new URLSearchParams(params), {
      method,
      redirect: "error",
      headers,
      body,
      signal: AbortSignal.timeout(60000),
    });
    if (r.ok) return r;
    if (r.status === 409) {
      console.log("Poster selection changed. A later build will publish it.");
      process.exit(0);
    }
    if (r.status < 500 || attempt === 2)
      throw new Error((params.op ?? "plan") + " HTTP " + r.status);
    await new Promise((resolve) => setTimeout(resolve, 1500 * (attempt + 1)));
  }
}
const plan = await (await call()).json();
const { version, count, pages, ready } = plan;
if (!ready) {
  const images = [];
  for (let index = 0; index < count; index++) {
    const r = await call({ op: "source", version, index });
    images.push(decodeSource(new Uint8Array(await r.arrayBuffer()), plan));
  }
  for (const [index, slots] of pages.entries()) {
    await call(
      { op: "sheet", version, index },
      "PUT",
      renderPage(images, slots, plan),
    );
  }
  await call({ op: "finish", version }, "POST");
  console.log(
    "Published " + pages.length + " sheets for " + count + " posters.",
  );
}
let cursor = "";
do {
  const result = await (
    await call({ op: "cleanup", version, cursor }, "POST")
  ).json();
  cursor = result.cursor;
} while (cursor);
