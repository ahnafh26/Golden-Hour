// The address bar can hold someone's spot (#lat,lon,name), so visits are counted by screen only.
export function countable(event) {
  const u = new URL(event.url), screen = u.searchParams.get("screen");
  return { ...event, url: `${u.origin}/${["spots", "accuracy", "how"].includes(screen) ? screen : ""}` };
}
